# Development progress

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
- `tests/test_maintenance.py`
- `tests/test_updater.py`
- `build_release.ps1`
- `.github/workflows/release.yml`
- `tools/Invoke-DevWorkload.ps1`
- `README.md`
- `CHANGELOG.md`
- `docs/DEVELOPMENT_PROGRESS.md`
- `docs/DEVELOPMENT_RESOURCE_PROFILES.md`

### Verification performed

- Full automated suite: 62 tests passed.
- Python compilation passed for the application and business modules.
- `git diff --check` passed.
- Native Windows Tk startup smoke passed with a temporary `LOCALAPPDATA` directory: seven navigation pages, Inventory controls, and the persistent update button were present. Tk scaling was simulated at 1.0, 1.25, and 1.5 in 1280×800, 1440×900, and 1600×1000 windows; the update control remained inside the workspace.
- Current application tree passed the updater's package validation, including required inventory and scoring modules.
- Windows package script produced a versioned ZIP plus checksum and notes. The ZIP root, SHA-256, safe extraction, and absence of database or progress files were verified. This was a local package check, not a release publication.
- Normal and Gaming workload profiles were smoke-tested for their four/one-worker settings, caller environment restoration, and exit-code propagation.
- The development branch is pushed and remote-verified; draft PR #1 is open and tracks the current feature branch.
- Native Windows shortcut inspection and refresh passed after the first non-elevated save was denied. The existing shortcut was updated in place; no duplicate was created.

### Remaining limitations

- The release-automation workflow workaround and outlier refinements are committed and pushed; GitHub Actions run 52256029404 passed both Linux and Windows gates.
- The scaling run simulated Tk scaling values; native Windows system display settings were not changed. The application remains Tkinter-based, so the reconstructed design specification is not yet fully realized as the requested premium structural redesign. A visual UI review remains to be performed.
- Deal scoring applies to watched products with saved sold comps. RSS feed leads are not automatically matched to products and remain unscored.
- There is no completed-sale API integration. Sold evidence is still manual or CSV imported.
- The first GitHub Actions attempt showed that `actions/checkout` cannot fetch this repository's SHA-256 commit ID. The workflow now downloads the exact GitHub archive instead; the corrected run still needs to be observed on GitHub.

### Next milestone

Verify the corrected GitHub Actions run, then continue with source quality metadata, deal-feed linking, and visual polish before preparing a release candidate.
