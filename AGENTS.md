# FlipStation — Codex project instructions

## Mission
Treat FlipStation as a production-minded Windows resale research workstation. Work autonomously through the audit, prioritized fixes, tests, review, and next milestone. Do not stop after producing a plan when a safe, concrete implementation task is available.

## Required working loop
1. Inspect repository state, current branch, recent commits, open issues/PRs, project instructions, architecture, and tests before changing code.
2. Create or use a focused `codex/*` branch. Never work directly on `main` for milestone changes.
3. Write a short prioritized audit: critical correctness/security/data-loss issues first, then reliability, then user-facing functionality, then polish.
4. Complete one coherent milestone at a time. Keep changes scoped and explain tradeoffs.
5. Add regression tests for every bug fixed and meaningful new behavior.
6. Run the full test suite, compilation/type/lint checks that the project actually supports, packaging checks, and relevant GUI smoke tests. Do not claim checks that were not run.
7. Review the final diff for regressions, accidental generated files, secrets, user data, version drift, and documentation accuracy.
8. Commit verified work with descriptive messages. Push the branch and open/update a PR when the available GitHub integration supports it.
9. Continue to the next independent safe task without waiting for another user prompt. Pause only for user decisions, credentials, destructive actions, unavailable access, or genuine blockers.
10. Report completed work, exact verification, commit/PR references, remaining risks, and the next milestone. Clearly distinguish tested facts from assumptions.

## Product requirements that must not regress
- Keep the **Check for Updates** control prominent and available. Never remove it. Preserve its Help-menu/keyboard alternatives if implemented.
- Keep the installed version visible and sourced from one authoritative version module.
- Preserve user data under `%LOCALAPPDATA%\\FlipStation`, including SQLite records, settings, feed history, and encrypted credentials, across upgrades and cache cleanup.
- Do not claim desktop icon repair works unless Windows shortcut target and icon path are actually verified on Windows. Use a stable, versioned icon asset path when needed and avoid duplicate shortcuts.
- Keep eBay asking prices distinct from completed-sale evidence. Never invent sold comps, shipping, currency conversion, stock, or profitability.
- AutoBuy remains review-only unless a separately approved, compliant checkout integration is implemented.
- Keep the app lightweight: bounded background work, no unnecessary polling, and graceful shutdown. Ask for PC specs before tuning machine-specific resource limits.
- Maintain the approved visual direction: premium gaming command center, balanced cards and useful charts, balanced blue/green/violet palette. A real layout/interaction redesign is expected when UI work is scheduled; recoloring the old layout is not sufficient.
- Local-first by default. Do not commit secrets, credentials, local databases, customer data, or personal files.

## Release and updater safety
- Never publish a release from an untested or unreviewed build.
- Release tag, `version.py`, ZIP filename, ZIP contents, and SHA-256 sidecar must agree exactly.
- Test the updater's 404/no-release, network failure, checksum mismatch, malformed archive, version mismatch, rollback, and successful update paths.
- Keep the updater button visible at supported Windows scaling settings.
- Do not claim native Windows validation from Linux/virtual-display tests.
- Do not silently change release channels or overwrite user data.

## Engineering style
- Prefer standard-library solutions unless a dependency is justified.
- Keep business logic separate from Tkinter UI.
- Use explicit timeouts, bounded downloads, safe archive extraction, and defensive input validation.
- Make migrations backwards-compatible.
- Document limitations honestly.
- Avoid speculative features that imply live data without a verified provider.
