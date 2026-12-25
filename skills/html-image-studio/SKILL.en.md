---
name: html-image-studio
description: "Makes raster images by code: draws HTML+Canvas (or SVG), renders to PNG with a headless browser, inspects the result visually and iterates. Use when asked to create or revise an image without a generative model: backgrounds, banners, posters, covers, previews, wallpapers, bootloader themes, diagram-images, exact graphics with text or pixel grids. Do not use when photorealism from a description is needed — prefer an image generation model."
metadata:
  version: "1.0.0"
  author: "Pickle (OpenCode)"
  created: "2026-12-25"
  language: "en"
---

# HTML Image Studio

## Core idea

An image is an HTML page of a fixed size. Rendering is a headless browser
screenshot of that page. Then a loop: read the PNG with your own vision, find
the defect, fix the code, re-render. Usually 2-3 iterations are enough.

## Commands

```bash
# render (auto-detects chromium, falls back to Playwright firefox)
scripts/html2png.sh picture.html output.png 1920 1080
```

Manual fallback:

```bash
# chromium
chrome --headless=new --no-sandbox --disable-gpu --hide-scrollbars \
  --force-color-profile=srgb --window-size=1920,1080 --screenshot=out.png "file:///full/path.html"
# firefox (when chromium is absent)
firefox --headless --screenshot=out.png --window-size=1920,1080 "file:///full/path.html"
```

After rendering you MUST open the PNG with an image-reading tool and judge:
composition, empty areas, text legibility, edges. Never trust the code blindly.

## Drawing rules

- Canvas size = render window size. Otherwise you get margins or cropping.
- Fill the background first (`fillRect`). Transparent PNG usually ruins intent.
- Randomness goes through a deterministic PRNG (mulberry32 on a fixed seed).
  Otherwise every rebuild gives a different picture and iterations never converge.
- Text is HTML/CSS above the canvas or separate layers. Use system fonts
  (Ubuntu, DejaVu) or fonts from `~/.local/share/fonts`.
- Emoji in text work when Noto Color Emoji is installed: run `fc-cache -f`
  after dropping the font, and add `"Noto Color Emoji"` to the CSS
  font-family stack. Without the font, a headless render shows empty boxes.
  Verified on both Chromium and Firefox.
- Glowing objects are radial gradients with `globalAlpha`, several layers of
  different radius. A single circle does not glow.
- If an edge must match a fill color (wallpapers, themes), draw a border of
  that color around the perimeter.

## Gotchas (field-tested)

- Chromium may be missing on a machine (a Playwright cache can hold only
  ffmpeg and firefox). Playwright's Firefox has `--screenshot` built in — that
  is enough.
- Firefox prints its own extension errors to stderr (`SharedDataMap`,
  `XPIProvider`) while producing a correct PNG. Ignore stderr, check the file.
- `Math.random()` without a seed makes every iteration a different image.
  Use a seeded PRNG.
- Full absolute `file://` URLs are required; relative paths do not work.
- Timeout ~60 s per render; a hang means an infinite loop in your JS.
- Keep PNGs small for version control. A 1920x1080 noise background is
  ~150-200 KB, fine.

## When to use what

- Exact graphics (text, geometry, brand style, reproducibility) — this skill.
- Photorealism or art "from a description" — an image generation model.
- Mixed — generate the art, then overlay text/frames with this skill.
