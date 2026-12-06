# portfolio-yande

16-page A4 editorial book portfolio build scaffold (`Portfolio Brief v3` — **"Businessweek × Flimsy Modular"**) for I Wayan Gde Adi Surya Wirawan.

## Structure (`_work/book_build/`)

- `index.html` — 16-page A4 portrait HTML book template: Cover (p. 1, recto alone), 7 facing spreads (pp. 2–15), and Back Cover (p. 16, verso alone).
- `styles/tokens.css` — Local OFL font declarations (`Plus Jakarta Sans`, `Inter`, `IBM Plex Mono`) and 4-discipline colour tokens (`#FAF9F6` paper, `#111111` + `#F59E0B`, `#1D4ED8`, `#059669`, `#FF3B1D`).
- `styles/book.css` — Mirrored `@page :left` / `:right` A4 geometry (`22mm` outer, `25mm` inner gutter, `18mm` top/bottom, `12`-column Swiss grid with `4mm` gutters, `10mm` spine safe zone), running headers, and outer-corner tabular folios.
- `styles/bleed.css` — `3mm` print bleed variant (`216mm × 303mm`, activated via `?bleed=1`).
- `styles/spread-source.css` — `210mm × 297mm` full-sheet trim variant (`?mode=spread`) for facing-spread imposition.
- `assets-manifest.json` — Page-by-page asset mapping and applied open-item defaults.
- `scripts/resolve-drops.mjs` — Manual-drop audit, contact-sheet `picks.txt` resolver, and scaffold compliance checker.
- `scripts/prepare-print-assets.py` — Static OFL font instancing, certificate privacy redaction, and `>= 300 ppi` print asset optimization.
- `scripts/render-chrome-pdfs.mjs` — Headless Chrome PDF renderer for both bleed (`216 × 303 mm`) and trim (`210 × 297 mm`) builds.
- `scripts/impose-and-verify.py` — Facing-spread imposition via `pypdf`, preview export, and Definition of Done audit suite.

## Phase 1 & Phase 2 Commands

Run from `D:\Portfolio_2026_Build\`:

```powershell
node _work/book_build/scripts/resolve-drops.mjs
$env:PYTHONPATH = 'D:\Portfolio_2026_Build\_work\pylib'
py _work/book_build/scripts/prepare-print-assets.py
node _work/book_build/scripts/render-chrome-pdfs.mjs
py _work/book_build/scripts/impose-and-verify.py
```
