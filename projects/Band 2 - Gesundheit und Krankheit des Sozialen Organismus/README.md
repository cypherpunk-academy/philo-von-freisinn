# Soziale Gesundheit — Gesundheit und Krankheit des sozialen Zusammenlebens

A visual matrix mapping healthy and pathological dynamics across Steiner's social threefolding (Geist, Recht, Wirtschaft).

## Directory Structure

The matrix YAML lives in the assistant sources, not in this project: `sources/typologies/soziale-gesundheit.yaml`.

```
scripts/       Python generators (A2 poster, A0 large-format)
assets/
  fonts/       Embedded typefaces (Special Elite, Gelasio)
  soziale-gesundheit/
    a0/        Full-res hintergrund + Dreiecke (print archive)
    a2/        A2 @ 300 dpi rasters (print archive)
    web/       Screen rasters (~900 px Dreiecke JPEG, ~1400 px Hintergrund)
    de|en|es/  One A0 and one A2 poster each (SVG + PDF)
    qr-github.svg
    halbkreise-dreiecke.png   # Leonardo init image
prompts/       AI prompts for field content and image generation
docs/          Specification and design documents
```

## Two Levels of Change

### Level 1: YAML-only (auto-regenerated)

Edit `sources/typologies/soziale-gesundheit.yaml` (from the assistant root) and commit. The pre-commit hook runs the A0 generator and stages the updated SVG under `assets/soziale-gesundheit/de/`.

Good for: text corrections, label changes, rewording aspects.

```bash
# One-time setup (per clone)
git config core.hooksPath .githooks
```

### Level 2: LLM-assisted (structural)

The A2 generator (`scripts/generate-a2.py`) has all field content **hardcoded in Python** for precise layout control. Structural changes — new fields, redesigned aspects, layout changes — require editing the Python scripts, typically with AI assistance using the prompts in `prompts/`.

Good for: adding new fields, changing the visual structure, reworking content with philosophical depth.

## Generating Output

```bash
cd "projects/Band 2 - Gesundheit und Krankheit des Sozialen Organismus"
python3 scripts/generate-a2.py    # A2 poster (SVG + PDF)
python3 scripts/generate-a0.py    # A0 poster (SVG + PDF) and web page
python3 scripts/generate-a0.py --skip-raster   # page + SVG, no JPG/PDF
```

The interactive page is `docs/soziale-gesundheit/` on GitHub Pages:
https://cypherpunk-academy.github.io/philo-von-freisinn/soziale-gesundheit/
and locally `assets/soziale-gesundheit/web/index.html`. The A0 QR encodes that URL.

Both write to `assets/soziale-gesundheit/<lang>/`. The SVG is the poster: text stays text, images are data URIs from `web/` (only `href`, no duplicate `xlink:href`), Special Elite is a base64 `@font-face`, and the Georgia stack is `Georgia, 'Gelasio', serif` with Gelasio embedded. The PDF is rasterized at 150 dpi from the same `web/` rasters; temp copies are deleted afterwards.

Requires Python 3, `rsvg-convert` (librsvg), and ImageMagick (`magick`). The scripts parse the YAML themselves, so PyYAML is not used. `cairosvg` and Pillow are not used.
