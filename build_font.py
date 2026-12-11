import json, os
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.ttLib import TTFont

font_data = json.load(open('/home/user/opencode_plus_font.json'))
mapping = json.load(open('/home/user/opencode_plus_font_map.json'))

PIXEL = 100

def get_glyph_y_offset(label, g):
    rows = g['h']
    if rows == 5:
        return 0
    if label == 'D':
        return 0
    if label in ('P','Q'):
        return -PIXEL
    return 0

def draw_glyph_tt(label, g):
    pen = TTGlyphPen(None)
    rows = g['h']
    cols = g['w']
    y_off = get_glyph_y_offset(label, g)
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

def draw_glyph_cff(label, g):
    pen = T2CharStringPen(PIXEL * g['w'], None)
    rows = g['h']
    cols = g['w']
    y_off = get_glyph_y_offset(label, g)
    for row_idx, row in enumerate(g['grid']):
        for col_idx, cell in enumerate(row):
            if not cell:
                continue
            x0 = col_idx * PIXEL
            x1 = x0 + PIXEL
            y_top = y_off + (rows - row_idx) * PIXEL
            y_bottom = y_top - PIXEL
            # CFF counter-clockwise
            pen.moveTo((x0, y_bottom))
            pen.lineTo((x1, y_bottom))
            pen.lineTo((x1, y_top))
            pen.lineTo((x0, y_top))
            pen.closePath()
    return pen.getCharString()

labels = [g['label'] for g in mapping]
glyph_order = ['.notdef', 'space'] + labels

cmap = {0x20: 'space'}
for label in labels:
    if len(label) == 1:
        cmap[ord(label)] = label
        # also map lowercase to uppercase glyph
        if label.isalpha():
            cmap[ord(label.lower())] = label
        # also map common variants
if '0' in labels:
    pass

def metrics():
    m = {}
    m['.notdef'] = (400, 50)
    m['space'] = (300, 0)
    for label in labels:
        g = font_data[label]
        aw = g['w'] * PIXEL + PIXEL  # width + spacing
        m[label] = (aw, 0)
    return m

nameStrings = dict(
    familyName=dict(en="OpenCode Plus"),
    styleName=dict(en="Regular"),
    uniqueFontIdentifier="OpenCodePlus-Regular-1.0",
    fullName=dict(en="OpenCode Plus Regular"),
    psName="OpenCodePlus-Regular",
    version="Version 1.000",
)

metrics_dict = metrics()
hmtx = {n: metrics_dict[n] for n in glyph_order}

# ---- TTF ----
fb = FontBuilder(unitsPerEm=1000, isTTF=True)
fb.setupGlyphOrder(glyph_order)
fb.setupCharacterMap(cmap)
glyphs = {}
pen = TTGlyphPen(None)
pen.moveTo((50,0)); pen.lineTo((50,500)); pen.lineTo((350,500)); pen.lineTo((350,0)); pen.closePath()
pen.moveTo((100,50)); pen.lineTo((300,50)); pen.lineTo((300,450)); pen.lineTo((100,450)); pen.closePath()
glyphs['.notdef'] = pen.glyph()
pen = TTGlyphPen(None)
glyphs['space'] = pen.glyph()
for label in labels:
    glyphs[label] = draw_glyph_tt(label, font_data[label])
fb.setupGlyf(glyphs)
fb.setupHorizontalMetrics(hmtx)
fb.setupHorizontalHeader(ascent=700, descent=-200)
fb.setupNameTable(nameStrings)
fb.setupOS2(usWinAscent=800, usWinDescent=200, sxHeight=500, sCapHeight=600, sTypoAscender=700, sTypoDescender=-200, usBreakChar=32, fsSelection=0b1000000)
fb.setupPost()
fb.font.save('/home/user/OpenCodePlus-Regular.ttf')
print('TTF ok')

# ---- OTF ----
fb2 = FontBuilder(unitsPerEm=1000, isTTF=False)
fb2.setupGlyphOrder(glyph_order)
fb2.setupCharacterMap(cmap)
cff_glyphs = {}
pen = T2CharStringPen(400, None)
pen.moveTo((50,0)); pen.lineTo((50,500)); pen.lineTo((350,500)); pen.lineTo((350,0)); pen.closePath()
pen.moveTo((100,50)); pen.lineTo((100,450)); pen.lineTo((300,450)); pen.lineTo((300,50)); pen.closePath()
cff_glyphs['.notdef'] = pen.getCharString()
pen = T2CharStringPen(300, None)
cff_glyphs['space'] = pen.getCharString()
for label in labels:
    cff_glyphs[label] = draw_glyph_cff(label, font_data[label])
fb2.setupCFF(nameStrings['psName'], {"FullName": nameStrings['fullName']['en'], "FamilyName": nameStrings['familyName']['en']}, cff_glyphs, {})
fb2.setupHorizontalMetrics(hmtx)
fb2.setupHorizontalHeader(ascent=700, descent=-200)
fb2.setupNameTable(nameStrings)
fb2.setupOS2(usWinAscent=800, usWinDescent=200, sxHeight=500, sCapHeight=600, sTypoAscender=700, sTypoDescender=-200, usBreakChar=32, fsSelection=0b1000000)
fb2.setupPost()
fb2.font.save('/home/user/OpenCodePlus-Regular.otf')
print('OTF ok')

