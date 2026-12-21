# Accessibility  [static]

Target: WCAG 2.2 level AA.

- **Semantics first:** use the right element (`button`, `a`, `nav`, `main`, `label`, headings in order). Add ARIA only when native HTML can't do it.
- **Keyboard:** everything usable by keyboard, logical tab order, visible focus indicator, no keyboard traps, skip-to-content link, `Escape` closes dialogs, focus moves into and returns from modals.
- **Contrast:** text at least 4.5:1 (large text 3:1); UI components and focus rings at least 3:1.
- **Labels:** every form control has a programmatic label; errors are associated with fields (`aria-describedby`) and announced; don't rely on placeholder.
- **Images/icons:** meaningful images have `alt`; decorative ones `alt=""`; icon-only buttons have an accessible name.
- **Color and motion:** never use color alone to convey meaning; respect `prefers-reduced-motion`; no auto-playing content without controls; nothing flashes more than 3 times a second.
- **Responsive and zoom:** works at 200% zoom and 320px width without loss of content; text resizes.
- **Targets:** at least 24x24 CSS px minimum, prefer 44x44.
- **Dynamic content:** use `aria-live` for status messages; manage focus on route changes.
- **Test:** keyboard-only pass, screen reader spot check, automated check (axe/Lighthouse) before release.
