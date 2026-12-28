# FlipStation — Windows resale research application 0.8.1

A lightweight, local-first Windows desktop reseller research application. This release includes a simplified FlipStation monogram icon for the app window, in-app header and Windows desktop shortcut, alongside the existing resale research features. It uses Python's standard library only.

## Current development (unreleased)

The published baseline remains v0.8.1. The current development branch adds a persistent command-center shell, a data-backed research dashboard, a separate inventory ledger for actual sales and realized profit, transparent deal scoring, and RSS-to-product matching. These changes are not a published release yet.

- Inventory records track purchase and acquisition costs, listing details, actual selling fees, shipping, other transaction costs, sale date, realized net profit, and ROI.
- Deal scores use qualifying completed sales only. The conservative estimate is the nearest-rank 25th percentile; active asking prices never count as sold evidence.
- Watched products can store a condition or variation. Scoring excludes sold records with an incompatible or unknown condition when the watched product condition is specified.
- Profit estimates and comparable evidence labels use the same condition check.
- Four or more qualifying sold prices use a Tukey 1.5-IQR check; flagged outliers are identified and excluded from the displayed average and estimate.
- Feed discoveries are normalized and matched to saved products using identifiers, name overlap, configurable confidence, and ambiguity checks. Manual correction is available. A detected RSS asking amount can produce a clearly provisional score using the matched product's fees, shipping, condition, and qualifying sold comps; it is never treated as a confirmed checkout amount.
- The Overview chart uses stored qualifying completed sales only; the inventory pipeline and realized net card use saved inventory transactions.
- Comparable rows retain their source type and local entry/check timestamp. See [sold-data source limits and CSV workflow](docs/SOLD_DATA_SOURCES.md).
- The update button and installed version remain visible in the persistent application toolbar.

## Run on Windows

1. Install Python 3.10+ from https://www.python.org/downloads/windows/ and enable **Add Python to PATH**.
2. Extract the ZIP to a normal folder (not inside the ZIP preview).
3. Double-click `Run_FlipStation.bat`.
4. Double-click `Create_Desktop_Shortcut.bat` to create a desktop shortcut using the bundled simplified FlipStation monogram icon.
5. Your local data remains in `%LOCALAPPDATA%\FlipStation\flipstation.db` across application updates.

## What's new in 0.6.2 — update-channel migration fix

- Existing installations with an empty update repository setting now migrate automatically to `CLoos2332/FlipStation`.
- The update checker also falls back to the built-in repository if a legacy setting is blank.
- Added a regression test for the migration.

## What's new in 0.7.7 — TradeStop-style Cache Clear

- Added a dedicated **Cache Clear** section in Settings.
- One confirmation automatically clears regenerable Python bytecode and temporary cache files and removes redundant byte-identical application copies while retaining one verified copy.
- Preserves the entire `%LOCALAPPDATA%\FlipStation` user-data directory, including the SQLite database, feed history, and encrypted eBay credentials.
- Protects hidden configuration, required application files and scripts, backup folders, virtual environments, and old-version folders.
- Added regression tests for cache cleanup, duplicate verification, and protected-data boundaries.

## What's new in 0.7.4 — more readable theme and visible updater

- Lifted the dark graphite surfaces to a softer mid-slate palette while retaining N64 red, green, blue and yellow accents.
- Moved the update control into its own full-width software strip so Windows display scaling and a crowded header cannot push it out of view.
- Kept the installed version visible beside the updater control.

## What's new in 0.7.3 — simplified application identity

- Replaced the busy collectible artwork with a clean FlipStation monogram using charcoal, red, silver and white.
- Bundled matching PNG and multi-resolution ICO assets for the app header, Windows window and desktop shortcut.
- Added an automated packaging test to catch missing or invalid icon assets.

## What's new in 0.7.2 — stronger active-listing research quality

- Validates eBay active listing prices and listing URLs before using them.
- Deduplicates repeated results and ranks listings by known item-plus-shipping total, placing unknown shipping after known totals.
- Keeps missing shipping as unknown; it is never silently treated as free or applied as a buy cost.

## What's new in 0.6.1 — update-channel defaults and updater hardening

- Set the default GitHub update channel to `CLoos2332/FlipStation`; the repository field is prefilled and retained in local settings.
- Kept `version.py` as the only version source (`VERSION = "0.7.4"`). Window title, header chip, footer, Settings, updater comparison and tests all read this source.
- Hardened update archive validation: one expected root folder, bounded file count and expanded size, path traversal and symlink rejection, required-file checks, and release-tag/package-version agreement.
- Improved install replacement to stage beside the install directory and swap the application folder with a rollback path.
- Added regression coverage for release/package version mismatch.