# ---- WOFF (from TTF) ----
ttf_woff = TTFont('/home/user/OpenCodePlus-Regular.ttf')
ttf_woff.flavor = 'woff'
ttf_woff.save('/home/user/OpenCodePlus-Regular.woff')
print('WOFF ok')

# ---- WOFF2 ----
try:
    ttf_woff2 = TTFont('/home/user/OpenCodePlus-Regular.ttf')
    ttf_woff2.flavor = 'woff2'
    ttf_woff2.save('/home/user/OpenCodePlus-Regular.woff2')
    print('WOFF2 ok')
except Exception as e:
    print('WOFF2 failed:', e)

# ---- SVG font (simple manual) ----
def svg_path_for_glyph(label, g):
    rows = g['h']
    y_off = get_glyph_y_offset(label, g)
    parts = []
    for row_idx, row in enumerate(g['grid']):
        for col_idx, cell in enumerate(row):
            if not cell: continue
            x0 = col_idx * PIXEL
            y_top = y_off + (rows - row_idx) * PIXEL
            y_bottom = y_top - PIXEL
            # SVG font coordinates: y goes up like font coords
            parts.append(f"M{x0} {y_bottom} L{x0} {y_top} L{x0+PIXEL} {y_top} L{x0+PIXEL} {y_bottom} Z")
    return " ".join(parts)

svg = []
svg.append('<?xml version="1.0" standalone="no"?>')
svg.append('<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" "http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd">')
svg.append('<svg xmlns="http://www.w3.org/2000/svg">')
svg.append('<defs>')
svg.append('<font id="OpenCodePlus" horiz-adv-x="500">')
svg.append('  <font-face font-family="OpenCode Plus" units-per-em="1000" ascent="700" descent="-200" />')
svg.append('  <missing-glyph horiz-adv-x="400" d="M50 0 L50 500 L350 500 L350 0 Z M100 50 L300 50 L300 450 L100 450 Z" />')
svg.append('  <glyph unicode=" " horiz-adv-x="300" d="" />')
for label in labels:
    g = font_data[label]
    aw = g['w'] * PIXEL + PIXEL
    d = svg_path_for_glyph(label, g)
    svg.append(f'  <glyph unicode="{label}" horiz-adv-x="{aw}" d="{d}" />')
svg.append('</font>')
svg.append('</defs>')
svg.append('</svg>')
open('/home/user/OpenCodePlus-Regular.svg','w').write('\n'.join(svg))
print('SVG font ok')

# ---- BDF (bitmap font) ----
# Simple BDF for terminal/bitmap use
bdf = []
bdf.append('STARTFONT 2.1')
bdf.append('FONT -OpenCode-Plus-Medium-R-Normal--8-80-75-75-C-80-ISO10646-1')
bdf.append('SIZE 8 75 75')
bdf.append('FONTBOUNDINGBOX 6 8 0 -2')
bdf.append('STARTPROPERTIES 5')
bdf.append('FONT_ASCENT 7')
bdf.append('FONT_DESCENT 2')
bdf.append('CHARSET_REGISTRY "ISO10646"')
bdf.append('CHARSET_ENCODING "1"')
bdf.append('ENDPROPERTIES')
bdf.append(f'CHARS {len(labels)+1}')
# space
bdf.append('STARTCHAR space')
bdf.append('ENCODING 32')
bdf.append('SWIDTH 500 0')
bdf.append('DWIDTH 4 0')
bdf.append('BBX 4 8 0 -2')
bdf.append('BITMAP')
for _ in range(8): bdf.append('00')
bdf.append('ENDCHAR')

def glyph_to_bdf_bitmap(label, g):
    rows = g['h']
    cols = g['w']
    y_off_rows = get_glyph_y_offset(label, g) // PIXEL  # in logical pixels
    # total bitmap height 8, baseline at row 2 from bottom (descent 2)
    # so y=0 in font coords corresponds to bitmap row 6 from top (0-indexed)
    height = 8
    width = max(cols, 1)
    # width in bytes for BDF (padded to byte)
    byte_width = 1
    bitmap_rows = ['00'] * height
    for row_idx, row in enumerate(g['grid']):
        for col_idx, cell in enumerate(row):
            if not cell: continue
            font_y = y_off_rows + (rows - row_idx) - 1  # font row (0 = bottom)
            # map to BDF bitmap row (0 = top)
            bdf_row = (height - 1) - (font_y + 2)  # +2 for descent
            if 0 <= bdf_row < height and col_idx < 8:
                val = int(bitmap_rows[bdf_row], 16)
                val |= (1 << (7 - col_idx))
                bitmap_rows[bdf_row] = f'{val:02X}'
    return bitmap_rows, width

for label in labels:
    g = font_data[label]
    bitmap_rows, width = glyph_to_bdf_bitmap(label, g)
    bdf.append(f'STARTCHAR {label}')
    bdf.append(f'ENCODING {ord(label)}')
    bdf.append(f'SWIDTH {int((g["w"]*PIXEL+PIXEL)/1000*1000)} 0')
    bdf.append(f'DWIDTH {g["w"]+1} 0')
    bdf.append(f'BBX {max(g["w"],1)} 8 0 -2')
    bdf.append('BITMAP')
    for row in bitmap_rows:
        bdf.append(row)
    bdf.append('ENDCHAR')
bdf.append('ENDFONT')
open('/home/user/OpenCodePlus-Regular.bdf','w').write('\n'.join(bdf))
print('BDF ok')

print('all done')
