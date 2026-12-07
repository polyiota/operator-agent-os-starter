# Safety Hooks

`hooks/block-destructive.py` is a shared `PreToolUse` guardrail for shell commands across **Claude Code** and **Google Antigravity**.

## What It Guards

- `rm -rf` (and flag variants like `-fr`, `-r -f`, `--recursive --force`) targeting absolute, home (`~`), shell-variable, wildcard (`*`), `.git`, `.`, or parent (`..`) paths — unless every target is a safe regenerable build directory nested inside a project (`~/projects/<repo>/node_modules`, `.next`, `dist`, `build`, `.venv`, `__pycache__`, `.turbo`, `.cache`, `coverage`).
- `git push --force`, `-f`, bundled flags like `-fu`, and `+refspec` force pushes (`git push origin +main`).
- `git reset --hard`
- `git clean -f`
- `git branch -D` / `-df` / `-d -f` on any local branch whose tip is not already backed up on a remote-tracking ref or a pushed tag (fails closed if the target repo directory cannot be resolved).

Non-executing heredoc bodies (like `cat <<'EOF'`) are stripped before matching so docs mentioning these commands pass cleanly, while executed heredocs (`bash <<'EOF'`, `ssh ... <<EOF`) and `<<<` here-strings remain guarded.

## Attach to Claude Code (`~/.claude/settings.json`)

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash",
        "hooks": [
          {
            "type": "command",
            "command": "/ABSOLUTE/PATH/TO/operator-agent-os-starter/hooks/block-destructive.py"
          }
        ]
      }
    ]
  }
}
```

## Attach to Google Antigravity (`~/.gemini/config/hooks.json`)

```json
{
  "PreToolUse": [
    {
      "matcher": "run_command",
      "hooks": [
        {
          "type": "command",
          "command": "/ABSOLUTE/PATH/TO/operator-agent-os-starter/hooks/block-destructive.py"
        }
      ]
    }
  ]
}
```