## What's new in 0.6.0 — in-app updater and authoritative version display

- Added a single authoritative version source in `version.py` (`VERSION = "0.6.0"`). The window title, header version chip, footer, updater comparison and release package all read from that source to prevent version-label drift.
- Added a **Check for updates** button in the application header. It checks the configured public GitHub Releases repository, offers to download/install a newer release, verifies the ZIP against a SHA-256 sidecar, and applies it after the app exits.
- Added rollback-capable detached update helper. It stages and validates the archive before replacing application files, backs up the previous application folder, and relaunches FlipStation after the update.
- Product/comparable/feed database and encrypted eBay credentials remain under `%LOCALAPPDATA%\FlipStation`, outside the application install folder, and are not overwritten by app updates.
- Added a one-time update channel field under Settings → FlipStation updates.

### One-time update channel setup

The in-app updater is preconfigured for **`CLoos2332/FlipStation`**. The repository must exist, be public, and have a published GitHub Release before update checks can succeed. Future releases must attach two assets using the exact names below. Each future release must attach two assets using the exact names below:

- `FlipStation_vX.Y.Z_Windows.zip`
- `FlipStation_vX.Y.Z_Windows.zip.sha256` (first whitespace-separated value is the 64-character SHA-256 digest)

For example, version `0.7.4` must publish `FlipStation_v0.7.5_Windows.zip` and `FlipStation_v0.7.5_Windows.zip.sha256`. The ZIP must contain one top-level `FlipStation/` folder with the application files. The updater intentionally refuses releases missing the checksum or with an invalid archive. Do not use a repository containing private credentials or user data. The update feed is not active until a matching public GitHub Release is published.

## What's new in 0.5

- Replaced the dated dark charcoal interface with a bright, playful game-inspired visual system: soft lavender, mint, peach and warm ivory surfaces with coral primary actions.
- Added a welcoming 'level up your flips' hero strip, colorful stat tiles, player-mode badge and emoji-led navigation.
- Improved hierarchy, spacing, typography, table row height, selection colors, form fields and button hover states.
- Kept the selected UFC-themed red/silver artwork as the app identity, paired with a lighter interface so the icon remains the brand accent.

## What's new in 0.4

- Refined layout, branded header and footer, improved typography, table row spacing and status colors.
- The simplified FlipStation monogram is used in the app header, Windows window icon, and desktop shortcut icon.
- Sold-comparable table now explains whether each stored record is included or excluded (too old, future date, non-exact match, invalid price, etc.).
- Comparable imports and manual entry skip duplicate records instead of inflating sample counts.
- Product and comparable source links are validated as HTTP/HTTPS before opening or saving; feed discoveries also use safe external-link validation when opened.
- eBay active-listing prices retain their actual currency code. Non-USD listings cannot silently be applied as USD acquisition costs.
- Added a **Test saved credentials** action to verify that eBay application credentials can obtain an OAuth token.
- Local SQLite uses a busy timeout, WAL journaling, and indexes for comparable and feed lookups.
- Feed scans cannot overlap; closing the application safely ignores late background results.
- More defensive calculation validation for corrupted or non-finite product settings.
- Expanded automated suite from 7 to 15 tests.

## Features

### Product and profitability research

- Product watchlist with SKU/UPC, category, retailer, product URL, purchase cost, fees, shipping, quantity and per-product profitability rules.
- Dated sold-comparable records with marketplace, sale price, buyer-paid shipping, condition, exact-match flag and source URL.
- CSV comparable importing with batch validation and duplicate skipping.
- Median and conservative nearest-rank 25th-percentile resale estimates.
- Estimated net profit and ROI, with configurable minimum profit, ROI, comp count and recency requirements.
- Invalid, stale, future-dated and non-exact comparable records are excluded from the eligibility calculation and visibly labeled.
- Eligibility is a research/review decision only; it does not initiate purchases.

### eBay research

- Read-only eBay Browse API active-listing search.
- Displays asking price, returned shipping, currency, condition and listing URL.
- A listing can be applied as a product's acquisition-cost estimate only when the API provides shipping and the listing is in USD. Verify tax, final checkout total, condition and variation.
- One-click eBay completed/sold search for manual verification.
- App ID and Cert ID are encrypted with Windows DPAPI for the current Windows user.
- Test saved credentials verifies the app-level OAuth token flow.

### Deal feed scanner

