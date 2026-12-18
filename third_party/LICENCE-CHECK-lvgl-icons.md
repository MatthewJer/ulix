# Licence check: LVGL, Bootstrap Icons and the fonts of the desktop (spike, issue #83; checked 2026-12-18 by fetching the files from GitHub)

Nothing is imported yet. This is the record that the import issues (#84, #88) start from. Each point says what was **read** and what is
still **to be verified at the import** (the tag's own tree), because the files below were read from the default branch or through a web
summary, not from a checkout of the tag.

## LVGL
- Name:         LVGL (Light and Versatile Graphics Library)
- Upstream URL: https://github.com/lvgl/lvgl
- Tag:          **v9.6.1** (newest release found, published 2026-12-16; v9.6.0 2026-09-16, v9.5.0 2026-02-18). Pin a *tag*; shallow submodule.
- Licence:      MIT, file `LICENCE.txt` (British spelling) in the root of the tree, "Copyright (c) 2025 LVGL Kft" (read from `master`; the text is the
  standard MIT permission notice). To verify at the import: the same text at the tag, and a look at each directory we compile.
- Why it is compatible with GPLv3: permissive; only the copyright and the permission notice must stay with the code.
- Parts with other licences: **`src/libs/` bundles glue or copies for third-party libraries** (listing at v9.6.1: libpng, libjpeg_turbo, lodepng,
  tjpgd, freetype, thorvg, rlottie, ffmpeg, gstreamer, libwebp, lz4, qrcode, nanovg, tiny_ttf, ...). Some are other licences (for example FreeType
  is FTL or GPLv2, ffmpeg and gstreamer are LGPL). **We do not compile `src/libs` at all, except `tiny_ttf` if chosen** (it contains stb_truetype,
  public domain or MIT: read `src/libs/tiny_ttf` headers at the import and add its notice). `src/drivers`, `demos`, `examples`, `tests`, `docs` are
  not compiled and not shipped on the image. The licence-check issue for #84 must list every compiled directory and open one file of each.
- Linux code in it? The tree has Linux drivers' *glue* (`src/drivers/display/fb`, `evdev`); not compiled, not copied. No kernel code.
- Patches: none planned; configuration in our own `lv_conf.h` (`arm64/userland/gui/`).
- Size (from the source listing, to be measured): the core, software renderer and widgets are the part we build; estimate 300 to 500 KByte of
  code per statically linked client (not measured).

## Bootstrap Icons
- Name:         Bootstrap Icons
- Upstream URL: https://github.com/twbs/icons
- Tag:          **v1.13.2** (2026-10-08; earlier v1.13.1, v1.13.0 on 2025-05-09). Pin a tag. Over 2000 icons.
- Licence:      MIT, file `LICENSE`, "Copyright (c) 2019-2024 The Bootstrap Authors" (read from `main`). The README names MIT as the single licence of
  the project and says nothing about a separate icon or font licence; **the `LICENSE` text itself does not name icons or fonts** ("software and
  associated documentation files"). So the SVG files and the icon font built from them are both under the MIT licence of the repository. To
  verify at the import: the `LICENSE` at the tag, `package.json` (`"license": "MIT"`), and that no file in `icons/` or `font/` carries another
  notice. The README asks for no attribution beyond the notice; we keep the notice file with the generated bitmaps anyway.
- Why it is compatible with GPLv3: permissive; copyright and permission notice stay with the files (a `NOTICE` text installed next to the icons
  on the disk image and named in the top-level `README.md`).
- SVG versus font: both are MIT. The **font** (`font/fonts/bootstrap-icons.woff` and `.woff2`; the directory listing showed `font/fonts/`, the
  file names are to be verified; `bootstrap-icons.json` maps names to code points) is the easier route to bitmaps: a Python script with Pillow
  (FreeType reads WOFF with zlib; WOFF2 needs brotli) renders chosen glyphs at 16, 24, 32 and 48 pixels as 8-bit alpha maps, which LVGL draws
  recoloured (A8 image or a bitmap font). The SVG route needs a rasteriser (`rsvg-convert`, `inkscape` or `cairosvg`: none is on the build machine
  today) and is the fallback. The conversion output is a build product, not tracked.
- Linux code in it? No.
- Patches:      none.

## Fonts for text
- **Terminus** (already in the tree): SIL OFL 1.1, see `LICENCE-CHECK-terminus.md`. Bitmap, monospaced, 8x16 to 16x32. Used for the terminal
  window and the title bars of the server. No proportional face.
- **LVGL's built-in Montserrat** (`src/font/lv_font_montserrat_8.c` to `_48.c`, 21 sizes, plus `_14_aligned` and `_28_compressed`): the font family
  Montserrat is SIL OFL 1.1 (Julieta Ulanovsky and others); **the licence text was not fetched here** (two of the three fetches that could show it
  failed or showed no licence), and LVGL's compiled glyph tables also contain the "FontAwesome" symbols. The statement for the record is therefore
  *to be verified at the import*: open the font generation notes in the LVGL tree (`scripts/built_in_font/`) and the FontAwesome licence of the
  symbol glyphs (FontAwesome Free: the *font* is OFL 1.1, the *SVG* icons are CC BY 4.0, which would need an attribution). **To avoid the question,
  the design does not use LVGL's built-in fonts or its symbol glyphs at all**: the symbols come from Bootstrap Icons (MIT), the text from a font
  we name and check ourselves.
- **Do we want a proportional font? Yes** for the desktop (menus, buttons, file names: a Windows or Plasma look); no for the terminal. The
  built-in Montserrat covers the ASCII range, so **German umlauts need a regenerated or a TTF font**. Proposal: LVGL's `tiny_ttf` loads one OFL
  TTF with Latin-1 (Montserrat, Noto Sans, Open Sans or DejaVu: the maintainer chooses; each has its own OFL or Bitstream-Vera licence file to
  be fetched and recorded when chosen). Size on disk 100 to 300 KByte per face.

## Summary of the pins
| package | tag | licence | where it goes |
|---|---|---|---|
| LVGL | v9.6.1 | MIT (`LICENCE.txt`) | `third_party/lvgl`, shallow submodule; core, `draw/sw`, widgets, `tiny_ttf` only |
| Bootstrap Icons | v1.13.2 | MIT (`LICENSE`) | `third_party/bootstrap-icons` (submodule, shallow) or fetched by script; font/SVG read by `tools/icons.py` |
| Terminus | 4.49.1 | OFL 1.1 | in the tree |
| UI font | to be chosen | OFL (to be checked) | `third_party/` like Terminus, or fetched with SHA-256 |
