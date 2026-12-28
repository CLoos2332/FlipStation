# Changelog

## Unreleased development

- Rebuilt the primary application shell around persistent section navigation, page-specific context, tighter navy/cobalt surfaces, accessible contrast, and consistent cyan actions while keeping Check for Updates and the installed version in a permanent toolbar.
- Replaced the overview with stored-data KPI cards, a six-month qualifying sold-price trend, an all-status inventory pipeline, and an evidence-gated opportunity table with an honest empty state.
- Added product search and opportunity classification filters; added a horizontal scroll control to the wider comparable evidence table.
- Added normalized RSS product matching with identifier preference, configurable confidence, ambiguity detection, candidate evidence, manual correction, and cross-feed source-URL deduplication.
- Added provisional lead scores only for matched products with a positive feed asking amount and qualifying sold evidence. The UI labels the asking amount as unverified and explains the fee, shipping, condition, and comparable inputs.
- Added comparable source type and local entry/check timestamps for manual and CSV records; documented that eBay Marketplace Insights sold history is restricted and unavailable to new users, and clarified the confirmed-sale CSV workflow.
- Expanded regression coverage to 71 passing tests, including feed matcher confidence, ambiguous candidates, manual match persistence, source URL duplicates, and comparable provenance.
- Recovered the complete v0.8.1 application source, assets, and tests onto a SHA-256-compatible development branch; added the reconstructed `docs/UI_DESIGN_SPEC.md`.
- Replaced the top tab strip with persistent left navigation for Overview, Products, Sold Comparables, Market Research, Deal Scanner, Inventory, and Settings. Kept Check for Updates and the installed version visible above every page.
- Added a separate SQLite inventory ledger with acquisition, listing, and actual sale values; realized net and ROI use recorded transaction amounts only.
- Added a backward-compatible product-condition column and included condition/variation in sold-comparable matching and duplicate identity.
- Applied condition matching consistently to estimated profitability, comparable evidence statuses, and deal scores; mismatched or unknown conditions are excluded when product condition is known.
- Added a transparent Tukey 1.5-IQR sold-price outlier check for samples of four or more records; flagged sales are labeled and excluded from mean, conservative estimate, and deal score.
- Added product search, status filtering, sorting, editing, deletion, and an optional product image path in Inventory.
- Added an explainable 100-point deal score for watched products using only exact, condition-compatible, recent completed sales, conservative resale value, fees, shipping, expected net, ROI, recency, price spread, and 30-day sales count.
- Hardened update archive checks to require the new inventory and deal scoring modules.
- Added a Windows release build script that checks tag/version agreement, creates the versioned ZIP and SHA-256 sidecar, prepares notes from the changelog, and validates the archive before returning artifacts.
- Added GitHub Actions test gates on Linux and Windows, package validation on Windows, and tag-only GitHub Release publishing after both jobs pass. CI downloads an exact GitHub source archive because the SHA-256 repository cannot be fetched by the standard checkout action.
- Added reusable Normal and Gaming local development profiles with bounded worker variables, lower process priority, explicit user selection, and environment restoration.
- Updated the existing Windows Desktop shortcut in place to the recovered app and multi-resolution F/S monogram icon; verified its target, arguments, working directory, icon path, and single-shortcut count on Windows.
- Added regression coverage for inventory persistence and sale calculations, scoring exclusions and breakdown inputs, comparable identity, package module requirements, and current-tree package validation.

## v0.8.1
- Rebuilt the approved simplified FlipStation monogram into a verified multi-resolution Windows ICO (16–256 px).
- Added a dedicated PowerShell shortcut refresh helper with explicit application, Python runtime and icon paths.
- The detached updater refreshes the existing desktop shortcut after a successful update; the new app also performs a one-time startup repair, covering updates launched by older updater versions.
- Kept shortcut-refresh failures non-fatal: a successful application update is not rolled back if Windows blocks desktop shortcut access.
- Updated the manual shortcut helper to use the same centralized PowerShell implementation.


