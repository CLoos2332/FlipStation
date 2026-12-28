# Codex workflow for FlipStation

This repository uses the same milestone-driven local Codex workflow as TradeStop.

## Working branch
Start from `main` and use a focused branch such as `codex/milestone-audit`. Keep `main` stable. Make one milestone-sized change per reviewable commit.

## Mission loop
- Audit the current repository and product state.
- Identify the highest-impact correctness, security, reliability, or product gap.
- Implement the fix or feature, including regression tests and documentation.
- Run all relevant checks, then the complete test suite.
- Review the diff and package contents.
- Commit verified work and open/update a PR.
- Continue to the next independent milestone without waiting for a new prompt.

## First audit priorities
1. Establish the real source-of-truth: ensure the complete application source, tests, icon assets, packaging scripts, and documentation are present in GitHub. The repository must not remain documentation-only.
2. Reconcile the current published release (v0.8.1) with the source package and version metadata. Do not invent or silently rewrite history.
3. Audit updater behavior end-to-end, especially asset naming, checksum verification, download limits, safe extraction, process handoff, rollback, and Windows shortcut repair.
4. Audit Cache Clear boundaries and prove all user data and credentials are excluded.
5. Audit eBay active-listing normalization, currency/shipping handling, comparable matching, profitability math, CSV import, feed scanning, and SQLite migrations.
6. Add automated Windows packaging and release workflows only after source layout and tests are reliable.
7. Improve product discovery, sold-comparable quality, deal scoring, and inventory lifecycle with explicit data provenance and confidence.
8. Redesign the interface as a premium gaming command center: balanced blue/green/violet palette, useful charts and cards, polished hierarchy, and responsive desktop layout. Preserve the update control.

## Verification and reporting
Report exact commands and results. Separate Linux tests, virtual-display GUI smoke tests, and native Windows tests. Do not state that Windows shortcut behavior or in-app updating is proven until tested on Windows. List every blocker and the next concrete action.
