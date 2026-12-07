"""Unit tests for operator-agent-os-starter primitives."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def run_cmd(
    args: list[str], stdin_data: str | None = None, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess:
    return subprocess.run(
        args,
        input=stdin_data,
        capture_output=True,
        text=True,
        env=env,
        cwd=REPO_ROOT,
    )


class TestBootstrapAndVerify(unittest.TestCase):
    def test_verify_passes_on_starter_repo(self) -> None:
        res = run_cmd([str(REPO_ROOT / "bin" / "verify")])
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        self.assertIn("PASS:", res.stdout)

    def test_bootstrap_creates_symlinks_and_preserves_regular_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            codex_file = home / ".codex" / "AGENTS.md"
            codex_file.parent.mkdir(parents=True)
            codex_file.write_text("# My existing custom rules\n", encoding="utf-8")

            dry = run_cmd([str(REPO_ROOT / "bin" / "bootstrap"), "--home", str(home), "--dry-run"])
            self.assertEqual(dry.returncode, 0)
            self.assertFalse((home / ".claude" / "CLAUDE.md").exists())

            res = run_cmd([str(REPO_ROOT / "bin" / "bootstrap"), "--home", str(home)])
            self.assertEqual(res.returncode, 0, msg=res.stderr)
            self.assertTrue((home / ".claude" / "CLAUDE.md").is_symlink())
            self.assertEqual(
                (home / ".claude" / "CLAUDE.md").resolve(),
                (REPO_ROOT / "instructions" / "GLOBAL.md").resolve(),
            )
            self.assertTrue((home / ".gemini" / "config" / "AGENTS.md").is_symlink())
            self.assertFalse(codex_file.is_symlink())
            self.assertEqual(codex_file.read_text(encoding="utf-8"), "# My existing custom rules\n")

            second = run_cmd([str(REPO_ROOT / "bin" / "bootstrap"), "--home", str(home)])
            self.assertEqual(second.returncode, 0)
            self.assertIn("ok       claude", second.stdout)


class TestBlockDestructiveHook(unittest.TestCase):
    HOOK = str(REPO_ROOT / "hooks" / "block-destructive.py")

    def test_claude_blocks_destructive_commands_and_variants(self) -> None:
        dangerous_commands = [
            "git push --force origin main",
            "git push -fu origin main",
            "git push origin +main",
            "git reset --hard HEAD~1",
            "git clean -fd",
            "rm -rf /tmp/some-data",
            "rm -rf ..",
            "rm -rf .git",
            "rm -rf *",
            "if true; then rm -rf ~/data; fi",
            "for x in a; do git push --force origin main; done",
            "/bin/rm -rf ~/data",
            "bash -c 'rm -rf ~/data'",
            "bash <<'EOF'\nrm -rf ~/data\nEOF",
            "cat <<< hi\ngit push --force origin main",
            "cd /nonexistent && git branch -D feat",
            "REPO=.; cd \"$REPO\" && git branch -df feat",
        ]
        for dangerous in dangerous_commands:
            payload = json.dumps({"tool_input": {"command": dangerous}})
            res = run_cmd([self.HOOK], stdin_data=payload)
            self.assertEqual(res.returncode, 2, msg=f"Expected block for: {dangerous}")
            self.assertIn("BLOCKED:", res.stderr)

    def test_antigravity_returns_force_ask_json(self) -> None:
        payload = json.dumps(
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "git push -f origin main"}}}
        )
        res = run_cmd([self.HOOK], stdin_data=payload)
        self.assertEqual(res.returncode, 0)
        parsed = json.loads(res.stdout)
        self.assertEqual(parsed["decision"], "force_ask")

    def test_non_object_json_does_not_crash(self) -> None:
        res = run_cmd([self.HOOK], stdin_data="[1, 2, 3]")
        self.assertEqual(res.returncode, 0)

    def test_allows_heredoc_docs_and_nested_regenerables_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, AGENT_OS_PROJECTS_ROOT=tmp)
            # Nested <repo>/node_modules is allowed.
            nm = Path(tmp) / "demo" / "node_modules"
            nm.mkdir(parents=True)
            res_nm = run_cmd([self.HOOK], stdin_data=json.dumps({"tool_input": {"command": f"rm -rf {nm}"}}), env=env)
            self.assertEqual(res_nm.returncode, 0, msg=res_nm.stderr)

            # Top-level ~/projects/build itself must NOT be allowed.
            top_build = Path(tmp) / "build"
            top_build.mkdir(parents=True)
            res_top = run_cmd(
                [self.HOOK], stdin_data=json.dumps({"tool_input": {"command": f"rm -rf {top_build}"}}), env=env
            )
            self.assertEqual(res_top.returncode, 2)

            # Data heredoc mentioning destructive commands is allowed.
            heredoc_cmd = "cat <<'EOF'\ngit push --force origin main\nrm -rf /\nEOF"
            res_doc = run_cmd([self.HOOK], stdin_data=json.dumps({"tool_input": {"command": heredoc_cmd}}))
            self.assertEqual(res_doc.returncode, 0, msg=res_doc.stderr)


class TestSecretsRun(unittest.TestCase):
    BIN = str(REPO_ROOT / "bin" / "secrets-run")

    def test_check_works_without_catalog_and_injects_only_requested_key(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env_file = Path(tmp) / "secrets.env"
            env_file.write_text(
                "DEMO_API_KEY=alpha_value_123\nUNUSED_SECRET=beta_secret_999\n",
                encoding="utf-8",
            )

            # Works without passing --catalog (validates real user secrets.env cleanly).
            chk_no_cat = run_cmd([self.BIN, "--env", str(env_file), "check"])
            self.assertEqual(chk_no_cat.returncode, 0, msg=chk_no_cat.stderr)
            self.assertNotIn("alpha_value_123", chk_no_cat.stdout)
            self.assertNotIn("beta_secret_999", chk_no_cat.stdout)

            cat_file = Path(tmp) / "catalog.csv"
            cat_file.write_text(
                "key,service,purpose,read_or_write,notes\n"
                "DEMO_API_KEY,Demo,Test key,read,Safe\n",
                encoding="utf-8",
            )
            chk = run_cmd([self.BIN, "--env", str(env_file), "--catalog", str(cat_file), "check"])
            self.assertEqual(chk.returncode, 0, msg=chk.stderr)

            probe = (
                "import os; "
                "assert os.environ.get('DEMO_API_KEY') == 'alpha_value_123'; "
                "assert 'UNUSED_SECRET' not in os.environ; "
                "print('ISOLATED_OK')"
            )
            res = run_cmd(
                [self.BIN, "--env", str(env_file), "run", "--only", "DEMO_API_KEY", "--", sys.executable, "-c", probe]
            )
            self.assertEqual(res.returncode, 0, msg=res.stderr)
            self.assertIn("ISOLATED_OK", res.stdout)


class TestAgentInbox(unittest.TestCase):
    BIN = str(REPO_ROOT / "bin" / "agent-inbox")

    def test_handoff_lifecycle_shows_body_and_answer_and_blocks_secrets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = str(Path(tmp) / "inbox.jsonl")
            send = run_cmd(
                [
                    self.BIN,
                    "--store",
                    store,
                    "send",
                    "--from",
                    "claude:demo-co",
                    "--to",
                    "codex:demo-co",
                    "--subject",
                    "Review pricing diff",
                    "--body",
                    "Check rounding tests in pricing/",
                ]
            )
            self.assertEqual(send.returncode, 0, msg=send.stderr)
            msg_id = send.stdout.strip()

            # Recipient sees the body in `check` and `show`.
            check = run_cmd([self.BIN, "--store", store, "check", "--seat", "codex:demo-co"])
            self.assertIn(msg_id, check.stdout)
            self.assertIn("Check rounding tests in pricing/", check.stdout)

            show = run_cmd([self.BIN, "--store", store, "show", msg_id])
            self.assertEqual(show.returncode, 0)
            self.assertIn("Check rounding tests in pricing/", show.stdout)

            self.assertEqual(run_cmd([self.BIN, "--store", store, "claim", msg_id]).returncode, 0)
            self.assertEqual(
                run_cmd(
                    [self.BIN, "--store", store, "needs-input", msg_id, "--question", "Round half up?"]
                ).returncode,
                0,
            )
            sender_check = run_cmd([self.BIN, "--store", store, "check", "--seat", "claude:demo-co"])
            self.assertIn("Round half up?", sender_check.stdout)

            self.assertEqual(
                run_cmd([self.BIN, "--store", store, "answer", msg_id, "--answer", "Yes, banker rounding."]).returncode,
                0,
            )
            recipient_after = run_cmd([self.BIN, "--store", store, "check", "--seat", "codex:demo-co"])
            self.assertIn("Yes, banker rounding.", recipient_after.stdout)

            self.assertEqual(
                run_cmd([self.BIN, "--store", store, "done", msg_id, "--result", "Verified green."]).returncode, 0
            )

            # Secret tripwire rejects OpenAI and Stripe live keys.
            for bad_token in ["sk-" + ("A" * 24), "sk_live_" + ("B" * 20)]:
                blocked = run_cmd(
                    [
                        self.BIN,
                        "--store",
                        store,
                        "send",
                        "--from",
                        "claude:demo-co",
                        "--to",
                        "codex:demo-co",
                        "--subject",
                        "Bad mail",
                        "--body",
                        bad_token,
                    ]
                )
                self.assertNotEqual(blocked.returncode, 0)
                self.assertIn("Refused:", blocked.stderr)


if __name__ == "__main__":
    unittest.main()
