# UI Guidelines  [static]

## Always
- **Mobile first.** Design for narrow screens, then enhance. No horizontal page scroll. Touch targets at least 44x44px.
- **Every screen has all states:** loading (skeleton/spinner), empty (explain + next action), error (what happened + how to recover), success, and partial/offline where relevant.
- **Clear hierarchy:** one primary action per view; consistent spacing; align to the grid; generous whitespace.
- **Use tokens** from `design-system.md`. No hardcoded colors, sizes, or fonts. Reuse components from `components.md` before creating new ones.
- **Forms:** visible labels (not placeholder-only), inline validation with helpful messages, preserve input on error, disable submit only while submitting, show progress.
- **Feedback:** every action gets a response (toast, state change, confirmation). Confirm destructive actions; offer undo where possible.
- **Content:** plain language, specific button labels ("Save changes", not "Submit"), no lorem ipsum in finished work.
- **Performance:** optimize images, lazy-load below the fold, avoid layout shift, keep interactions under ~100ms feedback.
- **Dark mode:** if supported, define tokens for both; check contrast in both.

## Avoid
- Generic, templated looks: default fonts, purple-gradient-on-white cliches, cluttered cards. Make intentional choices that fit the product.
- Color as the only signal. Tiny low-contrast text. Disabled controls without explanation. Modals for things that should be pages.

## Verify before done
- Check at roughly 360px, 768px, and 1280px widths. Check keyboard navigation and focus. Check with real-length and empty content.
