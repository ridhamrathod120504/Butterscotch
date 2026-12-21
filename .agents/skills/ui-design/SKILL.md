---
name: ui-design
description: Design and build user interfaces: pages, components, layouts, forms, dashboards, landing pages, and styling. Use whenever the user asks to build, style, redesign, or improve any UI, screen, or frontend, or mentions look and feel, layout, responsive, theme, dark mode, or components, even if they don't say "design".
---

# UI Design

## Before building
1. Read `design/design-system.md` (tokens), `design/ui-guidelines.md`, `design/accessibility.md`, and `design/components.md`. If the design system is still `TBD`, propose a direction from `PROJECT.md` (audience, tone), confirm with the user, and fill the tokens first.
2. Reuse existing components. Build a new one only if none fits; then register it in `design/components.md`.
3. Decide the screen's purpose and its single primary action before touching code.

## Build
- Mobile first; then tablet and desktop. Use tokens only: no hardcoded colors, spacing, or fonts.
- Implement **all states**: loading, empty, error, success, and disabled where relevant.
- Semantic HTML, labels, focus styles, keyboard support; contrast at least AA.
- Make deliberate typographic and layout choices that fit the product. Avoid generic template looks.
- Realistic content, not lorem ipsum. Specific button labels.

## Verify
- Check at about 360 / 768 / 1280px, with long text, short text, and no data.
- Tab through the page; check focus order and visible focus.
- Check dark mode if supported.

## Finish
Update `design/design-system.md` (new tokens), `design/components.md` (new components), and mention UI changes in `tracking/CHANGELOG.md`.
