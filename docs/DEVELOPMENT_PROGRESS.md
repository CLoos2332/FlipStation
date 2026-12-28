# Development progress

## Premium interface and lead matching milestone

### Implemented

- Replaced the old welcome strip and static overview with page-specific shell headings, live persistent update/version controls, a real-data six-month sold-price trend, inventory pipeline, realized-net card, and scored-opportunity table.
- Added product search and classification filters, and horizontal scrolling for the expanded comparable provenance table.
- Added normalized RSS product matching with SKU preference, configurable confidence, ambiguity checks, candidate evidence, manual correction, and URL duplicate suppression across feeds.
- Added provisional economics for a matched feed item only when a positive detected asking amount and qualifying product comparables exist. The amount remains labeled unverified.
- Migrated comparable records to retain manual/CSV source type and local entry/check timestamp.
- Documented the eBay completed-sales API boundary and a confirmed-sale CSV workflow in `docs/SOLD_DATA_SOURCES.md`.
- Added 9 tests; the suite now has 71 passing tests.

## Recovery and core functionality milestone

### Completed

- Created `FlipStation-Development` as a separate SHA-256 Git checkout based on remote `main`, preserving the original workspace and its restored files.
- Committed and pushed the v0.8.1 source recovery on `codex/recover-application-source`; verified the remote commit SHA.
- Reconstructed `docs/UI_DESIGN_SPEC.md` from the user's design requirements.
- Added the Inventory navigation page and persistent left navigation while keeping the update action and installed version visible in the application toolbar.
- Added local inventory records for acquisition, listing, actual sale costs, realized net profit, and ROI. The new table is created non-destructively in the existing SQLite database.
- Added a backward-compatible optional product condition/variation field and made it part of comparable matching and duplicate detection.
- Applied condition matching consistently to profit estimates, comparable evidence statuses, and deal scores.
- Added an IQR outlier check shared by product estimates and deal scoring. The comparable table labels excluded outliers; median, mean, and conservative estimates use the remaining evidence.
- Added transparent scoring for watched products from qualifying completed sales. Active listings, non-exact matches, stale/future records, and incompatible conditions are excluded. Scores have plain-language reasons and show insufficient evidence below the configured sample threshold.
- Updated the existing desktop shortcut in place. Native Windows inspection verified one shortcut, the Python GUI target, current app script arguments, working directory, and bundled ICO path.
- Added the Windows package builder, Linux and Windows CI gates, and tag-only release publishing after successful validation.
- Added reusable Normal and Gaming local workload profiles, with worker caps and lower process priorities.
- Opened draft PR #1 for the recovered source and inventory/scoring milestone.

### Files changed since the recovery commit

- `flipstation.py`
- `inventory.py`
- `deal_scoring.py`
- `update_helper.py`
- `tests/test_inventory.py`
- `tests/test_deal_scoring.py`
- `tests/test_store.py`
- `tests/test_feed_matching.py`
- `tests/test_maintenance.py`
- `tests/test_updater.py`
- `build_release.ps1`
- `.github/workflows/release.yml`
- `tools/Invoke-DevWorkload.ps1`
- `README.md`
- `CHANGELOG.md`
- `docs/DEVELOPMENT_PROGRESS.md`
- `docs/DEVELOPMENT_RESOURCE_PROFILES.md`
- `docs/SOLD_DATA_SOURCES.md`
- `feed_matching.py`

### Verification performed

- Full automated suite: 71 tests passed, preserving the existing 62 tests and adding nine checks for feed matching, ambiguity, deduplication, and comparable provenance.
- Python compilation passed for the application and business modules.
- `git diff --check` passed.
- Native Windows screenshot inspection passed with a temporary `LOCALAPPDATA` directory: the redesigned Overview, persistent seven-page sidebar, empty-data chart state, installed version, and prominent update button rendered. One inventory pipeline clipping issue was found and tightened in source; the follow-up screenshot was interrupted by user input, so the post-fix visual is not marked reverified. Earlier Tk scaling simulations at 1.0, 1.25, and 1.5 covered 1280×800, 1440×900, and 1600×1000; they did not change native Windows display settings.
- Current application tree passed the updater's package validation, including required inventory, scoring, and feed-matching modules.
- Windows package script produced a versioned ZIP plus checksum and notes with the new feed matcher included. The ZIP root, SHA-256, safe extraction, and absence of database or progress files were verified. This was a local package check, not a release publication.
- Normal and Gaming workload profiles were smoke-tested for their four/one-worker settings, caller environment restoration, and exit-code propagation.
- The development branch is pushed and remote-verified; draft PR #1 is open and tracks the current feature branch.
- Native Windows shortcut inspection and refresh passed after the first non-elevated save was denied. The existing shortcut was updated in place; no duplicate was created.

### Remaining limitations

- The release-automation workflow workaround and outlier refinements are committed and pushed; GitHub Actions run 52256029404 passed both Linux and Windows gates. This milestone still needs its own CI run after push.
- The product still uses Tkinter. This milestone restructures the shell and dashboard while retaining existing workflows. A post-fix visual review of every page and native scaling remains outstanding.
- RSS matching is heuristic and configurable; close candidates remain uncertain until manually reviewed. Feed-based scores are provisional because the parsed asking amount is not a verified checkout total.
- There is no supported completed-sale API access for this application. Official eBay documentation says Marketplace Insights is restricted and unavailable to new users; sold evidence remains manual or CSV imported. See `docs/SOLD_DATA_SOURCES.md`.
- The first GitHub Actions attempt showed that `actions/checkout` cannot fetch this repository's SHA-256 commit ID. The workflow downloads the exact GitHub archive instead; that workaround was verified in run 52256029404.

### Next milestone

Verify this milestone in Linux/Windows CI. Revisit the compact pipeline screenshot when the UI can be inspected without interrupting the user's window control, then continue the release-candidate checks.
