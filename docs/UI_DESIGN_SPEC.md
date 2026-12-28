# FlipStation UI Design Specification

## Product direction

FlipStation is a Windows resale research workstation. Its interface should feel like a premium gaming command center while keeping research evidence and money calculations easy to inspect. Prioritize readable information density, clear actions, and honest data states over decorative effects.

## Visual system

- Use deep navy as the application foundation, with layered cobalt and blue-gray panels.
- Use cyan and aurora green for primary actions, positive results, and focused states. Use violet sparingly for secondary emphasis. Reserve red and amber for errors and caution.
- Keep text contrast high. Use muted blue-gray for secondary labels, never for critical values or controls.
- Use a modern Windows-friendly sans serif such as Segoe UI. Establish a consistent scale for page titles, section headings, body copy, table labels, and helper text.
- Use consistent spacing, alignment, corner treatment, and panel borders. Prefer calm surfaces over repeated gradients or glows.
- Use icons consistently and pair unfamiliar icons with text labels.

## Application frame and navigation

- Provide persistent primary navigation for Overview, Products, Sold Comparables, Market Research, Deal Scanner, Inventory, and Settings.
- Keep page content inside a stable shell with a clear title, useful subtitle, and primary action area.
- Keep **Check for Updates** prominently visible in the main application toolbar on every section. Show the installed version next to it. Preserve keyboard and menu access, loading, success, no-update, and error states.
- Ensure the frame reflows at common laptop and desktop window sizes and Windows display scaling. Avoid fixed-width layouts that clip the toolbar or essential actions.

## Section requirements

### Overview

- Show concise cards for tracked products, research coverage, current opportunities, inventory exposure, and realized results where those values exist.
- Use charts only when backed by stored application data. Label the period, unit, and source. Never fill missing history with invented values.
- Provide useful empty states with a direct next action, such as adding a product or recording a sale.
- Show a compact recent activity list when real activity records are available.
- The sold-price trend groups qualifying stored completed sales by month and shows median landed sale price. Empty months remain empty; no history is synthesized.
- The inventory pipeline counts saved records in each of the seven supported statuses. Realized net includes Sold records only.
- The opportunity list is populated only from products that pass their saved evidence sample threshold.

### Products

- Present product identity, SKU or model, category, acquisition assumptions, comparable coverage, and estimated profitability in a scannable table or card list.
- Make search, filters, sorting, add, edit, and delete actions clear. Explain which values are estimates.
- Keep product research connected to its comparable evidence and marketplace results.
- Provide direct search across product name, SKU, category, and retailer, plus an opportunity-classification filter.

### Sold Comparables

- Distinguish confirmed completed sales from active asking prices everywhere.
- Show sold date, marketplace, price, buyer-paid shipping, condition, match quality, source, and inclusion or exclusion reason.
- Provide summary statistics only from qualifying stored records. Expose sample count and date window; identify outlier handling.
- Make manual entry and CSV import understandable, validated, and reversible before save.
- Retain manual versus CSV source type, local entry/check time, and source URL when supplied.

### Market Research

- Mark active listings as asking-price evidence and completed sales as sold evidence.
- Show provider, retrieval time, currency, item price, shipping, and source link when available.
- Keep unsupported marketplaces clearly identified as external reference searches or manual research.

### Deal Scanner

- Treat feed items and marketplace results as leads until evidence confirms the item, price, availability, condition, and costs.
- Show a transparent score breakdown for cost, expected net, ROI, sold evidence, recency, quality, and uncertainty.
- Use the classifications Strong opportunity, Potential opportunity, Weak opportunity, and Insufficient evidence. Explain the classification in plain language.
- Include loading, empty, stale-data, partial-failure, and retry states.
- Show suggested product match, confidence, candidate evidence, and provisional economics for a matched lead with a detected asking amount. Always mark that amount unverified.

### Inventory

- Support Purchased, Researching, Ready to List, Listed, Sold, Returned, and Cancelled states.
- Show acquisition cost, listing details, transaction costs, and actual sale data separately.
- Label estimated profit and realized profit distinctly. Only calculate realized profit from recorded transaction values.
- Support search, filters, sorting, and editing without hiding the item's audit trail.

### Settings

- Group buying rules, marketplace credentials, update channel, data location, and maintenance controls into clear panels.
- Explain the scope of destructive actions before they run. Cache Clear must show candidate count and estimated recoverable space and preserve user records and credentials.
- Show credential connection status without exposing secrets.

## Interaction and accessibility

- Provide visible keyboard focus, sensible tab order, keyboard shortcuts for primary actions, and accessible labels for icon-only controls.
- Buttons must have consistent idle, hover, pressed, disabled, loading, success, and error states.
- Confirm only irreversible or consequential actions. Keep validation next to the relevant field and retain entered values after recoverable errors.
- Use non-blocking background work for network operations, with cancellation or safe shutdown behavior and clear progress feedback.

## Data integrity and visualization rules

- Every number displayed as market evidence must trace to stored or retrieved source data.
- Do not present active asking prices as sold prices or label an estimate as a realized outcome.
- Display currency and units. Identify missing, stale, partial, or insufficient evidence explicitly.
- Charts must handle empty and sparse data without fabricated points or misleading scales.

## Verification targets

- Test the persistent update control, navigation, dialogs, table sorting, keyboard focus, and major workflows at common Windows resolutions and 100%, 125%, and 150% scaling where a native Windows test environment is available.
- Verify contrast, clipping, and empty/error states with representative real and empty local databases.
- Do not mark native Windows behavior verified unless it was exercised on Windows.
