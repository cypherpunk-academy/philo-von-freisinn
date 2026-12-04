# Soziale Gesundheit — Gesundheit und Krankheit des sozialen Zusammenlebens

A visual matrix mapping healthy and pathological dynamics across Steiner's social threefolding (Geist, Recht, Wirtschaft).

## Directory Structure

The matrix YAML lives in the assistant sources, not in this project: `sources/typologies/soziale-gesundheit.yaml`.

```
scripts/       Python generators (A2 poster, A0 large-format)
output/        Generated PDF and a self-contained SVG per poster (hook regenerates output/)
assets/        Reference images, backgrounds, triangle graphics
prompts/       AI prompts for field content and image generation
docs/          Specification and design documents
```

## Two Levels of Change

### Level 1: YAML-only (auto-regenerated)

Edit `sources/typologies/soziale-gesundheit.yaml` (from the assistant root) and commit. The pre-commit hook runs both generators and stages the updated output automatically.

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
python3 scripts/generate-a0.py    # A0 poster (SVG + PDF)
```

`generate-a0.py` writes `output/<lang>/<name>-a0.svg` and a matching PDF. The SVG is the poster: text stays text, images are data URIs, Special Elite is a base64 `@font-face`, and the Georgia stack in that file is `Georgia, 'Gelasio', serif` with Gelasio (Regular, Bold, Italic; OFL, metric-compatible with Georgia) embedded the same way. Georgia itself is not redistributed. The PDF is rasterized from a temporary render SVG, which keeps the Georgia family name and is deleted afterwards. `generate-a2.py` writes the same pair for A2: a self-contained SVG and a raster PDF.

Requires Python 3, `rsvg-convert` (librsvg), and ImageMagick (`magick`). `rsvg-convert` rasterizes the PDF and `magick` writes it; `magick` also samples the background for the watermark colours. The scripts parse the YAML themselves, so PyYAML is not used. `cairosvg` and Pillow are not used.
