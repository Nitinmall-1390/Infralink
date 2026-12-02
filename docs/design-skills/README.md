# Design skills vendored into this project

These two open-source "skills for AI coding agents" are the method behind `DESIGN.md`
and the visual quality bar of this repository.

## 1. impeccable — pbakaus/impeccable (Apache-2.0)

Design-language skill: 1 skill, 24 commands, 61 deterministic detector rules.
Source: https://github.com/pbakaus/impeccable

Distilled rules we enforce here (from its `craft-floor.md` + detectors):

**Verify**
- Contrast: body ≥ 4.5:1, large text ≥ 3:1; tint secondary text on colored surfaces, never gray.
- Depth: shadows need offset + soft blur; zero-offset colored halos are decoration.
- Spacing: more space above a heading than below; tight groups, generous separation.
- Type: body measure 65–75ch, display ≤ 6rem, tracking floor −0.04em, clear scale/weight steps.
- Motion: one authored moment per page; exponential ease-out from an already-visible default.
- States: hover, disabled, loading, error, empty everywhere.
- Browser surfaces: `::selection`, caret, focus rings, underline offset, tabular numerals.

**Refuse (defaults, unless the brief earns them back)**
- Kickers/eyebrows above headings (absolute ban)
- Same-size icon/heading/text card grids as page structure; nested cards
- Section numbers unless the sequence is real information
- Gradient text; glass/blur decoration; colored border-left > 1px; hard offset shadows
- Monospace as a "technical" costume (fine for real code/data)
- Emoji / unicode glyphs as icons — use an icon library (we use lucide-react)
- Bounce/elastic easing

To install the live skill for your own agent: `npx impeccable install`
(or copy `.claude/skills/impeccable/` from the repo).

## 2. ui-ux-pro-max — nextlevelbuilder/ui-ux-pro-max-skill (MIT)

Design-intelligence skill: 79 UI styles, 192 palettes, 74 font pairings, 119 UX guidelines,
192 industry rules, 22 stack guides. Source: https://github.com/nextlevelbuilder/ui-ux-pro-max-skill

Priority rule categories we apply:

1. Accessibility (critical): 4.5:1 contrast, alt text, keyboard nav, never remove focus rings.
2. Touch & interaction (critical): 44×44px min targets, 8px+ spacing, loading feedback.
3. Performance (high): lazy/decoded images, CLS < 0.1, no continuous render when off-screen.
4. Style selection (high): match product type; SVG icons, no emoji-as-icon.
5. Layout & responsive (high): mobile-first recomposition, zero horizontal scroll.
6. Typography & color: 16px base, 1.5 line-height, semantic design tokens.
7. Animation: context-aware timing, always honor `prefers-reduced-motion`.
8. Forms & feedback: visible labels, errors near fields.
9. Navigation: predictable, ≤ 5 primary items.
10. Charts/data: legends, tooltips, never color-alone meaning.

Pre-delivery checklist before shipping any UI: icon discipline, interaction feedback,
contrast ratios, focus states, reduced-motion, responsive breakpoints, resilient text
(headings/chips reflow without clipping; truncation has an accessible full-value path).
