# FlipStation

Windows-first, local-first resale research application.

## Current release
The current packaged build is **v0.6.1**. The app's authoritative version is maintained in `version.py` in the Windows source package.

## Update channel
The Windows updater checks the latest stable GitHub Release in this repository. A release must include both assets with exact names:
- `FlipStation_vX.Y.Z_Windows.zip`
- `FlipStation_vX.Y.Z_Windows.zip.sha256`

The ZIP must contain one top-level `FlipStation/` folder. The checksum sidecar must contain the SHA-256 hex digest of the ZIP. The updater rejects missing/mismatched assets and versions that do not match the release tag.

## Current capabilities
- Product watchlist and local SQLite storage
- Dated sold-comparable records and CSV import
- Conservative resale estimate, net profit and ROI calculations
- eBay Browse API active-listing research (asking prices, not sold prices)
- RSS/Atom feed monitoring
- Windows DPAPI-protected eBay application credentials
- In-app GitHub Releases update checker with checksum validation and rollback-capable installer

## Important limitations
- Automated sold-history APIs are not yet integrated; sold comps must be verified and entered/imported.
- AutoBuy currently evaluates eligibility only. It does not place orders.
- No payment card details or retailer passwords are stored.
- Native Windows installation and live API checks must be validated on a Windows machine.

## Safety
Never commit API secrets, payment data, personal databases, or local credential files. See [SECURITY.md](SECURITY.md).