- User-configured RSS / Atom feeds.
- Low-frequency 30-minute scans while the application is open.
- New discoveries, source link, publication date and simple price text extraction.
- Feed alerts are discovery signals, not proof of stock, authenticity, exact product match or a profitable deal.

## eBay setup

1. Create an eBay Developer account and a Production application keyset at https://developer.ebay.com/.
2. Copy the **App ID (Client ID)** and **Cert ID (Client Secret)**.
3. Open FlipStation → Settings → eBay Browse API credentials.
4. Enter both credentials and select **Save encrypted eBay credentials**.
5. Select **Test saved credentials**. A successful result confirms the app-level OAuth token request.
6. Open Market Research, enter a product name or SKU, and select **Search live eBay listings**.

Never paste credentials, retailer passwords, or payment-card details into chat or a public issue. Do not share the local DPAPI credential file. eBay active listings are asking prices, not completed sales.

## Sold comparable research

Use **Open eBay sold search** in Market Research. Verify the exact product, condition, grade, size/variation, sale type, and sale date. Add verified sales manually or import a CSV into Sold Comparables.

CSV columns:

Required: `sold_date,marketplace,sold_price`

Optional: `buyer_shipping,condition,exact_match,url`

```csv
sold_date,marketplace,sold_price,buyer_shipping,condition,exact_match,url
2026-12-20,eBay,139.99,0,New sealed,1,https://www.ebay.com/itm/example
2026-12-22,Mercari,145.00,5,New sealed,1,https://www.mercari.com/example
```

The example rows are illustrative only, not real sales. Import only genuine completed transactions. Duplicate imports are skipped. The app cannot independently confirm that a user-entered/CSV row is a genuine transaction; inspect the source listing and match quality.

## Important limitations / not yet connected

- eBay Browse API integration searches **active listings only**. It does not provide sold-history data in this app. eBay Product Research/Terapeak availability is account/program dependent; sold comps currently require manual verification and entry/CSV import.
- StockX, Mercari and TCGplayer are research destinations, not live completed-sales API integrations in this build.
- RSS/Atom feed monitoring is not a universal retailer inventory monitor and does not guarantee restock detection.
- AutoBuy is currently a profitability eligibility/review queue. It does **not** place orders or store payment cards, retailer passwords or payment tokens. Retailer-authorized checkout integrations and secure payment tokenization must be built and approved retailer by retailer.
- The application does not bypass queues, CAPTCHA, purchase limits, access controls or retailer terms.
- The app has been code-reviewed, unit-tested and startup/shutdown smoke-tested in a virtual display in the development environment. A native Windows GUI run and live eBay account test still need to be completed on the user's PC.

## Quality checks

Run from the extracted application folder:

```bat
Run_Tests.bat
```

Or:

```bat
python -m unittest discover -s tests -v
```

The automated tests cover conservative profit/ROI math, date and exact-match exclusions, shipping inclusion, invalid rule handling, comparable status explanations, eBay token/active-listing normalization, currency preservation, and duplicate prevention in the local database.

## Data and privacy

Product, comparable and feed data are stored locally in SQLite under `%LOCALAPPDATA%\FlipStation`. eBay credentials are encrypted using Windows DPAPI and are bound to the current Windows user. No payment-card details are collected or stored by this MVP. Back up your local database separately if you want to preserve it when moving to another PC.

## v0.6.3 update-check behavior
If the repository exists but no GitHub Release has been published, the app now explains that condition directly. This is expected until the first stable release includes the matching Windows ZIP and SHA-256 sidecar.


## Application icon

The simplified FlipStation monogram is bundled as both `FlipStation.ico` (multi-resolution Windows icon for the app window and desktop shortcut) and `FlipStation_icon.png` (in-app header branding). The desktop shortcut helper points to the bundled ICO.


## Theme
The current interface uses an aurora-inspired palette based on midnight and cobalt blues, icy cyan, teal, aurora green and restrained violet. The update control remains in a dedicated software strip below the header.

## Update controls (v0.7.6)
The update checker is available from the prominent software toolbar, the Help menu, or Ctrl+U. Network checks and downloads run on worker threads; UI updates are marshalled back to Tk's main event loop. Releases must include the exact versioned Windows ZIP and matching `.sha256` asset.

## Desktop shortcut and icon
The approved simplified FlipStation monogram is bundled as `FlipStation.ico` at multiple Windows icon resolutions. On a successful in-app update, the detached updater refreshes the existing `FlipStation.lnk` desktop shortcut to point to the updated application and icon. The `Create_Desktop_Shortcut.bat` helper is also available for manual repair if Windows blocks shortcut updates or the shortcut was deleted.
