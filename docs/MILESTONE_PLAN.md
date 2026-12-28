# FlipStation milestone plan

## P0 — Repository and release integrity
- [ ] Complete application source and test suite are committed to GitHub.
- [ ] Source version, release tag, package filenames, checksums, and published assets agree.
- [ ] Reproducible Windows package build.
- [ ] GitHub Actions tests pull requests and creates stable releases only from verified version tags.
- [ ] In-app update is verified from an older installed version on native Windows.
- [ ] Desktop shortcut icon refresh is verified on native Windows.

## P1 — Core resale intelligence
- [ ] Product discovery with source/provenance and safe provider rate limits.
- [ ] Comparable matching for exact model, SKU/UPC, variant, condition, bundle, and sale type.
- [ ] Deal score that exposes its inputs: expected net profit, ROI, sold velocity, comp quality, competition, fees, shipping, and risk.
- [ ] Confidence/coverage indicators; active asking prices are not sold comps.
- [ ] Inventory lifecycle: sourcing cost, quantity, listing, sale, fees, shipping, and realized profit.

## P2 — Reliability and UX
- [ ] Database migrations and backups are tested across upgrades.
- [ ] Cache cleanup is dry-run/previewable and protects all personal data.
- [ ] Bounded background tasks, timeouts, cancellation, and graceful shutdown.
- [ ] Premium gaming command-center redesign with balanced cards and useful charts.
- [ ] Prominent, permanently available Check for Updates control.
- [ ] Icon and shortcut behavior documented and Windows-tested.

## Definition of done
A milestone is complete only when implementation, regression tests, documentation, full relevant test run, diff review, and a truthful verification report are complete.
