import unicodedata, os, sys
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.ttLib import TTFont, newTable
from fontTools.agl import UV2AGL
from build import pixels, trace, draw_solid, draw_grid, draw_dot, PX
from genis import full_set, compose, MARKS
import genis

VERSION = '1.000'  # Google Fonts en az 1.000 ister; fontun herkese açık adı yine yalnızca "Modul"
UPM, ASC, DESC = 2048, 13 * 128, -3 * 128
# Satır aralığı (hhea/typo/win): Google Fonts en az 1.2 em ister → 15 + 5 = 20 piksel (1.25 em); harfler değişmez
LINE_ASC, LINE_DESC = 15 * 128, -5 * 128
REPO = 'https://github.com/serkankosemek-maker/modul'
SPACE, TRACK = 4, 1

# ---------------- Bold ----------------
def holes(rows):
    W, H = len(rows[0]) + 2, len(rows) + 2
    grid = [['.'] * W] + [['.'] + list(r) + ['.'] for r in rows] + [['.'] * W]
    seen = set(); n = 0
    for y in range(H):
        for x in range(W):
            if grid[y][x] != '.' or (x, y) in seen: continue
            stack = [(x, y)]; seen.add((x, y)); border = False
            while stack:
                cx, cy = stack.pop()
                if cx in (0, W - 1) or cy in (0, H - 1): border = True
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = cx + dx, cy + dy
                    if 0 <= nx < W and 0 <= ny < H and grid[ny][nx] == '.' and (nx, ny) not in seen:
                        seen.add((nx, ny)); stack.append((nx, ny))
            if not border: n += 1
    return n

def smear(rows):
    out = []
    for r in rows:
        s = r + '.'
        out.append(''.join('#' if (s[i] == '#' or (i > 0 and s[i - 1] == '#')) else '.' for i in range(len(s))))
    return out

def embolden(top, rows):
    b = smear(rows)
    if holes(b) == holes(rows): return (top, b), False
    w = len(rows[0]); mid = w // 2
    stretched = [r[:mid] + r[mid - 1] + r[mid:] if r[mid - 1] == '#' and r[mid] == '#' else r[:mid] + r[mid] + r[mid:] for r in rows]
    b2 = smear(stretched)
    if holes(b2) == holes(rows): return (top, b2), False
    return (top, b), True

# ---------------- Adlar ----------------
def gname(ch):
    cp = ord(ch)
    if cp in UV2AGL: return UV2AGL[cp]
    return 'uni%04X' % cp

def base_letter(ch):
    d = unicodedata.decomposition(ch).split()
    while d and not d[0].startswith('<'):
        ch = chr(int(d[0], 16)); d = unicodedata.decomposition(ch).split()
    return ch

def tab(top_rows, width):
    top, rows = top_rows; w = len(rows[0]); l = (width - w) // 2; r = width - w - l
    return (top, ['.' * l + x + '.' * r for x in rows])

def components(rows):
    seen=set(); n=0
    for y,r in enumerate(rows):
        for x,c in enumerate(r):
            if c=='#' and (x,y) not in seen:
                n+=1; st=[(x,y)]; seen.add((x,y))
                while st:
                    cx,cy=st.pop()
                    for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
                        nx,ny=cx+dx,cy+dy
                        if 0<=ny<len(rows) and 0<=nx<len(rows[ny]) and rows[ny][nx]=='#' and (nx,ny) not in seen:
                            seen.add((nx,ny)); st.append((nx,ny))
    return n

def bold_acc(rows, m, w):
    if m == '0308':
        gap = 2 if w >= 6 else 1
        return ['##' + '.' * gap + '##']
    sm = smear(rows)
    return sm if components(sm) == components(rows) else rows

