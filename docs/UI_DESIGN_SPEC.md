# FlipStation visual design specification

This document is the visual acceptance target for the next major UI redesign. The user explicitly selected the premium gaming command-center direction, balanced dashboard cards and useful charts, and a balanced blue/green/violet palette. The intended visual reference is the premium futuristic gaming command-center concept shown in the ChatGPT conversation: layered dark-navy/cobalt surfaces, luminous but restrained green/cyan/violet accents, refined typography, clear data hierarchy, and a polished desktop-workstation feel.

## Design intent
Build a genuinely redesigned desktop application, not a recolor of the existing Tkinter tabs. It should feel like a high-quality commercial gaming/market-intelligence workstation that is enjoyable to keep open while researching inventory.

## Visual system
- Base: deep navy and midnight blue, not pure black.
- Surfaces: several clearly differentiated cobalt/navy elevations with restrained borders, subtle gradients/glows where technically practical, and consistent corner radii.
- Primary accent: aurora green for positive opportunities, primary actions, and success.
- Secondary accents: electric/cool blue and cyan for navigation, active states, links, and information.
- Tertiary accent: violet for analysis, insights, secondary highlights, and chart series.
- Use semantic colors consistently. Do not use green to indicate an unverified deal or treat asking prices as sold evidence.
- Typography: modern, legible, deliberate hierarchy; compact labels and readable numerical values.
- Density: balanced. Avoid both empty oversized panels and cramped data grids.
- Motion: subtle and optional; no distracting animations or high idle CPU usage.
- Accessibility: strong text contrast, visible focus states, readable at common Windows scaling levels.

## Main application shell
- A polished navigation rail/sidebar with clear active state and icons for Overview, Products, Sold Comparables, Market Research, Deal Scanner, and Settings.
- A persistent top command bar with application identity, installed version, status, and a highly visible **Check for Updates** action.
- The update action is a permanent product requirement. It must not be removed, hidden in overflow, or pushed off-screen at supported desktop sizes/scaling. Keep Help-menu and Ctrl+U alternatives if present.
- Content region should adapt to window size and avoid clipping or inaccessible controls.

## Dashboard
Use balanced KPI cards for meaningful metrics such as watched products, qualified comparable coverage, deals passing rules, and potential profit. Include useful charts only when backed by real stored data (for example realized profit over time, pipeline distribution, or deal score distribution). Empty states should explain how to populate data; never invent sample figures as if real.

## Products
Present products as polished, scannable cards or rows with image/thumbnail where available, product identity, SKU/UPC, acquisition cost, estimated resale, estimated net profit, ROI, comp count/quality, and freshness. Provide a clear detail/research action. Unknown values must be explicitly marked.

## Sold comparables and market research
Prioritize evidence quality and traceability. Show sale price, shipping when known, condition, exact-match/variant status, sale date, source, and confidence. Visually distinguish completed sales from active asking prices. Do not blend the two.

## Deal scanner
Use a readable opportunity feed with source, product, observed price, estimated economics, evidence quality, and clear risk flags. Make scan status and last-updated time visible. Do not over-poll or perform unbounded background work.

## Settings and maintenance
Keep cache clearing explicit, previewable, and safe. Preserve local databases, credentials, watchlists, comp records, feed history, and backups. Keep update-channel configuration discoverable.

## Desktop icon
Use the approved simplified FlipStation monogram artwork and a multi-resolution Windows ICO. Shortcut repair must be tested on native Windows, including icon path and target. Bundling an ICO alone is not proof the desktop shortcut changed. Avoid creating duplicate shortcuts.

## Acceptance criteria
1. It is a genuine structural and interaction redesign, not merely new colors.
2. All major sections use the same visual language and component rules.
3. The persistent Check for Updates action is visible at supported resolutions and scaling levels.
4. No important content or actions are clipped at normal desktop window sizes.
5. Charts reflect actual application data and show honest empty states.
6. Product, comp, scanner, and profit values preserve source provenance and uncertainty.
7. UI remains responsive and resource-conscious.
8. Full tests pass and native Windows behavior is separately identified and verified.
9. Before/after screenshots at representative window sizes are included in the PR.