## v0.8.0
- Restored a clearly visible, dedicated Check for Updates toolbar with the installed version and verified-install messaging.
- Strengthened the aurora-inspired game dashboard palette with brighter cobalt panels, clearer surface separation, and restrained aurora-green actions.
- Rebuilt the Windows ICO at multiple resolutions from the approved simplified FlipStation monogram artwork.
- Updated the desktop shortcut helper to refresh the existing shortcut and explicitly use the bundled FlipStation.ico.
- Kept local product, comparable, feed, settings, and credential data outside the update package replacement boundary.

## 0.7.7 — TradeStop-style Cache Clear

- Added a dedicated **Cache Clear** control under Settings with one confirmation and no per-file selection.
- Automatically removes regenerable `.pyc`, `.pyo`, `.tmp`, `.temp`, and `__pycache__` content within the application folder.
- Finds byte-identical duplicate application files by SHA-256 and removes redundant eligible copies while retaining one verified copy.
- Preserves all user data under `%LOCALAPPDATA%\FlipStation`, including product/comparable/feed databases and encrypted eBay credentials.
- Protects hidden configuration, required application files and scripts, backups, virtual environments, and old-version folders.
- Added six regression tests for cleanup behavior and protected-file boundaries.

# FlipStation changelog

## 0.6.1 — default release channel and updater hardening

- Set the default update repository to `CLoos2332/FlipStation`; Settings is prefilled rather than asking the user to configure an owner/repository manually.
- Confirmed all visible version labels and update comparisons read from `version.py` as the single source of truth.
- Hardened update archive validation against path traversal, symbolic links, oversized archives, excessive file counts, unexpected root folders, missing app files and mismatched release/package versions.
- Improved update staging and application-folder swap with rollback on failure.
- Added regression coverage for release/package version mismatch.
- Important: the GitHub repository still needs to be created and published as public, with a release asset, before the in-app update button can reach a live update channel.


## 0.6.0 — one-click update foundation and authoritative versioning

- Added `version.py` as the single source of truth for the current build (`0.6.0`).
- Added visible version labels in the window title, header and footer; updater version comparison uses the same constant.
- Added a top-level **Check for updates** action and a one-time public GitHub release repository setting.
- Added HTTPS release metadata/download handling and SHA-256 verification before install.
- Added detached updater with archive path validation, staged install, previous-version backup, rollback and relaunch.
- Kept SQLite data and encrypted eBay credentials outside the install directory so app updates do not overwrite user data.
- Added automated tests for version display source and version ordering.

## 0.5 — Bright game-inspired interface refresh

- Replaced the dark charcoal palette with a lighter, friendlier ivory, lavender, mint, peach and coral visual system.
- Added a playful welcome banner, player-mode badge, emoji navigation and pastel dashboard stat cards.
- Improved table readability, selection states, typography, padding and form-field contrast.
- Added button hover feedback and updated application/feed-reader version metadata.
- Preserved the user's selected UFC-themed red/silver brand icon.
- Verified application startup and clean shutdown under a virtual display; all 15 existing automated tests pass.


## 0.4 — Visual polish, evidence quality and reliability

- Refined the charcoal / red / silver visual system, typography, spacing, tables, branded header and footer.
- Added the selected UFC-themed red/silver artwork to the app header; verified multi-resolution Windows ICO remains bundled for the window and desktop shortcut.
- Added per-comparable inclusion/exclusion explanations so stale, future-dated, non-exact and invalid records are visible but not counted.
- Added duplicate detection for manual comparable entry and batch CSV imports.
- Preserved actual eBay listing currency and blocked non-USD listings from silently becoming USD purchase costs.
- Added a saved-credential OAuth connection test.
- Added safe HTTP/HTTPS validation for product, comp and feed-discovery links.
- Added SQLite busy timeout, WAL journaling and lookup indexes.
- Prevented overlapping RSS/Atom scans and guarded background callbacks during shutdown.
- Hardened profit calculations against invalid or non-finite product rules.
- Expanded automated test suite from 7 to 15 tests.

## 0.3 — Market Research and brand refresh