BOLD_OVR = {
 '…': (1, ["##.##.##"]),
 '"': (10, ["##.##", "##.##"]),
 '¨': (10, ["##..##"]),
 '“': (10, [".##.##", "##.##.", "##.##."]),
 '”': (10, [".##.##", ".##.##", "##.##."]),
 '„': (1, [".##.##", "##.##."]),
 '0': (10, [".#####.", "##...##", "##...##", "##...##", "##.#.##", "##.#.##", "##...##", "##...##", "##...##", ".#####."]),
 '©': (9, [".########.", "##......##", "##.####.##", "##.##...##", "##.##...##", "##.####.##", "##......##", ".########."]),
 '®': (9, [".########.", "##......##", "##.###..##", "##.##.#.##", "##.###..##", "##.##.#.##", "##......##", ".########."]),
 'ø': (7, [".####.", "##..##", "##.###", "##.###", "###.##", "###.##", ".####."]),
 'Ø': (10, [".#####.", "##...##", "##..###", "##..###", "##.#.##", "##.#.##", "###..##", "###..##", "##...##", ".#####."]),
 'ẞ': (10, ["#######", "##...##", "##..##.", "##.##..", "##..##.", "##...##", "##...##", "##...##", "##...##", "##.###."]),  # ẞ taslağı, elle Bold
 'zero.slash': (10, [".#####.", "##...##", "##..###", "##..###", "##.#.##", "##.#.##", "###..##", "###..##", "##...##", ".#####."]),
}
SLASH_ZERO = (10, [".###.", "#...#", "#..##", "#..##", "#.#.#", "#.#.#", "##..#", "##..#", "#...#", ".###."])

def mark_fea(names, geom):
    """Aksan bağlantı noktaları (mark/mkmk): her harfin piksel ölçüsünden. Üst aksan, harfin tepesinden 1 piksel boşlukla;
    alt aksan, harfin altına. geom[ad] = (genişlik_px, üst_px, alt_px, x_kayma_px)."""
    mk = {c: names[c] for c in MARKS if c in names}
    alt = {c for c in mk if ord(c) in (0x0326, 0x0327, 0x0328)}
    def cx(n): w, t, b, sx = geom[n]; return int((sx + w / 2) * PX)
    out = []
    for c, n in mk.items():
        w, t, b, sx = geom[n]
        if c in alt: out.append(f"markClass {n} <anchor {cx(n)} 0> @ALT;")
        else: out.append(f"markClass {n} <anchor {cx(n)} {7 * PX}> @UST;")
    out.append("feature mark {")
    for c, n in names.items():
        if c in mk or n not in geom: continue
        w, t, b, sx = geom[n]
        out.append(f"  pos base {n} <anchor {cx(n)} {t * PX}> mark @UST <anchor {cx(n)} {min(0, b) * PX}> mark @ALT;")
    out.append("} mark;")
    out.append("feature mkmk {")
    for c, n in mk.items():
        w, t, b, sx = geom[n]
        if c in alt: out.append(f"  pos mark {n} <anchor {cx(n)} {b * PX}> mark @ALT;")
        else: out.append(f"  pos mark {n} <anchor {cx(n)} {t * PX}> mark @UST;")
    out.append("} mkmk;")
    return "\n".join(out) + "\n"

def make_fea(G, names, geom=None):
    def cls(chars): return ' '.join(names[c] for c in chars if c in names)
    allc = list(G.keys())
    group = lambda letters: [c for c in allc if base_letter(c) in letters and len(c) == 1]
    T = group('TŦ') ; V = group('V'); W = group('W'); Y = group('Y'); L = [c for c in group('LŁ') if c != 'Ŀ']
    F = group('F'); P = group('PÞ')
    rnd = group('aceosuøæœ')
    low = ['.', ',', '…', '‚', '„']; q = ['’', '”', "'", '"']
    fea = f"""
languagesystem DFLT dflt;
languagesystem latn dflt;
languagesystem latn TRK;
@T = [{cls(T)}]; @V = [{cls(V)}]; @W = [{cls(W)}]; @Y = [{cls(Y)}]; @L = [{cls(L)}];
@F = [{cls(F)}]; @P = [{cls(P)}]; @RND = [{cls(rnd)}]; @LOW = [{cls(low)}]; @Q = [{cls(q)}];
@R = [{cls(group('r'))}];
feature kern {{
  pos @T @RND -{PX}; pos @T @LOW -{PX};
  pos @V @RND -{PX}; pos @V @LOW -{PX};
  pos @W @LOW -{PX};
  pos @Y @RND -{PX}; pos @Y @LOW -{PX};
  pos @L @T -{PX}; pos @L @V -{PX}; pos @L @Y -{PX}; pos @L @Q -{PX};
  pos @F @LOW -{PX}; pos @P @LOW -{PX}; pos @R @LOW -{PX};
}} kern;
feature tnum {{
  sub [zero one two three four five six seven eight nine] by [zero.tf one.tf two.tf three.tf four.tf five.tf six.tf seven.tf eight.tf nine.tf];
}} tnum;
feature zero {{
  sub zero by zero.slash; sub zero.tf by zero.slash.tf;
}} zero;
"""
    # ccmp: harf + birleşen aksan → hazır aksanlı harf (ayrık yazılmış metin de doğru görünür)
    mk = {c: names[c] for c in MARKS if c in names}
    ligs = []
    for c in allc:
        d = unicodedata.decomposition(c).split()
        if len(c) != 1 or len(d) != 2 or d[0].startswith('<'): continue
        b, m = chr(int(d[0], 16)), chr(int(d[1], 16))
        if b in names and m in mk and c in names: ligs.append(f"  sub {names[b]} {mk[m]} by {names[c]};")
    fea += "feature ccmp {\n" + "\n".join(ligs) + "\n} ccmp;\n"
    bases = [n for c, n in names.items() if c not in mk]
    if geom: fea += mark_fea(names, geom)
    fea += "table GDEF {\n  GlyphClassDef [" + " ".join(bases) + "], , [" + " ".join(mk.values()) + "], ;\n} GDEF;\n"
    return fea

