#!/usr/bin/env python3
"""PreToolUse hook: guard destructive shell commands on Claude Code and Antigravity.

Claude Code input: {"tool_input": {"command": "..."}, "cwd": "..."}
  - On match: print reason to stderr and exit 2 (blocks execution).
  - Otherwise: exit 0.

Antigravity input: {"toolCall": {"name": "run_command", "args": {"CommandLine": "..."}}, "cwd": "..."}
  - On match: print {"decision": "force_ask", "reason": "..."} to stdout and exit 0
    (prompts the human for explicit confirmation instead of executing silently).
  - Otherwise: print {"decision": "allow"} to stdout and exit 0.

Git patterns match at command positions (including after shell keywords like
`then`, `do`, `{`, `!`, or wrappers like `xargs` and `find -exec`), while docs
or heredocs feeding non-shell commands (like `cat <<'EOF'`) pass.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys

try:
    data = json.load(sys.stdin)
except ValueError:
    sys.exit(0)

if not isinstance(data, dict):
    sys.exit(0)

is_antigravity = "toolCall" in data or data.get("hookEventName") == "PreToolUse"


def allow() -> None:
    if is_antigravity:
        print(json.dumps({"decision": "allow"}))
    sys.exit(0)


def guard(what: str) -> None:
    msg = f"Destructive command detected ({what}). Confirm with the operator before proceeding."
    if is_antigravity:
        print(json.dumps({"decision": "force_ask", "reason": msg}))
        sys.exit(0)
    print(f"BLOCKED: {msg}", file=sys.stderr)
    sys.exit(2)


if is_antigravity:
    tc = data.get("toolCall") if isinstance(data.get("toolCall"), dict) else {}
    if tc.get("name") and tc.get("name") != "run_command":
        allow()
    args = tc.get("args") if isinstance(tc.get("args"), dict) else {}
    cmd = args.get("CommandLine") or args.get("command") or ""
    cwd = args.get("Cwd") or args.get("cwd") or data.get("cwd") or os.getcwd()
else:
    ti = data.get("tool_input") if isinstance(data.get("tool_input"), dict) else {}
    cmd = ti.get("command") or ""
    cwd = data.get("cwd") or os.getcwd()

if not isinstance(cmd, str) or not cmd:
    allow()

# Heredoc opener (excludes <<< here-strings and arithmetic $((1<<x))).
HEREDOC_OPEN_RE = re.compile(r"(?<![<(\d])<<-?(?!<)\s*['\"]?([A-Za-z_][A-Za-z0-9_]*)['\"]?")
EXEC_HEREDOC_CMD_RE = re.compile(
    r"(?:^|[;&|(\n])\s*(?:sudo\s+)?(?:/\S*/)?(?:bash|sh|zsh|dash|ksh|ssh|eval|python3?|node)\b"
)


def strip_data_heredocs(text: str) -> str:
    """Drop heredoc bodies only when they feed data commands (never bash/sh/ssh)."""
    out: list[str] = []
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]
        out.append(line)
        match = HEREDOC_OPEN_RE.search(line)
        i += 1
        if match and not EXEC_HEREDOC_CMD_RE.search(line):
            # Ignore arithmetic expressions like $((1<<x)).
            prefix = line[: match.start()]
            if "$((" in prefix and "))" not in prefix[prefix.rfind("((") :]:
                continue
            end_marker = match.group(1)
            while i < len(lines) and lines[i].strip() != end_marker:
                i += 1
            if i < len(lines):
                i += 1
    return "\n".join(out)


body = strip_data_heredocs(cmd)

# Regenerable build/cache directories allowed for rm -rf when nested inside ~/projects/<repo>/.
REGENERABLE = {
    "node_modules",
    ".next",
    "dist",
    "build",
    ".venv",
    "venv",
    "__pycache__",
    ".turbo",
    ".cache",
    "coverage",
}
PROJECTS_ROOT = os.path.realpath(
    os.path.expanduser(os.environ.get("AGENT_OS_PROJECTS_ROOT", "~/projects"))
)
ALLOWED_ROOTS = [PROJECTS_ROOT]


def regenerable_target(target: str) -> bool:
    if re.search(r"[$`*?\[\]{}]", target) or target.endswith("/"):
        return False
    resolved = os.path.realpath(os.path.expanduser(target))
    if os.path.basename(resolved) not in REGENERABLE:
        return False
    for root in ALLOWED_ROOTS:
        if resolved.startswith(root + os.sep):
            rel_parts = os.path.relpath(resolved, root).split(os.sep)
            # Require at least <repo>/<regenerable> so ~/projects/build itself is never deleted.
            if len(rel_parts) >= 2:
                return True
    return False


def is_sensitive_rm_target(target: str) -> bool:
    if target in {".", "..", ".git", ".git/"}:
        return True
    if target.startswith(("/", "~", "$", "`", "../")):
        return True
    if "/../" in target or target.endswith("/.."):
        return True
    if re.search(r"[$`*?\[]", target):
        return True
    return False


# Match command positions including shell keywords (then/do/else/{/!) and wrappers (xargs, -exec, /bin/rm).
CMD_PREFIX = (
    r"(?:^|[;&|({\n]|\$\(|\b(?:then|do|else|elif|xargs|-exec)\b|\!)"
    r"\s*(?:\w+=\S*\s+)*(?:(?:sudo|env|command|exec)\s+)*(?:/[\w./-]+/)?"
)

RM_PAT = re.compile(CMD_PREFIX + r"rm\b([^;&|\n)]*)")
# Also inspect commands embedded inside `sh -c "..."` / `bash -c "..."`.
SHELL_C_PAT = re.compile(r"\b(?:bash|sh|zsh)\s+-[a-zA-Z]*c\s+(['\"])(.*?)\1", re.DOTALL)
bodies_to_check = [body] + [m.group(2) for m in SHELL_C_PAT.finditer(body)]

for segment_body in bodies_to_check:
    for match in RM_PAT.finditer(segment_body):
        args_text = match.group(1)
        try:
            tokens = shlex.split(args_text)
        except ValueError:
            if re.search(
                r"(?:^|\s)-(?:[a-zA-Z]*[rR][a-zA-Z]*f|[a-zA-Z]*f[a-zA-Z]*[rR]|[rR]\b.*-f\b|f\b.*-[rR]\b)",
                args_text,
            ):
                guard("rm -rf (unparseable/quoted arguments)")
            continue
        recursive = False
        force = False
        targets: list[str] = []
        after_double_dash = False
        for tok in tokens:
            if not after_double_dash and tok == "--":
                after_double_dash = True
                continue
            if not after_double_dash and tok.startswith("--"):
                if tok == "--recursive":
                    recursive = True
                elif tok == "--force":
                    force = True
            elif not after_double_dash and tok.startswith("-") and len(tok) > 1:
                flags = tok[1:]
                if "r" in flags or "R" in flags:
                    recursive = True
                if "f" in flags:
                    force = True
            else:
                targets.append(tok)
        if not (recursive and force):
            continue
        if any(is_sensitive_rm_target(t) for t in targets) or not targets:
            if not targets or not all(regenerable_target(t) for t in targets):
                guard("rm -rf on sensitive path")

GIT = CMD_PREFIX + r"git((?:\s+(?:-C|-c)\s+\S+|\s+--\S+)*)\s+"
SEG = r"[^;&|\n)]*"


def check_git_segment(segment_body: str) -> None:
    if re.search(GIT + r"push\b" + SEG + r"(?:\s--force\S*|\s-[a-zA-Z]*f[a-zA-Z]*\b|\s\+[^\s;&|)]+)", segment_body):
        guard("git push --force")
    if re.search(GIT + r"reset\b" + SEG + r"\s--hard\b", segment_body):
        guard("git reset --hard")
    if re.search(GIT + r"clean\b" + SEG + r"\s-[a-zA-Z]*f", segment_body):
        guard("git clean -f")


def repo_dir(prefix_text: str, git_opts: str) -> tuple[str | None, bool]:
    """Return (directory, resolvable). Fails closed when dynamic vars or missing paths appear."""
    match = re.search(r"-C\s+(\S+)", git_opts or "")
    raw = match.group(1).strip("'\"") if match else None
    if raw is None:
        cds = re.findall(r"(?:^|[;&|\n])\s*cd\s+(\S+)", prefix_text)
        if cds:
            raw = cds[-1].strip("'\"")
    if raw is None:
        return cwd, os.path.isdir(cwd)
    if re.search(r"[$`]", raw):
        return None, False
    expanded = os.path.expanduser(raw)
    resolved = expanded if os.path.isabs(expanded) else os.path.join(cwd, expanded)
    return resolved, os.path.isdir(resolved)


def run(args: list[str], directory: str, timeout: int = 15) -> tuple[int, str]:
    try:
        result = subprocess.run(
            args, cwd=directory, capture_output=True, text=True, timeout=timeout
        )
        return result.returncode, result.stdout.strip()
    except Exception:
        return -1, ""


def safe_to_force_delete(directory: str, branch: str) -> bool:
    # Verify directory is actually a git repository before trusting rev-parse.
    rc_repo, _ = run(["git", "rev-parse", "--git-dir"], directory)
    if rc_repo != 0:
        return False
    rc, tip = run(["git", "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}"], directory)
    if rc == 1 and not tip:
        return True  # Confirmed inside a real git repo that this local branch does not exist.
    if rc != 0 or not tip:
        return False  # Timeout or unexpected error: fail closed.
    rc, out = run(
        ["git", "for-each-ref", "--contains", tip, "--format=%(refname)", "refs/remotes"],
        directory,
    )
    if rc == 0 and out:
        return True
    rc, tags = run(
        ["git", "for-each-ref", "--contains", tip, "--format=%(refname:short)", "refs/tags"],
        directory,
    )
    if rc == 0 and tags:
        rc, remote = run(["git", "ls-remote", "--tags", "origin"], directory, timeout=20)
        if rc == 0 and remote:
            remote_pairs: set[tuple[str, str]] = set()
            for line in remote.splitlines():
                parts = line.split("\t", 1)
                if len(parts) == 2:
                    remote_pairs.add((parts[0].strip(), parts[1].strip()))
            for tag in tags.splitlines():
                tag_name = tag.strip()
                if not tag_name:
                    continue
                rc_t, tag_commit = run(["git", "rev-parse", f"refs/tags/{tag_name}^{{commit}}"], directory)
                if rc_t != 0:
                    continue
                for ref_suffix in (f"refs/tags/{tag_name}", f"refs/tags/{tag_name}^{{}}"):
                    if (tag_commit, ref_suffix) in remote_pairs:
                        return True
    return False


branch_pat = re.compile(GIT + r"branch\b(" + SEG + r")")

for segment_body in bodies_to_check:
    check_git_segment(segment_body)
    for match in branch_pat.finditer(segment_body):
        args_text = match.group(2)
        try:
            tokens = shlex.split(args_text)
        except ValueError:
            tokens = args_text.split()
        flags = [t for t in tokens if t.startswith("-")]
        has_delete_short = any(re.fullmatch(r"-[a-zA-Z]*d[a-zA-Z]*", f) for f in flags)
        has_force_short = any(re.fullmatch(r"-[a-zA-Z]*f[a-zA-Z]*", f) for f in flags)
        force = (
            "-D" in flags
            or any(re.fullmatch(r"-[a-zA-Z]*D[a-zA-Z]*", f) for f in flags)
            or (("--delete" in flags or has_delete_short) and ("--force" in flags or has_force_short))
        )
        if not force:
            continue
        directory, resolvable = repo_dir(segment_body[: match.start()], match.group(1))
        if not resolvable or directory is None:
            guard("git branch -D in an unresolvable or dynamic directory")
        branches = [t for t in tokens if not t.startswith("-")]
        if not branches or any(re.search(r"[$`*?]", b) for b in branches):
            guard("git branch -D with dynamic branch names; name each branch literally")
        unsafe = [b for b in branches if not safe_to_force_delete(directory, b)]
        if unsafe:
            guard("git branch -D on unmerged branch(es) with no pushed copy: " + ", ".join(unsafe))

allow()
