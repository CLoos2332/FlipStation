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
- Keep the app lightweight: bounded background work, no unnecessary polling, and graceful shutdown.
- Maintain the approved visual direction: premium gaming command center, balanced cards and useful charts, balanced blue/green/violet palette. A real layout/interaction redesign is expected when UI work is scheduled; recoloring the old layout is not sufficient.
- Local-first by default. Do not commit secrets, credentials, local databases, customer data, or personal files.

## Adaptive local Codex workload protection — mandatory

This policy governs **Codex and other development tools running locally on the user's PC**. It does not describe FlipStation's runtime resource budget. Apply the same intent to local builds, tests, packaging, indexing, scripts, and other development-time jobs.

Known workstation: AMD Ryzen 7 7800X3D (8 cores / 16 threads), 32 GB RAM, NVIDIA RTX 4070 SUPER, SSD/NVMe. Gaming and other foreground interactive workloads take priority over development speed.

### Core rules
- Prefer cloud Codex execution for heavy or long-running work when the task and repository access support it. ChatGPT cloud reasoning and Codex cloud tasks generally run remotely; do not describe them as consuming the user's local CPU/GPU.
- Apply local resource limits only to work actually running on the user's PC. Keep local orchestration, editor, and monitoring overhead lightweight.
- Never use the GPU for routine builds/tests unless a task genuinely requires it.
- Never terminate user applications, alter Windows global power plans, or change game settings to make room for development work.
- Do not claim automatic game detection or resource enforcement unless the actual execution environment implements and verifies it.

### Normal / idle-PC profile
When the PC is idle or lightly used and system headroom is healthy:
- Allow moderate parallelism, normally no more than 2 concurrent heavy local jobs.
- Keep build/test worker counts bounded (start around 4 workers total, not all 16 logical threads); increase only when measured headroom justifies it.
- Aim to keep Codex-related local memory use below roughly 8 GB, leaving substantial memory for Windows and user applications.
- Avoid simultaneous duplicate builds, test runs, or expensive repository scans.

### Gaming / high-demand profile
When a game or another demanding foreground workload is active, or system pressure is high:
- Reduce heavy local development concurrency to one job and one worker where configurable.
- Defer or pause long tests, packaging, benchmarks, bulk indexing, and other CPU/disk-heavy tasks when safe; continue lightweight independent work or use cloud execution.
- Aim to keep Codex-related local memory use around 2–3 GB or lower where practical.
- Preserve game responsiveness first. Do not promise a strict CPU or RAM cap unless the runner actually supports and verifies one.

### Detection and transitions
- Use process/system-load detection only where supported by the actual local runner or a transparent helper script. If reliable automatic detection is unavailable, provide clearly documented normal and gaming profiles or ask before starting a heavy local job; do not pretend the switch is automatic.
- Switch conservatively when gaming/high load is detected. Return to normal parallelism only after sustained headroom.
- Do not upload process lists or private application-usage details.
- Report whether a task ran locally or in the cloud when that distinction materially affects resource use, and disclose any workload that could not be throttled.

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
