# Infralink — Product & Design Truth

Single source of truth for visual and product decisions. Follow this file for every UI change.
Method: distilled from [impeccable](https://github.com/pbakaus/impeccable) (design skill for AI agents)
and [ui-ux-pro-max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) — see `docs/design-skills/`.

## Product truth

- **What:** Infralink resolves fragmented Indian government business registries into one permanent
  national identity — the UBID (`IN-` prefix, Crockford base32 body, mod-32 checksum).
- **Who:** GovTech operators and reviewers; developer-facing documentation aesthetic.
- **Surface modes:** landing page = *Persuade*; dashboard = *Operate*.
- **Real facts only:** registry numbers come from `entitynet.db`; endpoints are the real API
  (`/api/upload`, `/api/match`, `/api/cluster`, `/api/review`, `/api/ubid`, `/api/export`).

## Design system (tokens in `src/index.css`)

- **Fonts:** Inter (UI) + JetBrains Mono (only for real data: UBIDs, numbers, endpoints, code).
  Mono is never decorative.
- **Palette:** white canvas `#FFFFFF`, soft surfaces `#EEF1F3/#E5E8EB`, ink ladder `#262626 → #9EA6B1`,
  accents `#FC4C02` (primary) and `#FF7B72` (secondary/danger). No other hues. Dark surfaces are
  tinted ink, never pure black.
- **Radius:** signature card `0 12px 0 0`, mirrored `12px 0 0 0`, `4/8px` for small elements,
  `9999px` pills. Spacing on the 4px scale only.
- **Motion:** 0.15s ease-out for interactions; one authored ambient moment per page (hero orbit);
  everything respects `prefers-reduced-motion`.

## Quality floor (from impeccable `craft-floor.md`)

- Body/placeholder contrast ≥ 4.5:1; large text ≥ 3:1. Never gray-on-colored surfaces — tint instead.
- No kickers/eyebrows above headings. Headings carry emphasis with weight/size/accent color.
- No section numbers unless the sequence carries real information (pipeline steps do, capability rows don't).
- No cards nested in cards. No gradient text. No glass/blur decoration. Border-left accents ≤ 1px.
- Icons from lucide-react only — no emoji, no unicode glyphs as icons.
- Every interactive element: default, hover, focus-visible, active, disabled.
- Style `::selection`, focus rings, tabular numerals for data — these are craft signals.
- Mobile is recomposed, not shrunk: zero horizontal overflow at 390px.
