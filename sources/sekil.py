"""Şekil değişken fontunu üretir: python sekil.py ../fonts  →  fonts/ttf/Sekil[ELSH].ttf ve fonts/woff2/

Harf iskeletleri Modul ile ortaktır (glifler.py, genis.py). Her harf tek bir 'pixel' glifinin bileşenlerinden kurulur.
Değişkenlik yalnızca o pikseldedir: ELSH (Element Shape) ekseni pikseli kareden noktaya, elmasa, artıya, barkod
çubuğuna ve tarama çizgisine çevirir. Tüm harfler aynı anda değişir. kern, tnum, zero, ccmp, mark, mkmk ve GDEF
build_pro.make_fea'dan gelir."""
import math, os, sys
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables import ttProgram
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from build import pixels, PX
from genis import full_set, MARKS
import build_pro as bp

FAMILY = 'Sekil'   # iç ad ASCII (Google Fonts kuralı); herkese açık yazım "Şekil". Eski adı Eksen'di (2026-12-02, ad çakışması)
VERSION = '1.000'  # Google Fonts en az 1.000 ister; herkese açık ad yalnızca "Şekil"
REPO = 'https://github.com/serkankosemek-maker/sekil'
UPM = 2048
LINE_ASC, LINE_DESC = 15 * PX, -5 * PX   # satır aralığı 20 px = 1,25 em (Google Fonts en az 1,2 ister)
DESC = ('Sekil: a variable pixel typeface. One axis turns every pixel from square to dot, diamond, plus, '
        'barcode bar and scanline.')
N = 24          # her piksel şekli 24 noktalı tek bir kontur; durakların hepsi aynı nokta sayısında, ara değerler kayar
H = PX / 2
# şekil durakları: (ad, ELSH değeri, köşeler) — merkeze göre, y yukarı, saat yönünde
SHAPES = [
    ('Square',   0,   [(-H, H), (H, H), (H, -H), (-H, -H)]),
    ('Dot',      20,  None),
    ('Diamond',  40,  [(0, H), (H, 0), (0, -H), (-H, 0)]),
    ('Plus',     60,  None),
    ('Bar',      80,  [(-0.36 * H, H), (0.36 * H, H), (0.36 * H, -H), (-0.36 * H, -H)]),
    ('Scanline', 100, [(-H, 0.36 * H), (H, 0.36 * H), (H, -0.36 * H), (-H, -0.36 * H)]),
]
T = H / 2.6
PLUS = [(-T, H), (T, H), (T, T), (H, T), (H, -T), (T, -T), (T, -H), (-T, -H), (-T, -T), (-H, -T), (-H, T), (-T, T)]


def resample(poly):
    """Çokgeni N noktaya böl; köşeler mutlaka nokta olsun; tepe ortasından başla, saat yönünde."""
    n = len(poly); L = [math.dist(poly[i], poly[(i + 1) % n]) for i in range(n)]
    per = sum(L); raw = [l / per * N for l in L]; cnt = [max(1, int(r)) for r in raw]
    while sum(cnt) < N:
        i = max(range(n), key=lambda k: raw[k] - cnt[k]); cnt[i] += 1
    while sum(cnt) > N:
        i = max(range(n), key=lambda k: cnt[k] - raw[k]); cnt[i] -= 1
    out = []
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        for k in range(cnt[i]):
            t = k / cnt[i]; out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    s = max(range(N), key=lambda k: (round(out[k][1], 3), -abs(out[k][0])))
    return out[s:] + out[:s]


def shape_points(name):
    if name == 'Dot':
        r = 0.48 * PX
        return [(r * math.sin(2 * math.pi * k / N), r * math.cos(2 * math.pi * k / N)) for k in range(N)]
    return resample(PLUS if name == 'Plus' else dict((s[0], s[2]) for s in SHAPES)[name])


BASE = {s[0]: shape_points(s[0]) for s in SHAPES}
for _k, _v in BASE.items(): assert len(_v) == N, (_k, len(_v))


def pixel_coords(shape):
    return [(round(PX / 2 + dx), round(PX / 2 + dy)) for (dx, dy) in BASE[shape]]