- Replaced the previous blue/green icon with the user's selected red/silver UFC collectible design.
- Regenerated multi-size Windows ICO and updated PNG branding assets.
- Added eBay Browse API OAuth client-credentials integration for active listings.
- Added encrypted Windows DPAPI credential storage.
- Added active listing details, item + displayed shipping totals, open listing, and apply listing as product acquisition-cost helper.
- Added one-click eBay sold/completed search; sold records remain manually verified/imported.
- Hardened comparable calculations against future-dated, stale, non-exact and non-finite data.
- Made CSV import validate all rows before committing a single batch.
- Moved feed database writes back to the UI thread after background network reads.
- Clarified that AutoBuy is an eligibility/review queue and not a live checkout integration.
- Added automated calculation and eBay response-normalization tests.
- Kept standard-library-only runtime and low-frequency feed polling.

## v0.6.3
- Shifted the interface to a darker, muted slate palette with softer contrast to reduce visual glare while retaining readable text and recognizable status colors.
- Distinguished an existing GitHub repository with no published releases from a genuine update-check failure. The updater now explains that the first release and its assets must be published instead of showing a generic HTTP 404 error.
- Added regression coverage for the no-release GitHub response.


## 0.7.0 — Nintendo 64 color system and update-channel verification

- Reworked the interface around the Nintendo 64 logo palette: red, green, blue and yellow accents on a dark graphite foundation.
- Reduced broad high-saturation surfaces; reserved vivid colors for focused actions, selection and status cues.
- Improved updater diagnostics: a 404 from GitHub's latest-release endpoint is no longer automatically treated as proof that the repository exists. The updater verifies repository access separately and distinguishes an empty release channel from a missing/private repository.
- Reworded the initial-release information dialog as a connected-channel status rather than an update failure.
- Added regression tests for empty-release and inaccessible-repository cases.


## 0.7.1 — Windows-safe update archive validation

- Fixed a compatibility issue in update archive validation so normal ZIP directory entries are accepted.
- Hardened extraction against Windows alternate data streams, reserved device names, trailing-dot/space paths, duplicate paths and special filesystem entries.
- Added regression tests for valid directory entries and Windows-specific unsafe archive paths.

## 0.7.2 — stronger active-listing research quality

- Normalized eBay Browse API results through a dedicated validation path; malformed/non-finite/non-positive prices are excluded.
- Validated listing and image links as HTTP(S) before retaining them.
- Deduplicated repeated API results by eBay item ID (with URL/title fallback).
- Added explicit landed total (`item price + returned shipping`) and sorted known landed totals ahead of unknown-shipping listings.
- Kept unknown shipping clearly unknown; these listings cannot be applied as acquisition cost.
- Added regression tests for duplicate results, shipping-aware ordering, malformed prices, unsafe links and empty queries.


## 0.7.3 — simplified desktop and application icon

- Replaced the previous busy collectible artwork with a cleaner FlipStation monogram mark using the established charcoal, red, silver and white brand palette.
- Regenerated the multi-resolution Windows ICO used by the app window and desktop shortcut.
- Updated the header PNG so the in-app brand mark and Windows shortcut use the same identity.
- Added a packaging regression test to ensure both icon assets remain present and valid.


## 0.7.4 — softer contrast and persistent updater access

- Lightened the graphite background, panels and secondary surfaces to reduce the overly dark appearance while preserving the Nintendo 64 accent colors.
- Moved the update button out of the crowded brand header into a dedicated full-width software strip. This keeps it visible at common Windows display-scaling settings and smaller window widths.
- Displayed the installed build next to the update control for easier confirmation of which version is running.


## 0.7.5 — aurora color palette

- Replaced the previous graphite/N64 accent palette with colors inspired by the supplied northern-lights wallpaper: midnight and cobalt blues, icy cyan, teal, aurora green and restrained violet.
- Kept the background and panels distinct and mid-tone so the application is not excessively dark and text remains readable.
- Preserved the existing update strip and its prominent placement; this release is a palette-only visual adjustment, with no change to updater behavior or stored data.

## v0.7.6
- Restored a prominent, left-aligned Check for Updates control in the dedicated software toolbar.
- Added a Help-menu update command and Ctrl+U shortcut as redundant ways to reach the same updater.
- Moved updater worker results through a main-thread UI queue so Tk widgets are only touched by the Tk event loop.
- Kept update checking asynchronous and preserved SHA-256 verification and rollback-based installation.
