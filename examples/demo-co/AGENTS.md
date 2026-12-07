# Demo Co — Repository Agent Instructions

Synthetic example showing how a real `$15M` physical-commerce operating company layers repo-specific rules on top of `instructions/GLOBAL.md` (`CLAUDE.md` is symlinked to this file so every AI host reads the same rules).

## Non-Negotiable Invariants

- **Deterministic financial math:** Never let an LLM compute live SKU pricing, landed-cost margins, purchase-order quantities, or ledger reconciliations in prose. All calculations must execute in versioned Python/SQL modules covered by unit tests in `tests/`.
- **Human approval gates:** Agents may generate pricing recommendations, reorder drafts, and reconciliation diffs. A human operator must approve before pushing price changes to storefronts, submitting vendor POs, or posting journal entries.
- **Credential access:** Discover key names via `secrets.catalog.csv` in this directory and invoke scripts through `bin/secrets-run run --only KEY -- <command>`. Never commit `.env` files or print credentials.
- **Raw data preservation:** Keep ERP/accounting exports immutable under `data/raw/`; write reproducible transforms to `data/processed/`.
