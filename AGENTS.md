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

## Adaptive hardware protection — mandatory
The user's PC is an AMD Ryzen 7 7800X3D (8 cores / 16 threads), 32 GB RAM, NVIDIA RTX 4070 SUPER, SSD/NVMe. The user wants FlipStation to use somewhat more resources when the PC is otherwise idle, then automatically return to a conservative profile when a game or other demanding foreground workload starts. Gaming and video/streaming responsiveness take priority over scan speed.

Implement two cooperative profiles, with conservative defaults and hysteresis:

### Normal / idle-PC profile
Use only when no demanding foreground application is detected and system load/headroom is healthy:
- Target average CPU use attributable to FlipStation background work: up to 8% of total system CPU; do not treat this as a guaranteed hard cap.
- Limit background work to at most 2 worker threads, with bounded queues.
- Target FlipStation process memory below 1.5 GB; warn and throttle at 1.5 GB, pause nonessential jobs at 2 GB, and recover gracefully.
- At most 3 simultaneous network requests, with explicit timeouts, rate limits, and backoff.
- No dedicated GPU processing for ordinary research/scanning.

### Gaming / high-load profile
Switch promptly when a recognized game/full-screen 3D application or high system load is detected:
- Target average CPU use attributable to background work below 3% of total system CPU.
- Limit background processing to one worker and pause CPU-heavy scans, indexing, bulk imports and nonessential maintenance.
- Target process memory below 1 GB; at 1.25 GB throttle, and at 1.5 GB pause nonessential work and release reclaimable memory.
- At most 2 simultaneous network requests.
- Continue only lightweight essential operations; never interrupt or terminate other applications.

### Detection and safe transitions
- Use conservative, privacy-respecting local process/system-load signals; do not upload process lists or application usage.
- Do not rely solely on a brittle hard-coded game-name list. Combine configurable known-game detection, foreground/full-screen process hints, and system CPU/memory pressure.
- Provide a user-visible status showing the active profile and why it was selected, plus a manual conservative override.
- Use hysteresis and minimum dwell times to avoid rapid profile oscillation. Switch to gaming/high-load mode quickly; return to normal only after sustained low load and no demanding foreground app.
- Never change Windows global power plans, game settings, process priorities of other applications, or kill/suspend other applications.
- Run FlipStation's own background process at below-normal priority where appropriate, without degrading interactive UI responsiveness.
- If detection is unavailable or uncertain, choose the conservative gaming/high-load profile.
- No permanent background service or elevated administrator requirement solely for profile detection.
- Make thresholds configurable but provide safe defaults. Do not claim hard CPU/RAM enforcement when only cooperative scheduling and throttling exist.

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
