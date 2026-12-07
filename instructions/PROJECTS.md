# Multi-Repository Workspace Conventions

Use this layout when running multiple operating repositories under `~/projects/`:

1. **One instruction file per repo:** Put repository rules in `AGENTS.md` at the repo root and symlink `CLAUDE.md -> AGENTS.md` so every AI host reads identical instructions.
2. **Load context deliberately:** Keep `AGENTS.md` under 100 lines with a short route table linking deeper docs only when triggered. Never tell agents to glob-read entire historical folders.
3. **Isolate dirty work:** Never revert or overwrite unrelated local edits made by another agent or human.
4. **Coordinate via seats, not copy-paste:** Use `bin/agent-inbox` (`<runtime>:<repo>`, e.g. `claude:demo-co`, `codex:demo-co`) for asynchronous handoffs with explicit scope and acceptance criteria.
5. **Keep secrets outside Git:** Store real values in one untracked local file (`~/.secrets/secrets.env` or `~/projects/.secrets/secrets.env`) and track only the value-free `secrets.catalog.csv` inside repositories.
