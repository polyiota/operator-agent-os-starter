# Operator Agent OS Starter

One small, Git-backed control plane for running **Claude Code, Codex, Gemini (Antigravity), and Grok** across real operating businesses without chat sprawl, drifting prompts, leaked `.env` files, or destructive shell mistakes.

Distilled from the live multi-model control plane Daniel Hatke uses to run multiple operating ventures and published free under the MIT license by [Edge Operator](https://edgeoperator.co).

```text
                    +-------------------------------------------+
                    |      operator-agent-os-starter (Git)      |
                    |                                           |
                    |  1. instructions/GLOBAL.md (single truth) |
                    |  2. registry/skills.tsv (commit-pinned)   |
                    |  3. hooks/block-destructive.py (guard)    |
                    |  4. bin/secrets-run (value-free vault)    |
                    |  5. bin/agent-inbox (async handoffs)      |
                    +---------------------+---------------------+
                                          |
             +--------------------+-------+-------+--------------------+
             |                    |               |                    |
             v                    v               v                    v
       Claude Code              Codex        Gemini / AGY            Grok
   (~/.claude/CLAUDE.md)  (~/.codex/AGENTS.md)  (config/AGENTS.md)  (Claude compat)
```

## Why This Exists

Most founders treat AI as four disconnected browser tabs. Every new repo, employee, or model starts from zero. Rules get copy-pasted until they contradict each other, API keys end up inside tracked folders, and nobody catches a destructive command until after it runs.

The fix is separating your **control plane** (company rules, pinned skills, safety hooks, credentials, and handoffs in Git) from your **model runtime** (swappable AI workers).

## 20-Minute Quickstart

Requires **Python 3.9+** and **Git** (zero third-party pip packages required).

```bash
git clone https://github.com/polyiota/operator-agent-os-starter.git
cd operator-agent-os-starter

# 1. Preview what symlinks will be created (touches nothing)
./bin/bootstrap --dry-run

# 2. Link instructions/GLOBAL.md across your installed AI hosts
./bin/bootstrap

# 3. Verify required files, executables, pinned skill manifest format, and secret hygiene
./bin/verify

# 4. Run the full test suite
python3 -m unittest discover -s tests -v
```

`bin/bootstrap` never overwrites an existing regular file. If you already have a custom `~/.claude/CLAUDE.md` or `~/.codex/AGENTS.md`, it warns you and skips that path so nothing is lost.

## The Five Primitives

### 1. Single Instruction Truth (`instructions/GLOBAL.md` + `examples/demo-co/AGENTS.md`)
Edit an approval boundary, code-review rule, or data-verification invariant once in `instructions/GLOBAL.md`. Every linked host picks it up on the next turn. Each business repository deepens the baseline with one canonical `AGENTS.md` (and a `CLAUDE.md -> AGENTS.md` symlink).

### 2. Commit-Pinned Skill Registry (`registry/skill-sources.tsv` + `registry/skills.tsv`)
Never let unreviewed auto-updating plugin marketplaces inject prompt changes into production workflows. Every external skill source is pinned to an exact 40-character Git commit SHA, and `bin/verify` enforces the 40-hex-character SHA format and manifest integrity.

### 3. Shared Destructive-Command Hook (`hooks/block-destructive.py`)
A deterministic Python `PreToolUse` hook supporting both **Claude Code** and **Google Antigravity**. It strips non-executing heredoc bodies (so docs mentioning dangerous commands pass while `bash <<EOF` and `<<<` here-strings stay guarded), blocks `rm -rf` on absolute, home (`~`), shell-variable, wildcard, `.git`, or parent (`..`) targets outside safe nested regenerable directories, blocks `git push --force`, `git push -fu`, `git push origin +main`, `git reset --hard`, and `git clean -f`, and guards `git branch -D` / `-df` unless the branch tip is already preserved on a remote ref or pushed tag. See [hooks/README.md](hooks/README.md) for setup snippets.

Quick test:
```bash
echo '{"tool_input":{"command":"git push --force origin main"}}' | ./hooks/block-destructive.py
# Exit code 2: BLOCKED: Destructive command detected (git push --force).
```

### 4. Zero-Leak Credential Runner (`bin/secrets-run` + `secrets.catalog.csv`)
Agents read a **value-free** `secrets.catalog.csv` so they know *which* keys exist and what each key is for, without ever reading your local `secrets.env`. When a script needs one credential, `bin/secrets-run` loads only that named key in memory for that single command:

```bash
# List available keys (names and notes only, never values)
./bin/secrets-run --catalog examples/demo-co/secrets.catalog.csv list

# Inject a single key from your local untracked secrets.env into one command
./bin/secrets-run --env ~/.secrets/secrets.env run --only DEMO_API_KEY -- python3 your_script.py
```

### 5. Seat-Addressed Agent Inbox (`bin/agent-inbox`)
Stop copy-pasting handoffs between terminals. Each agent gets a seat (`claude:demo-co`, `codex:demo-co`, `gemini:ops`) backed by a file-locked, atomically written local JSONL store (easy to swap for Notion, Linear, or Postgres later). Built-in secret tripwire blocks messages containing obvious API tokens or private keys.

```bash
./bin/agent-inbox send --from claude:demo-co --to codex:demo-co \
  --subject "Review pricing calculation diff" \
  --body "Check unit tests in pricing/ and flag any rounding edge cases."

./bin/agent-inbox check --seat codex:demo-co
./bin/agent-inbox show <message-id>
```

## Example Company Layout (`examples/demo-co/`)

Inspect [examples/demo-co/AGENTS.md](examples/demo-co/AGENTS.md) and [examples/demo-co/secrets.catalog.csv](examples/demo-co/secrets.catalog.csv) to see how a real physical-commerce operating company ("Demo Co") layers deterministic math rules, approval gates, and value-free secret catalogs on top of the global baseline.

## Want This Installed Inside an Operating Company?

This starter kit is MIT-licensed and free to use on your own. If you own or run an operating business and want a private, fixed-scope install tailored to your systems, reach out via [edgeoperator.co/about](https://edgeoperator.co/about) (for founder design-partner builds) or [polyiota.com/advisory](https://polyiota.com/advisory/) (for $50M+ executive teams).
