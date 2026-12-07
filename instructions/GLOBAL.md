# Global Operator Agent Instructions

Shared baseline loaded across every AI coding host (Claude Code, Codex, Gemini/Antigravity, and Grok). Keep this file lean: store only cross-repository invariants here, and put project-specific rules inside each repository's `AGENTS.md`.

## Core Invariants

- **Authority and evidence:** The closest repository or directory `AGENTS.md` deepens or overrides this baseline. Surface conflicts instead of guessing silently. Treat repo files, tests, logs, and verified data as evidence; treat old chat transcripts as leads only.
- **Deterministic math over probabilistic chat:** AI drafts code, builds tools, searches, and stress-tests plans. Deterministic code, reconciliations, and accountable humans own P&L math, pricing calculations, inventory reorder quantities, accounting entries, and final approvals.
- **Doc retirement:** Retire superseded docs or plans by deleting them in the same change and logging one line in `docs/HISTORY.md` (Git holds the recovery history). Avoid archive folders full of stale instructions that confuse future agents.
- **Engineering and review:** Prefer the smallest readable root-cause fix. Preserve unrelated dirty work in the repository. Add or update tests and never claim green with failing checks.
  - Small / doc edits: CI + self-check.
  - Substantive code changes: run 1 independent cross-model review (a different model than the author) before shipping.
  - High-risk changes (security, auth, billing, migrations, public APIs): run 2 independent reviews and verify rollback paths before deploy.
- **Data analysis discipline:** Preserve raw source files untouched, keep transforms reproducible in code, validate totals/ranges/duplicates/joins/time boundaries, separate observation from inference, and cite exact file provenance.

## Credentials and Security

- Read the value-free `secrets.catalog.csv` to discover available key names and purposes.
- Run commands that need credentials through `bin/secrets-run run --only KEY -- <command>` (injects one named key in memory).
- Never print, `cat`, `grep` to output, copy into prompts, commit to Git, or paste raw secret values into chat logs or issue trackers.

## Approval Boundaries

Obtain explicit human approval before:
- Deploying to production or running migrations against persistent production databases (disposable local test databases are allowed).
- Deleting unique user or business data without a verified copy, or deleting an unmerged branch whose tip is not in a pushed remote ref or tag.
- Force-pushing or rewriting shared Git history.
- Sending external emails, Slack messages, or public posts under a human's name.
- Spending money outside an explicitly approved budget.

Regenerable build artifacts (`node_modules`, `.next`, `dist`, `build`, `.venv`, `__pycache__`, `.DS_Store`) may be cleaned without asking.
