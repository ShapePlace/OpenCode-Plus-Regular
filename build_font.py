#!/usr/bin/env python3
"""
OpenCode Plus pixel-font builder
================================

Builds installable font files from the project's bitmap font JSON + glyph map.

What this script does
---------------------
- Reads a glyph map (pixel bounding boxes) and a bitmap font JSON (per-glyph
  on/off cell grids).
- Converts the bitmap cells into vector square outlines.
- Exports: TTF, OTF, WOFF, WOFF2, SVG font, and BDF.

Compatibility
-------------
- Works with OpenCode Plus v1 (36 glyphs: A-Z, 0-9) and v2 (90 glyphs:
  letters, digits, punctuation, symbols, icons/arrows/marks), and any future
  version that uses the same JSON format.
- Vertical placement is computed automatically from the glyph map (band/layout
  aware), so it handles descenders, midline symbols (+ - =), top-aligned marks
  (^ ° " '), etc. without hardcoding per version.

Expected input formats
----------------------
Map JSON (list of glyph boxes):
  [
    {"label": "A", "x": 20, "y": 40, "w": 80, "h": 100},
    ...
  ]

Bitmap font JSON (label -> grid):
  {
    "A": {"w": 4, "h": 5, "grid": [[0,1,1,0], ...]},
    ...
  }

The grid uses 20px source cells by default (CELL=20). Each grid row is a list
of 0/1 values.

Usage
-----
  # Build V2 (default, repo layout)
  python3 build_font.py

  # Build V1 (repo layout)
  python3 build_font.py \
    --map font/V1/OpenCodePlus-Regular-V1.map.json \
    --font-json font/V1/OpenCodePlus-Regular-V1.font.json \
    --out-dir font/V1 \
    --out-name OpenCodePlus-Regular-V1 \
    --version 1.000

  # Build V2 explicitly (repo layout)
  python3 build_font.py \
    --map font/V2/OpenCodePlus-Regular-V2.map.json \
    --font-json font/V2/OpenCodePlus-Regular-V2.font.json \
    --out-dir font/V2 \
    --out-name OpenCodePlus-Regular-V2 \
    --version 2.000

  # Flat output (all formats in one folder)
  python3 build_font.py --layout flat --out-dir dist --out-name OpenCodePlus-Regular-V2

Requirements
------------
  pip install fonttools brotli

Notes
-----
- This script builds vector font files from the bitmap JSON. It does NOT read
  the source PNG directly. To regenerate the bitmap JSON/map from a source PNG,
  use the project's preprocessing pipeline (see README / project scripts).
- The font maps A-Z, a-z (to uppercase glyphs), digits, and the symbols present
  in the input map.
"""

from __future__ import annotations

import argparse
import json
import os
from typing import Dict, List, Tuple

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._c_m_a_p import CmapSubtable

PIXEL = 100  # font units per source cell
CELL = 20    # source image pixels per cell (informational; grid is already baked)


# ---------------------------------------------------------------------------
# Band / vertical-layout detection
# ---------------------------------------------------------------------------