def build(path):
    G, _ = full_set()
    order = ['.notdef', 'space']; cmap = {32: 'space', 0xA0: 'space'}; glyphs = {}; adv = {}
    p = TTGlyphPen(None); p.moveTo((128, 0)); p.lineTo((128, 1280)); p.lineTo((768, 1280)); p.lineTo((768, 0)); p.closePath()
    p.moveTo((256, 128)); p.lineTo((640, 128)); p.lineTo((640, 1152)); p.lineTo((256, 1152)); p.closePath()
    glyphs['.notdef'] = p.glyph(); adv['.notdef'] = 896
    glyphs['space'] = TTGlyphPen(None).glyph(); adv['space'] = 4 * PX
    pen = TTGlyphPen(None); c = pixel_coords('Square'); pen.moveTo(c[0]); [pen.lineTo(q) for q in c[1:]]; pen.closePath()
    glyphs['pixel'] = pen.glyph(); order.append('pixel'); adv['pixel'] = PX
    names = {}; geom = {}

    def add(name, top, rows, mark=False):
        px, w = pixels(top, rows)
        a = (w + 1) * PX; sx = 0
        if mark:  # sıfır genişlik; önceki küçük harfin ortasına denk gelecek kadar sola (Modul ile aynı kural)
            sx = -4 - (w - 1) // 2 - (1 if w % 2 == 0 else 0)
            px = [(x + sx, y) for x, y in px]; a = 0
        pen = TTGlyphPen(glyphs)
        for (x, y) in px: pen.addComponent('pixel', (1, 0, 0, 1, x * PX, y * PX))
        glyphs[name] = pen.glyph(); order.append(name); adv[name] = a
        geom[name] = (w, top, top - len(rows), sx)

    for ch, (top, rows) in G.items():
        n = bp.gname(ch); names[ch] = n; cmap[ord(ch)] = n
        if ch == '-': cmap[0x2010] = n; cmap[0x2011] = n
        add(n, top, rows, mark=ch in MARKS)
    digits = '0123456789'; tw = max(len(G[d][1][0]) for d in digits)
    extra = {bp.gname(d) + '.tf': bp.tab(G[d], tw) for d in digits}
    extra['zero.slash'] = bp.SLASH_ZERO; extra['zero.slash.tf'] = bp.tab(bp.SLASH_ZERO, max(tw, 5))
    for n, (top, rows) in extra.items(): add(n, top, rows)

    fb = FontBuilder(UPM, isTTF=True)
    fb.setupGlyphOrder(order); fb.setupCharacterMap(cmap); fb.setupGlyf(glyphs)
    glyf = fb.font['glyf']
    for n in order:
        g = glyf[n]
        if g.isComposite(): g.components[0].flags |= 0x0400   # OVERLAP_COMPOUND: üst üste binen şekiller doğru dolsun
    hm = {}
    for n in order:
        g = glyf[n]; g.recalcBounds(glyf); hm[n] = (adv[n], g.xMin if g.numberOfContours else 0)
    fb.setupHorizontalMetrics(hm); fb.setupHorizontalHeader(ascent=LINE_ASC, descent=LINE_DESC, lineGap=0)
    gl = [glyf[n] for n in order if glyf[n].numberOfContours]
    ymax, ymin = max(g.yMax for g in gl), min(g.yMin for g in gl)
    ps = FAMILY
    fb.setupNameTable({'copyright': f'Copyright 2026 The {FAMILY} Project Authors ({REPO})',
                       'familyName': FAMILY, 'styleName': 'Regular', 'uniqueFontIdentifier': f'{VERSION};BKYP;{ps}-Regular',
                       'fullName': f'{FAMILY} Regular', 'version': f'Version {VERSION}', 'psName': ps + '-Regular',
                       'manufacturer': 'barkodyap.com', 'designer': 'Serkan KÖSEMEK', 'description': DESC,
                       'vendorURL': REPO, 'designerURL': 'https://barkodyap.com',
                       'licenseDescription': 'This Font Software is licensed under the SIL Open Font License, Version 1.1. '
                                             'This license is available with a FAQ at: https://openfontlicense.org',
                       'licenseInfoURL': 'https://openfontlicense.org'}, mac=False)
    fb.setupOS2(version=4, usWeightClass=400, usWidthClass=5, fsType=0, achVendID='BKYP', fsSelection=0x40 | 0x80,
                sTypoAscender=LINE_ASC, sTypoDescender=LINE_DESC, sTypoLineGap=0,
                usWinAscent=max(LINE_ASC, ymax), usWinDescent=max(-LINE_DESC, -ymin),
                sxHeight=7 * PX, sCapHeight=10 * PX, usDefaultChar=0, usBreakChar=32)
    fb.setupPost(isFixedPitch=0, underlinePosition=-2 * PX, underlineThickness=PX)
    fb.setupHead(unitsPerEm=UPM, fontRevision=float(VERSION))

    # --- değişken eksen: ELSH 0–100, her şekil kendi durağında tam, aralarda iki komşu şekil karışır ---
    fb.setupFvar(axes=[('ELSH', 0, 0, 100, 'Element Shape')],
                 instances=[dict(location={'ELSH': 0}, stylename='Regular')])
    stops = [s[1] / 100 for s in SHAPES]
    base = pixel_coords('Square'); vs = []
    for i, (nm, v, _) in enumerate(SHAPES[1:], start=1):
        tgt = pixel_coords(nm)
        deltas = [(b[0] - a[0], b[1] - a[1]) for a, b in zip(base, tgt)] + [(0, 0)] * 4
        lo = stops[i - 1]; hi = stops[i + 1] if i + 1 < len(stops) else stops[i]
        vs.append(TupleVariation({'ELSH': (lo, stops[i], hi)}, deltas))
    fb.setupGvar({'pixel': vs})
    # ELSH, Google Fonts eksen kaydında var (0–100, varsayılan 0); kayıttaki varsayılan adı "Default"
    fb.setupStat([dict(tag='ELSH', name='Element Shape', values=[dict(value=0, name='Default', flags=2)])])
    from fontTools.varLib import builder as vb
    from fontTools.ttLib.tables import otTables as ot
    vd = vb.buildVarData([], [[] for _ in fb.font.getGlyphOrder()], optimize=False)
    store = vb.buildVarStore(vb.buildVarRegionList([], ['ELSH']), [vd])
    hv = ot.HVAR(); hv.Version = 0x00010000; hv.VarStore = store; hv.AdvWidthMap = None; hv.LsbMap = None; hv.RsbMap = None
    t = newTable('HVAR'); t.table = hv; fb.font['HVAR'] = t
    prep = newTable('prep'); prep.program = ttProgram.Program()
    prep.program.fromAssembly(['PUSHW[ ]', '511', 'SCANCTRL[ ]', 'PUSHB[ ]', '4', 'SCANTYPE[ ]']); fb.font['prep'] = prep
    gasp = newTable('gasp'); gasp.version = 1; gasp.gaspRange = {0xFFFF: 0x000F}; fb.font['gasp'] = gasp

    fea = bp.make_fea(G, names, geom)
    top_marks = [names[m] for m in MARKS if ord(m) not in (0x0326, 0x0327, 0x0328)]
    if 'ı' in names and 'ȷ' in names:
        fea += (f"lookup DOTLESS {{ sub {names['i']} by {names['ı']}; sub {names['j']} by {names['ȷ']}; }} DOTLESS;\n"
                f"feature ccmp {{ sub [{names['i']} {names['j']}]' lookup DOTLESS [{' '.join(top_marks)}]; }} ccmp;\n")
    addOpenTypeFeaturesFromString(fb.font, fea)
    os2 = fb.font['OS/2']; os2.recalcUnicodeRanges(fb.font); os2.recalcCodePageRanges(fb.font)
    os2.usFirstCharIndex = min(cmap); os2.usLastCharIndex = max(c for c in cmap if c < 0x10000)
    fb.font['head'].created = fb.font['head'].modified = 0x0000_0000_E3C2_5A80
    fb.save(path)
    f = TTFont(path, recalcTimestamp=False); f.flavor = 'woff2'
    f.save(path.replace('/ttf/', '/woff2/').replace('.ttf', '.woff2'))
    return len(order)


if __name__ == '__main__':
    # feaLib tabloları kümelerin sırasına göre yerleştirir; sabit hash tohumu her derlemede bayt bayt aynı dosyayı verir
    if os.environ.get('PYTHONHASHSEED') != '0':
        os.environ['PYTHONHASHSEED'] = '0'; os.execv(sys.executable, [sys.executable] + sys.argv)
    out = sys.argv[1] if len(sys.argv) > 1 else '../fonts'
    os.makedirs(out + '/ttf', exist_ok=True); os.makedirs(out + '/woff2', exist_ok=True)
    print(f'{FAMILY}[ELSH]', build(f'{out}/ttf/{FAMILY}[ELSH].ttf'), 'glif')
