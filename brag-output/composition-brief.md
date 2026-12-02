# Hyperframes / Brag-Slim Composition Brief: Infralink

## Objective
Create a 21.6-second crisp product showcase video (`brag.mp4`), still poster (`brag.jpg`), share copy (`share-copy.txt`), and compact looping GitHub README GIF (`../docs/infralink-demo.gif`) for Infralink.

## Output
- Composition directory: `brag-output/composition/`
- Rendered video: `brag-output/brag.mp4` (`1280x720`, `30fps`, `yuv420p` H.264 + AAC)
- README GIF: `docs/infralink-demo.gif` (`960x540`, `15fps`, 2-pass palettegen/paletteuse, target `< 6 MB`)
- Poster frame: `brag-output/brag.jpg` (baked into frame 0 of `brag.mp4`)

## Source Material
- Project root: `c:\Users\asus\Infralink`
- Primary UI references: `src/components/landing/new/HeroSection.jsx`, `DatabaseMergeViz.jsx`, `ResultsSection.jsx`, `src/components/dashboard/Dashboard.jsx`, `GraphVisualization.jsx`, `ReviewerPanel.jsx`, `UBIDProfile.jsx`, `RiskIntelligence.jsx`.
- Captured live desktop screenshots (2560x1440 HiDPI from running React+FastAPI app):
  - `assets/screens/landing-hero-1.png`
  - `assets/screens/landing-hero-unified.png`
  - `assets/screens/dash-graph.png`
  - `assets/screens/dash-ubid.png`
  - `assets/screens/dash-reviewer.png`
  - `assets/screens/dash-risk.png`

## Visual Identity
- Editorial Ivory: `#F7F5EF`, Cream Card: `#F0EDE4`, Forest Deep: `#172824` / `#13221F`, Sage Green: `#3F6658`, Teal: `#2A7B6F`, Signal Orange: `#FC4C02`
- Fonts: `Manrope`, `DM Sans`, `IBM Plex Mono`

## Storyboard Timings (114.84 BPM Cue Locks)
1. `0.00s – 3.70s` (`1.60s` cue): Problem Hook — "1 business. 4 registries. 0 shared IDs." + conflicting fragments
2. `3.70s – 8.96s` (`6.34s` cue): Normalise & Match Pipeline -> Live Unified Identity (`UBID IN-7K4M2Q9X5T6A`)
3. `8.96s – 12.65s` (`10.75s` swap): Live App — Global Knowledge Graph (`100 Entities Registered`) -> Canonical UBID Profile
4. `12.65s – 17.91s` (`13.85s` click, `15.28s` cut): Live App — Human Governance (`Confirm Merge`) -> Risk & Anomaly Scanner
5. `17.91s – 21.60s` (`19.20s` settled): Verified Scale Finale (`1,732,551` records · `1,562,667` UBIDs · `7,737,427` links · `42/42` tests) + Infralink Lockup