def _detect_bands(mapping: List[dict]) -> List[Tuple[int, int, int]]:
    """Detect horizontal bands from mapping y positions.

    Returns a list of (band_top_y, band_bottom_y, rows_above_baseline).
    The baseline heuristic uses the most common 5-row glyph alignment within a
    band; this works for both v1 and v2 layouts.
    """
    if not mapping:
        return []

    # Cluster by y proximity into bands (glyphs whose y ranges overlap / are near).
    items = sorted(mapping, key=lambda g: (g['y'], g['x']))
    bands: List[List[dict]] = []
    for g in items:
        y0, y1 = g['y'], g['y'] + g['h']
        placed = False
        for band in bands:
            btop = min(x['y'] for x in band)
            bbot = max(x['y'] + x['h'] for x in band)
            # overlap or within 40px gap
            if not (y1 < btop - 20 or y0 > bbot + 20):
                band.append(g)
                placed = True
                break
        if not placed:
            bands.append([g])

    # merge overlapping bands (stable)
    merged = True
    while merged:
        merged = False
        new_bands: List[List[dict]] = []
        for band in bands:
            btop = min(x['y'] for x in band)
            bbot = max(x['y'] + x['h'] for x in band)
            found = None
            for nb in new_bands:
                ntop = min(x['y'] for x in nb)
                nbot = max(x['y'] + x['h'] for x in nb)
                if not (bbot < ntop - 20 or btop > nbot + 20):
                    found = nb
                    break
            if found is not None:
                found.extend(band)
                merged = True
            else:
                new_bands.append(band)
        bands = new_bands

    bands.sort(key=lambda b: min(x['y'] for x in b))

    result = []
    for band in bands:
        band_top = min(x['y'] for x in band)
        band_bottom = max(x['y'] + x['h'] for x in band)
        # Infer baseline from 5-row glyphs: baseline_y = y + h (for a normal cap glyph)
        # rows_above_baseline = (baseline_y - band_top) / CELL
        # Pick the most common baseline among 5-row glyphs.
        baselines: Dict[int, int] = {}
        for g in band:
            rows = g['h'] // CELL
            if rows == 5:
                # For a 5-row glyph, if it sits at offset d, baseline is at y + 5*CELL
                # and rows_above_baseline = d + 5.
                d = (g['y'] - band_top) // CELL
                above = d + 5
                baselines[above] = baselines.get(above, 0) + 1
        if not baselines:
            # fallback: use max height in band
            max_rows = max(g['h'] // CELL for g in band)
            above = max_rows
        else:
            above = sorted(baselines.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
        result.append((band_top, band_bottom, above))
    return result


def _get_band_top(y: int, band_tops: List[int]) -> int:
    for bt in reversed(band_tops):
        if y >= bt - 10:
            return bt
    return band_tops[0] if band_tops else 0


def _compute_offsets(mapping: List[dict], font_data: dict) -> Dict[str, int]:
    bands = _detect_bands(mapping)
    band_tops = [b[0] for b in bands]
    band_above = {b[0]: b[2] for b in bands}

    # Fallback for empty/missing bands: assume 5 rows above baseline.
    offsets: Dict[str, int] = {}
    for item in mapping:
        label = item['label']
        g = font_data[label]
        bt = _get_band_top(item['y'], band_tops)
        above = band_above.get(bt, 5)
        offset_rows = (item['y'] - bt) // CELL
        rows = g['h']
        y_off = (above - offset_rows - rows) * PIXEL
        # Don't let small glyphs float above cap height unless intentionally tall.
        top = y_off + rows * PIXEL
        if top > 500 and rows <= 5 and label not in ('D', '$'):
            y_off -= (top - 500)
        offsets[label] = y_off
    return offsets


# ---------------------------------------------------------------------------
# Glyph drawing
# ---------------------------------------------------------------------------

def draw_glyph_tt(label: str, g: dict, y_off: int):
    pen = TTGlyphPen(None)
    rows = g['h']
    for row_idx, row in enumerate(g['grid']):
        for col_idx, cell in enumerate(row):
            if not cell:
                continue
            x0 = col_idx * PIXEL
            x1 = x0 + PIXEL
            y_top = y_off + (rows - row_idx) * PIXEL
            y_bottom = y_top - PIXEL
            pen.moveTo((x0, y_bottom))
            pen.lineTo((x0, y_top))
            pen.lineTo((x1, y_top))
            pen.lineTo((x1, y_bottom))
            pen.closePath()
    return pen.glyph()


def draw_glyph_cff(label: str, g: dict, y_off: int):
    pen = T2CharStringPen(PIXEL * g['w'], None)
    rows = g['h']
    for row_idx, row in enumerate(g['grid']):
        for col_idx, cell in enumerate(row):
            if not cell:
                continue
            x0 = col_idx * PIXEL
            x1 = x0 + PIXEL
            y_top = y_off + (rows - row_idx) * PIXEL
            y_bottom = y_top - PIXEL
            pen.moveTo((x0, y_bottom))
            pen.lineTo((x1, y_bottom))
            pen.lineTo((x1, y_top))
            pen.lineTo((x0, y_top))
            pen.closePath()
    return pen.getCharString()


# ---------------------------------------------------------------------------
# Naming / cmap
# ---------------------------------------------------------------------------

GLYPH_NAMES = {
    ' ': 'space', '!': 'exclam', '"': 'quotedbl', '#': 'numbersign', '$': 'dollar',
    '%': 'percent', '&': 'ampersand', "'": 'quotesingle', '(': 'parenleft', ')': 'parenright',
    '*': 'asterisk', '+': 'plus', ',': 'comma', '-': 'hyphen', '.': 'period', '/': 'slash',
    '0': 'zero', '1': 'one', '2': 'two', '3': 'three', '4': 'four', '5': 'five',
    '6': 'six', '7': 'seven', '8': 'eight', '9': 'nine',
    ':': 'colon', ';': 'semicolon', '<': 'less', '=': 'equal', '>': 'greater',
    '?': 'question', '@': 'at',
    '[': 'bracketleft', '\\': 'backslash', ']': 'bracketright', '^': 'asciicircum',
    '_': 'underscore', '`': 'grave',
    '{': 'braceleft', '|': 'bar', '}': 'braceright', '~': 'asciitilde',
    '×': 'multiply', '÷': 'divide', '•': 'bullet', '°': 'degree', '∆': 'increment',
    '↑': 'arrowup', '↓': 'arrowdown', '→': 'arrowright', '←': 'arrowleft',
    '❎': 'crossmark', '✔️': 'checkmark', '✔': 'checkmark',
    '❤': 'heart', '❤️': 'heart', '♦': 'diamond', '♦️': 'diamond',
    '⭐': 'star', '💢': 'anger', '🔒': 'lock', '🔓': 'unlock',
    '🙂': 'smile', '🙃': 'upsidedown', '🙁': 'frown', '😑': 'expressionless',
    '😐': 'neutral', '😀': 'grin', '😒': 'unamused', '😠': 'angry',
}


def glyph_name(label: str) -> str:
    if label in GLYPH_NAMES:
        return GLYPH_NAMES[label]
    if len(label) == 1 and label.isalpha() and label.isascii():
        return label
    base = label[0] if label else 'unknown'
    if base in GLYPH_NAMES:
        return GLYPH_NAMES[base]
    if base.isalpha() and base.isascii():
        return base
    cps = '_'.join(f'u{ord(c):04X}' for c in label)
    return cps or 'glyph'


def build_name_map(mapping: List[dict], font_data: dict):
    entries = []
    used_names = set()
    for item in mapping:
        label = item['label']
        gname = glyph_name(label)
        if gname in used_names:
            i = 2
            while f'{gname}_{i}' in used_names:
                i += 1
            gname = f'{gname}_{i}'
        used_names.add(gname)
        g = font_data.get(label)
        if g is None:
            print(f'WARNING: label {label!r} is in map but missing from font JSON; skipping')
            continue
        entries.append((label, gname, g, item['y']))

    glyph_order = ['.notdef', 'space'] + [gname for _, gname, _, _ in entries if gname != 'space']
    seen = set()
    go = []
    for n in glyph_order:
        if n not in seen:
            go.append(n)
            seen.add(n)
    glyph_order = go

    cmap: Dict[int, str] = {0x20: 'space'}
    for label, gname, g, _ in entries:
        if gname == 'space':
            continue
        for c in label:
            cp = ord(c)
            if 0xFE00 <= cp <= 0xFE0F:
                continue
            if cp not in cmap:
                cmap[cp] = gname
        if len(label) == 1 and label.isalpha() and label.isascii():
            cmap[ord(label.lower())] = gname

    return entries, glyph_order, cmap


# ---------------------------------------------------------------------------
# UVS (variation selector) support for emoji sequences like ❤ + FE0F
# ---------------------------------------------------------------------------

def add_uvs(font_tt: TTFont, entries) -> None:
    uvs_map = []
    for label, gname, g, _ in entries:
        cps = [ord(c) for c in label]
        if 0xFE0F in cps:
            base = [cp for cp in cps if cp != 0xFE0F][0]
            uvs_map.append((base, gname))
    if not uvs_map:
        return
    uvs = CmapSubtable.newSubtable(14)
    uvs.platformID = 0
    uvs.platEncID = 5
    uvs.language = 0xFF
    uvs.cmap = {}
    uvs.uvsDict = {0xFE0F: sorted(uvs_map)}
    font_tt['cmap'].tables.append(uvs)


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------

def build(args) -> None:
    font_data = json.load(open(args.font_json, 'r', encoding='utf-8'))
    mapping = json.load(open(args.map, 'r', encoding='utf-8'))

    offsets = _compute_offsets(mapping, font_data)
    entries, glyph_order, cmap = build_name_map(mapping, font_data)

    def y_off_for(label):
        return offsets[label]

    # Metrics
    metrics: Dict[str, Tuple[int, int]] = {'.notdef': (500, 0), 'space': (300, 0)}
    for label, gname, g, _ in entries:
        if gname == 'space':
            continue
        aw = g['w'] * PIXEL + PIXEL
        metrics[gname] = (aw, 0)
    hmtx = {n: metrics[n] for n in glyph_order}

    family = args.family
    style = args.style
    version_str = str(args.version)
    nameStrings = dict(
        familyName=dict(en=family),
        styleName=dict(en=style),
        uniqueFontIdentifier=f"{family.replace(' ', '')}-{style}-{version_str}",
        fullName=dict(en=f"{family} {style}"),
        psName=f"{family.replace(' ', '')}-{style}",
        version=f"Version {version_str}",
    )

    layout = getattr(args, 'layout', 'flat')
    if layout == 'repo':
        # Repo layout: <out-dir>/<format>/<name>.<ext>
        fmt_dirs = {}
        for fmt in ('ttf', 'otf', 'woff', 'woff2', 'svg', 'bdf'):
            d = os.path.join(args.out_dir, fmt)
            os.makedirs(d, exist_ok=True)
            fmt_dirs[fmt] = os.path.join(d, args.out_name + '.' + fmt)
    else:
        os.makedirs(args.out_dir, exist_ok=True)
        fmt_dirs = {fmt: os.path.join(args.out_dir, args.out_name + '.' + fmt) for fmt in ('ttf', 'otf', 'woff', 'woff2', 'svg', 'bdf')}

    def out_path(fmt):
        return fmt_dirs[fmt]

    # ---- TTF ----
    fb = FontBuilder(unitsPerEm=1000, isTTF=True)
    fb.setupGlyphOrder(glyph_order)
    fb.setupCharacterMap(cmap)
    glyphs = {}
    pen = TTGlyphPen(None)
    pen.moveTo((50, 0)); pen.lineTo((50, 500)); pen.lineTo((350, 500)); pen.lineTo((350, 0)); pen.closePath()
    pen.moveTo((100, 50)); pen.lineTo((300, 50)); pen.lineTo((300, 450)); pen.lineTo((100, 450)); pen.closePath()
    glyphs['.notdef'] = pen.glyph()
    pen = TTGlyphPen(None)
    glyphs['space'] = pen.glyph()
    for label, gname, g, _ in entries:
        if gname == 'space':
            continue
        glyphs[gname] = draw_glyph_tt(label, g, y_off_for(label))
    fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics(hmtx)
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    fb.setupNameTable(nameStrings)
    fb.setupOS2(usWinAscent=900, usWinDescent=300, sxHeight=500, sCapHeight=600,
                sTypoAscender=800, sTypoDescender=-200, usBreakChar=32, fsSelection=0b1000000)
    fb.setupPost()
    add_uvs(fb.font, entries)
    fb.font.save(out_path('ttf'))
    print(f"TTF ok   {len(glyph_order)} glyphs -> {out_path('ttf')}")

    # ---- OTF ----
    fb2 = FontBuilder(unitsPerEm=1000, isTTF=False)
    fb2.setupGlyphOrder(glyph_order)
    fb2.setupCharacterMap(cmap)
    cff_glyphs = {}
    pen = T2CharStringPen(500, None)
    pen.moveTo((50, 0)); pen.lineTo((50, 500)); pen.lineTo((350, 500)); pen.lineTo((350, 0)); pen.closePath()
    pen.moveTo((100, 50)); pen.lineTo((100, 450)); pen.lineTo((300, 450)); pen.lineTo((300, 50)); pen.closePath()
    cff_glyphs['.notdef'] = pen.getCharString()
    pen = T2CharStringPen(300, None)
    cff_glyphs['space'] = pen.getCharString()
    for label, gname, g, _ in entries:
        if gname == 'space':
            continue
        cff_glyphs[gname] = draw_glyph_cff(label, g, y_off_for(label))
    fb2.setupCFF(nameStrings['psName'],
                 {"FullName": nameStrings['fullName']['en'], "FamilyName": nameStrings['familyName']['en']},
                 cff_glyphs, {})
    fb2.setupHorizontalMetrics(hmtx)
    fb2.setupHorizontalHeader(ascent=800, descent=-200)
    fb2.setupNameTable(nameStrings)
    fb2.setupOS2(usWinAscent=900, usWinDescent=300, sxHeight=500, sCapHeight=600,
                 sTypoAscender=800, sTypoDescender=-200, usBreakChar=32, fsSelection=0b1000000)
    fb2.setupPost()
    add_uvs(fb2.font, entries)
    fb2.font.save(out_path('otf'))
    print(f"OTF ok   -> {out_path('otf')}")

    # ---- WOFF / WOFF2 (from TTF) ----
    ttf_woff = TTFont(out_path('ttf'))
    ttf_woff.flavor = 'woff'
    ttf_woff.save(out_path('woff'))
    print(f"WOFF ok  -> {out_path('woff')}")

    try:
        ttf_woff2 = TTFont(out_path('ttf'))
        ttf_woff2.flavor = 'woff2'
        ttf_woff2.save(out_path('woff2'))
        print(f"WOFF2 ok -> {out_path('woff2')}")
    except Exception as e:
        print(f'WOFF2 skipped ({e}). Install brotli: pip install brotli')

    # ---- SVG font ----
    def svg_path_for_glyph(label, g):
        rows = g['h']
        y_off = y_off_for(label)
        parts = []
        for row_idx, row in enumerate(g['grid']):
            for col_idx, cell in enumerate(row):
                if not cell:
                    continue
                x0 = col_idx * PIXEL
                y_top = y_off + (rows - row_idx) * PIXEL
                y_bottom = y_top - PIXEL
                parts.append(f"M{x0} {y_bottom} L{x0} {y_top} L{x0+PIXEL} {y_top} L{x0+PIXEL} {y_bottom} Z")
        return " ".join(parts)

    svg = []
    svg.append('<?xml version="1.0" standalone="no"?>')
    svg.append('<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" "http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd">')
    svg.append('<svg xmlns="http://www.w3.org/2000/svg">')
    svg.append('<defs>')
    svg.append(f'<font id="{family.replace(" ", "")}" horiz-adv-x="500">')
    svg.append(f'  <font-face font-family="{family}" units-per-em="1000" ascent="800" descent="-200" />')
    svg.append('  <missing-glyph horiz-adv-x="500" d="M50 0 L50 500 L450 500 L450 0 Z M100 50 L400 50 L400 450 L100 450 Z" />')
    svg.append('  <glyph unicode=" " horiz-adv-x="300" d="" />')
    for label, gname, g, _ in entries:
        if gname == 'space':
            continue
        aw = g['w'] * PIXEL + PIXEL
        d = svg_path_for_glyph(label, g)
        base_char = label[0] if label else '?'
        unicode_attr = (base_char.replace('&', '&amp;').replace('<', '&lt;')
                        .replace('>', '&gt;').replace('"', '&quot;').replace("'", '&apos;'))
        svg.append(f'  <glyph unicode="{unicode_attr}" glyph-name="{gname}" horiz-adv-x="{aw}" d="{d}" />')
    svg.append('</font>')
    svg.append('</defs>')
    svg.append('</svg>')
    open(out_path('svg'), 'w', encoding='utf-8').write('\n'.join(svg))
    print(f"SVG ok   -> {out_path('svg')}")

    # ---- BDF (bitmap) ----
    bands = _detect_bands(mapping)
    band_tops = [b[0] for b in bands]
    band_above = {b[0]: b[2] for b in bands}

    bdf = []
    bdf.append('STARTFONT 2.1')
    bdf.append(f'FONT -{family.replace(" ", "-")}-{style}-R-Normal--8-80-75-75-C-80-ISO10646-1')
    bdf.append('SIZE 8 75 75')
    bdf.append('FONTBOUNDINGBOX 6 8 0 -2')
    bdf.append('STARTPROPERTIES 5')
    bdf.append('FONT_ASCENT 6')
    bdf.append('FONT_DESCENT 2')
    bdf.append('CHARSET_REGISTRY "ISO10646"')
    bdf.append('CHARSET_ENCODING "1"')
    bdf.append('ENDPROPERTIES')
    bdf.append(f'CHARS {len(entries) + 1}')
    bdf.append('STARTCHAR space')
    bdf.append('ENCODING 32')
    bdf.append('SWIDTH 500 0')
    bdf.append('DWIDTH 4 0')
    bdf.append('BBX 4 8 0 -2')
    bdf.append('BITMAP')
    for _ in range(8):
        bdf.append('00')
    bdf.append('ENDCHAR')

    for label, gname, g, gy in entries:
        rows = g['h']
        bt = _get_band_top(gy, band_tops)
        above = band_above.get(bt, 5)
        offset_rows = (gy - bt) // CELL
        y_off_rows = (above - offset_rows - rows)
        top = y_off_rows + rows
        if top > 5 and rows <= 5 and label not in ('D', '$'):
            y_off_rows -= (top - 5)
        height = 8
        bitmap_rows = ['00'] * height
        for row_idx, row in enumerate(g['grid']):
            for col_idx, cell in enumerate(row):
                if not cell:
                    continue
                font_y = y_off_rows + (rows - row_idx) - 1
                bdf_row = (height - 1) - (font_y + 2)
                if 0 <= bdf_row < height and col_idx < 8:
                    val = int(bitmap_rows[bdf_row], 16)
                    val |= (1 << (7 - col_idx))
                    bitmap_rows[bdf_row] = f'{val:02X}'
        bdf.append(f'STARTCHAR {gname}')
        bdf.append(f'ENCODING {ord(label[0])}')
        bdf.append(f'SWIDTH {int((g["w"] * PIXEL + PIXEL) / 1000 * 1000)} 0')
        bdf.append(f'DWIDTH {g["w"] + 1} 0')
        bdf.append(f'BBX {max(g["w"], 1)} 8 0 -2')
        bdf.append('BITMAP')
        for row in bitmap_rows:
            bdf.append(row)
        bdf.append('ENDCHAR')
    bdf.append('ENDFONT')
    open(out_path('bdf'), 'w', encoding='utf-8').write('\n'.join(bdf))
    print(f"BDF ok   -> {out_path('bdf')}")

    print('Done.')


def main():
    p = argparse.ArgumentParser(
        description='Build OpenCode Plus font files (TTF/OTF/WOFF/WOFF2/SVG/BDF) from map + bitmap JSON.',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Build V2 (default, repo layout)
  python3 build_font.py

  # Build V1
  python3 build_font.py --map font/V1/OpenCodePlus-Regular-V1.map.json --font-json font/V1/OpenCodePlus-Regular-V1.font.json --out-dir font/V1 --out-name OpenCodePlus-Regular-V1 --version 1.000

  # Build into a flat dist folder
  python3 build_font.py --layout flat --out-dir dist --out-name OpenCodePlus-Regular-V2
""",
    )
    p.add_argument('--map', default='font/V2/OpenCodePlus-Regular-V2.map.json',
                   help='Path to glyph map JSON (default: font/V2/OpenCodePlus-Regular-V2.map.json)')
    p.add_argument('--font-json', default='font/V2/OpenCodePlus-Regular-V2.font.json',
                   help='Path to bitmap font JSON (default: font/V2/OpenCodePlus-Regular-V2.font.json)')
    p.add_argument('--out-dir', default='font/V2',
                   help='Output directory (default: font/V2)')
    p.add_argument('--out-name', default='OpenCodePlus-Regular-V2',
                   help='Output file base name without extension (default: OpenCodePlus-Regular-V2)')
    p.add_argument('--family', default='OpenCode Plus', help='Font family name')
    p.add_argument('--style', default='Regular', help='Font style name')
    p.add_argument('--version', default='2.000', help='Font version string (e.g. 1.000, 2.000)')
    p.add_argument('--layout', choices=['repo', 'flat'], default='repo',
                   help='Output layout: "repo" writes into <out-dir>/<format>/<name>.<ext> (default), "flat" writes into <out-dir>/<name>.<ext>')
    args = p.parse_args()

    # Convenience fallbacks for local/flat workspace usage.
    if not os.path.exists(args.map):
        for cand in ('opencode_plus_font_map.json', 'OpenCodePlus-Regular-V2.map.json', '/home/user/opencode_plus_font_map.json'):
            if os.path.exists(cand):
                args.map = cand
                break
    if not os.path.exists(args.font_json):
        for cand in ('opencode_plus_font.json', 'OpenCodePlus-Regular-V2.font.json', '/home/user/opencode_plus_font.json'):
            if os.path.exists(cand):
                args.font_json = cand
                break

    build(args)


if __name__ == '__main__':
    main()
