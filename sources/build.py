import math, sys
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from glifler import G

PX = 128            # 1 piksel = 128 birim
UPM = 1600          # 16 piksel em -> 16 px'de piksel = ekran pikseli
ASC, DESC = 1300, -300
SPACE = 4           # boşluk genişliği (px)
TRACK = 1           # harf arası (px)

def pixels(top, rows):
    w = max(len(r) for r in rows)
    for r in rows: assert len(r) == w, (rows, r)
    out = []
    for i, r in enumerate(rows):
        y = top - i - 1
        for x, c in enumerate(r):
            if c == '#': out.append((x, y))
    return out, w

def trace(px):
    """Piksel kümesinin dış/iç sınırlarını tek parça kontur olarak çıkar (TrueType: dış saat yönünde)."""
    s = set(px); edges = {}
    for (x, y) in s:
        # saat yönünde kare (y yukarı): (x,y)->(x,y+1)->(x+1,y+1)->(x+1,y)->(x,y)
        pts = [(x, y), (x, y+1), (x+1, y+1), (x+1, y)]
        for a, b in zip(pts, pts[1:] + pts[:1]):
            if (b, a) in edges: del edges[(b, a)]
            else: edges[(a, b)] = True
    out = {}
    for a, b in edges: out.setdefault(a, []).append(b)
    loops = []
    while out:
        start = next(iter(out)); a = start; prev = None; loop = [a]
        while True:
            nbrs = out[a]
            if len(nbrs) == 1: b = nbrs[0]
            else:  # çapraz temas: sağa dönüşü tercih et
                dx0, dy0 = (a[0]-prev[0], a[1]-prev[1]) if prev else (0, 1)
                def turn(b):
                    dx, dy = b[0]-a[0], b[1]-a[1]
                    return dx0*dy - dy0*dx   # <0 sağa dönüş
                b = min(nbrs, key=turn)
            nbrs.remove(b)
            if not nbrs: del out[a]
            prev, a = a, b
            if a == start: break
            loop.append(a)
        # eş doğrultulu ara noktaları sil
        clean = []
        n = len(loop)
        for i in range(n):
            p0, p1, p2 = loop[i-1], loop[i], loop[(i+1) % n]
            if (p1[0]-p0[0])*(p2[1]-p1[1]) - (p1[1]-p0[1])*(p2[0]-p1[0]) != 0: clean.append(p1)
        loops.append(clean)
    return loops

def draw_solid(pen, px):
    for loop in trace(px):
        pen.moveTo((loop[0][0]*PX, loop[0][1]*PX))
        for p in loop[1:]: pen.lineTo((p[0]*PX, p[1]*PX))
        pen.closePath()

def draw_grid(pen, px, inset=10):
    for (x, y) in px:
        x0, y0, x1, y1 = x*PX+inset, y*PX+inset, (x+1)*PX-inset, (y+1)*PX-inset
        pen.moveTo((x0, y0)); pen.lineTo((x0, y1)); pen.lineTo((x1, y1)); pen.lineTo((x1, y0)); pen.closePath()

def draw_dot(pen, px, r=59):
    k = 0.5523
    for (x, y) in px:
        cx, cy = x*PX+PX//2, y*PX+PX//2
        # saat yönünde daire (4 kübik yerine TrueType için ikinci derece yaklaşık: 8 noktalı)
        n = 16
        pts = [(round(cx + r*math.cos(-2*math.pi*i/n + math.pi/2)), round(cy + r*math.sin(-2*math.pi*i/n + math.pi/2))) for i in range(n)]
        pen.moveTo(pts[0])
        for p in pts[1:]: pen.lineTo(p)
        pen.closePath()

def build(style, drawer, path):
    names = ['.notdef', 'space']; cmap = {32: 'space'}; glyphs = {}; metrics = {}
    pen = TTGlyphPen(None); pen.moveTo((100, 0)); pen.lineTo((100, 1000)); pen.lineTo((600, 1000)); pen.lineTo((600, 0)); pen.closePath()
    pen.moveTo((200, 100)); pen.lineTo((500, 100)); pen.lineTo((500, 900)); pen.lineTo((200, 900)); pen.closePath()
    glyphs['.notdef'] = pen.glyph(); metrics['.notdef'] = (700, 100)
    glyphs['space'] = TTGlyphPen(None).glyph(); metrics['space'] = (SPACE*PX, 0)
    for ch, (top, rows) in G.items():
        name = 'uni%04X' % ord(ch)
        px, w = pixels(top, rows)
        p = TTGlyphPen(None); drawer(p, px)
        glyphs[name] = p.glyph(); names.append(name); cmap[ord(ch)] = name
        metrics[name] = ((w + TRACK) * PX, 0)
    # İ/ı için Türkçe olmayan diller de çalışsın: i/ı/İ zaten ayrı kod noktaları
    fb = FontBuilder(UPM, isTTF=True)
    fb.setupGlyphOrder(names); fb.setupCharacterMap(cmap); fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=ASC, descent=DESC)
    family = 'Modul'
    fb.setupNameTable({'familyName': family, 'styleName': style, 'uniqueFontIdentifier': f'Modul-{style} 0.1',
                       'fullName': f'{family} {style}', 'psName': f'Modul-{style}', 'version': 'Version 0.100',
                       'copyright': '© 2026 Serkan Kösemek / barkodyap.com', 'designer': 'Serkan Kösemek'})
    fb.setupOS2(sTypoAscender=ASC, sTypoDescender=DESC, sTypoLineGap=0, usWinAscent=ASC, usWinDescent=-DESC,
                sxHeight=700, sCapHeight=1000, achVendID='BKYP', fsType=0)
    fb.setupPost(isFixedPitch=0, underlinePosition=-200, underlineThickness=100)
    fb.setupHead(unitsPerEm=UPM)
    fb.save(path); print('ok', path, len(names))

if __name__ == '__main__':
    out = sys.argv[1]
    build('Regular', draw_solid, f'{out}/Modul-Regular.ttf')
    build('Grid', draw_grid, f'{out}/Modul-Grid.ttf')
    build('Dot', draw_dot, f'{out}/Modul-Dot.ttf')