def build(family, style, drawer, G, path):
    bold = style == 'Bold'
    order = ['.notdef', 'space']; cmap = {32: 'space', 0xA0: 'space'}; glyphs = {}; metrics = {}
    pen = TTGlyphPen(None)
    for (a, b, c, d) in [(128, 0, 768, 1280)]:
        pen.moveTo((a, b)); pen.lineTo((a, d)); pen.lineTo((c, d)); pen.lineTo((c, b)); pen.closePath()
        pen.moveTo((a + 128, b + 128)); pen.lineTo((c - 128, b + 128)); pen.lineTo((c - 128, d - 128)); pen.lineTo((a + 128, d - 128)); pen.closePath()
    glyphs['.notdef'] = pen.glyph(); metrics['.notdef'] = (896, 128)
    glyphs['space'] = TTGlyphPen(None).glyph(); metrics['space'] = ((SPACE + (1 if bold else 0)) * PX, 0)
    names = {}; flagged = []; geom = {}
    def bmp(key, tr):
        if not bold: return tr
        if key in BOLD_OVR: return BOLD_OVR[key]
        r, f = embolden(*tr)
        if f: flagged.append(key)
        return r
    BG = {}
    for ch, tr in G.items():
        if bold and ch not in BOLD_OVR and len(unicodedata.decomposition(ch).split()) == 2 and not unicodedata.decomposition(ch).startswith('<'):
            continue
        BG[ch] = bmp(ch, tr)
    if bold:
        for ch in G:
            if ch in BG: continue
            r = compose(ch, BG, bold_acc)
            BG[ch] = r if r else bmp(ch, G[ch])
        BG = {ch: BG[ch] for ch in G}
    digits = '0123456789'
    tw = max(len(BG[d][1][0]) for d in digits)
    extra = {gname(d) + '.tf': tab(BG[d], tw) for d in digits}
    zs = bmp('zero.slash', SLASH_ZERO)
    extra['zero.slash'] = zs; extra['zero.slash.tf'] = tab(zs, max(tw, len(zs[1][0])))
    items = [(ch, gname(ch), tr) for ch, tr in BG.items()] + [(None, n, tr) for n, tr in extra.items()]
    for ch, name, (top, rows) in items:
        px, w = pixels(top, rows)
        adv = (w + TRACK) * PX
        sx = 0
        if ch in MARKS:  # sıfır genişlik; önceki 5 piksellik küçük harfin (artı harf arası) ortasına denk gelecek kadar sola
            sx = -4 - (w - 1) // 2 - (1 if w % 2 == 0 else 0)
            px = [(x + sx, y) for x, y in px]; adv = 0
        p = TTGlyphPen(None); drawer(p, px)
        glyphs[name] = p.glyph(); order.append(name); metrics[name] = (adv, 0)
        geom[name] = (w, top, top - len(rows), sx)
        if ch:
            cmap[ord(ch)] = name; names[ch] = name
            if ch == '-': cmap[0x2010] = name; cmap[0x2011] = name
    fb = FontBuilder(UPM, isTTF=True)
    fb.setupGlyphOrder(order); fb.setupCharacterMap(cmap); fb.setupGlyf(glyphs)
    # sol taban boşluğu = konturun xMin değeri
    hm = {}
    for n in order:
        g = fb.font['glyf'][n]; g.recalcBounds(fb.font['glyf'])
        hm[n] = (metrics[n][0], getattr(g, 'xMin', 0) if g.numberOfContours else 0)
    fb.setupHorizontalMetrics(hm)
    ymax = max((fb.font['glyf'][n].yMax for n in order if fb.font['glyf'][n].numberOfContours), default=ASC)
    ymin = min((fb.font['glyf'][n].yMin for n in order if fb.font['glyf'][n].numberOfContours), default=DESC)
    fb.setupHorizontalHeader(ascent=LINE_ASC, descent=LINE_DESC, lineGap=0)
    fam = family; ps = family.replace(' ', '') + '-' + style
    fb.setupNameTable({
        'copyright': f'Copyright 2026 The Modul Project Authors ({REPO})',
        'familyName': fam, 'styleName': style,
        'uniqueFontIdentifier': f'{VERSION};BKYP;{ps}',
        'fullName': f'{fam} {style}', 'version': f'Version {VERSION}', 'psName': ps,
        'manufacturer': 'barkodyap.com', 'designer': 'Serkan KÖSEMEK',
        'description': 'Modul: barkod ve etiket dünyası için piksel font. Büyük harf 10, küçük harf 7 piksel.',
        'vendorURL': REPO, 'designerURL': 'https://barkodyap.com',
        # lisans: SIL Open Font License 1.1 (2026-11-28 kararı; metin modul/OFL.txt)
        'licenseDescription': 'This Font Software is licensed under the SIL Open Font License, Version 1.1. This license is available with a FAQ at: https://openfontlicense.org',
        'licenseInfoURL': 'https://openfontlicense.org',
    }, mac=False)
    fb.setupOS2(version=4, usWeightClass=700 if bold else 400, usWidthClass=5, fsType=0, achVendID='BKYP',
                fsSelection=(0x20 if bold else 0x40) | 0x80,
                sTypoAscender=LINE_ASC, sTypoDescender=LINE_DESC, sTypoLineGap=0,
                usWinAscent=max(LINE_ASC, ymax), usWinDescent=max(-LINE_DESC, -ymin),
                sxHeight=7 * PX, sCapHeight=10 * PX, usDefaultChar=0, usBreakChar=32,
                panose={'bFamilyType': 2, 'bSerifStyle': 11, 'bWeight': 8 if bold else 5, 'bProportion': 3,
                        'bContrast': 2, 'bStrokeVariation': 2, 'bArmStyle': 3, 'bLetterForm': 2, 'bMidline': 2, 'bXHeight': 4})
    fb.setupPost(isFixedPitch=0, underlinePosition=-2 * PX, underlineThickness=PX)
    fb.setupHead(unitsPerEm=UPM, fontRevision=float(VERSION), macStyle=1 if bold else 0)
    from fontTools.ttLib.tables import ttProgram
    prep = newTable('prep'); prep.program = ttProgram.Program()
    prep.program.fromAssembly(['PUSHW[ ]', '511', 'SCANCTRL[ ]', 'PUSHB[ ]', '4', 'SCANTYPE[ ]'])
    fb.font['prep'] = prep
    gasp = newTable('gasp'); gasp.version = 1; gasp.gaspRange = {0xFFFF: 0x000F}; fb.font['gasp'] = gasp
    addOpenTypeFeaturesFromString(fb.font, make_fea(G, names, geom))
    os2 = fb.font['OS/2']; os2.recalcUnicodeRanges(fb.font); os2.recalcCodePageRanges(fb.font)
    os2.usFirstCharIndex = min(cmap); os2.usLastCharIndex = max(c for c in cmap if c < 0x10000)
    fb.font['head'].created = fb.font['head'].modified = 0x0000_0000_E3C2_5A80
    fb.save(path)
    f = TTFont(path); f.flavor = 'woff2'; f.save(path.replace('.ttf', '.woff2'))
    return len(order), flagged

if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out + '/ttf', exist_ok=True); os.makedirs(out + '/woff2', exist_ok=True)
    G, missing = full_set()
    for family, drawer in [('Modul', draw_solid), ('Modul Grid', draw_grid), ('Modul Dot', draw_dot)]:
        for style in ['Regular', 'Bold']:
            ps = family.replace(' ', '') + '-' + style
            n, fl = build(family, style, drawer, G, f'{out}/ttf/{ps}.ttf')
            os.replace(f'{out}/ttf/{ps}.woff2', f'{out}/woff2/{ps}.woff2')
            print(ps, n, 'glif', ('| kontrol: ' + ''.join(fl)) if fl else '')
