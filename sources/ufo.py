"""Python kaynaklarından düzenlenebilir UFO kaynakları üretir: python ufo.py  →  sources/ufo/*.ufo

Google Fonts, fontları kendi altyapısında (fontmake / gftools builder) yeniden derler; bunun için bir font düzenleyicisinin
açabildiği kaynak ister (.ufo, .designspace, .glyphs). Bu betik derleme betiğini olduğu gibi çalıştırır ve kaydedilen her
TTF'yi, derlemede kullanılan OpenType özellik metniyle (features.fea) birlikte bir UFO'ya aktarır:
  - konturlar TrueType (quadratic) noktalarıyla, UFO yönünde (dış kontur saat yönünün tersine)
  - genişlikler, Unicode değerleri, glif sırası, font bilgileri (ad tablosu, OS/2, hhea, post, gasp)
  - kern, mark, mkmk, ccmp, calt, locl, tnum, zero ve GDEF: features.fea içinde, derlemedekiyle birebir aynı
Değişken fontlarda her eksen durağı için bir UFO ve bunları bağlayan bir .designspace yazılır (eksen, kaynaklar,
adlandırılmış örnekler ve rvrn için glif değiştirme kuralları).
UFO'lar Python kaynaklarıyla aynı fontu verir; ikisinden biri değişirse UFO'lar bu betikle yeniden üretilir.
Kullanım: python ufo.py [çıktı klasörü]   (fontlar da yeniden yazılır; varsayılan ../fonts)"""
import os, sys, runpy, shutil, datetime

if os.environ.get('PYTHONHASHSEED') != '0':          # derleme betiğiyle aynı, bayt bayt aynı sonuç için
    os.environ['PYTHONHASHSEED'] = '0'; os.execv(sys.executable, [sys.executable] + sys.argv)

import fontTools.feaLib.builder as feabuilder
from fontTools.ttLib import TTFont
from fontTools.pens.pointPen import ReverseContourPointPen
from fontTools.varLib import instancer
from fontTools.designspaceLib import DesignSpaceDocument, AxisDescriptor, SourceDescriptor, InstanceDescriptor, RuleDescriptor
import ufoLib2

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = 'sekil.py'   # projenin derleme betiği
UFO_DIR = os.path.join(HERE, 'ufo')
_fea = {}          # TTFont nesnesi → derlemede kullanılan özellik metni
_fea_path = {}     # kaydedilen dosya → özellik metni (dosyadan yeniden yüklenen fontlar için)

_orig_add = feabuilder.addOpenTypeFeaturesFromString
def _add(font, features, *a, **k):
    _fea[id(font)] = _fea.get(id(font), '') + features
    return _orig_add(font, features, *a, **k)
feabuilder.addOpenTypeFeaturesFromString = _add

_orig_init = TTFont.__init__
def _init(self, file=None, *a, **k):
    _orig_init(self, file, *a, **k)
    if isinstance(file, str) and os.path.abspath(file) in _fea_path: _fea[id(self)] = _fea_path[os.path.abspath(file)]
TTFont.__init__ = _init

_orig_save = TTFont.save
def _save(self, file, *a, **k):
    r = _orig_save(self, file, *a, **k)
    if isinstance(file, str) and file.endswith('.ttf') and self.flavor is None:
        fea = _fea.get(id(self), ''); _fea_path[os.path.abspath(file)] = fea
        if os.path.basename(file).startswith('_'): return r          # ara dosya (örneğin taban font), kaynak değil
        if 'fvar' in self: to_designspace(file, fea)
        else: to_ufo(self, fea, file)
    return r
TTFont.save = _save


def _nm(f, i):
    n = f['name'].getName(i, 3, 1, 0x409)
    return n.toUnicode() if n else None


def to_ufo(f, fea, ttf_path, name=None):
    ps = _nm(f, 6) or os.path.basename(ttf_path)[:-4]
    path = os.path.join(UFO_DIR, (name or ps).replace('[', '').replace(']', '') + '.ufo')
    u = ufoLib2.Font()
    order = f.getGlyphOrder()
    cmap = {}
    for cp, g in f.getBestCmap().items(): cmap.setdefault(g, []).append(cp)
    glyf, hmtx = f['glyf'], f['hmtx']
    for name in order:
        g = u.newGlyph(name)
        g.width = hmtx[name][0]
        g.unicodes = sorted(cmap.get(name, []))
        glyf[name].drawPoints(ReverseContourPointPen(g.getPointPen()), glyf)
    u.lib['public.glyphOrder'] = order
    u.lib['public.postscriptNames'] = {n: n for n in order}
    i, os2, hhea, head, post = u.info, f['OS/2'], f['hhea'], f['head'], f['post']
    fam16, sub17 = _nm(f, 16), _nm(f, 17)
    i.familyName = fam16 or _nm(f, 1); i.styleName = sub17 or _nm(f, 2)
    i.styleMapFamilyName = _nm(f, 1); i.styleMapStyleName = _nm(f, 2).lower()
    if fam16: i.openTypeNamePreferredFamilyName = fam16; i.openTypeNamePreferredSubfamilyName = sub17
    i.copyright = _nm(f, 0); i.openTypeNameUniqueID = _nm(f, 3); i.openTypeNameVersion = _nm(f, 5)
    i.postscriptFontName = ps; i.openTypeNameManufacturer = _nm(f, 8); i.openTypeNameDesigner = _nm(f, 9)
    i.openTypeNameDescription = _nm(f, 10); i.openTypeNameManufacturerURL = _nm(f, 11); i.openTypeNameDesignerURL = _nm(f, 12)
    i.openTypeNameLicense = _nm(f, 13); i.openTypeNameLicenseURL = _nm(f, 14)
    rev = round(head.fontRevision, 3); i.versionMajor = int(rev); i.versionMinor = round((rev - int(rev)) * 1000)
    i.unitsPerEm = head.unitsPerEm
    i.openTypeHeadCreated = (datetime.datetime(1904, 1, 1) + datetime.timedelta(seconds=head.created)).strftime('%Y/%m/%d %H:%M:%S')
    i.ascender, i.descender = os2.sTypoAscender, os2.sTypoDescender
    i.xHeight, i.capHeight = os2.sxHeight, os2.sCapHeight
    i.openTypeHheaAscender, i.openTypeHheaDescender, i.openTypeHheaLineGap = hhea.ascent, hhea.descent, hhea.lineGap
    i.openTypeOS2TypoAscender, i.openTypeOS2TypoDescender, i.openTypeOS2TypoLineGap = os2.sTypoAscender, os2.sTypoDescender, os2.sTypoLineGap
    i.openTypeOS2WinAscent, i.openTypeOS2WinDescent = os2.usWinAscent, os2.usWinDescent
    i.openTypeOS2VendorID = os2.achVendID; i.openTypeOS2WeightClass = os2.usWeightClass; i.openTypeOS2WidthClass = os2.usWidthClass
    i.openTypeOS2Type = [b for b in range(16) if os2.fsType >> b & 1]
    i.openTypeOS2Selection = [b for b in (7, 8, 9) if os2.fsSelection >> b & 1]
    p = os2.panose
    keys = ['bFamilyType', 'bSerifStyle', 'bWeight', 'bProportion', 'bContrast', 'bStrokeVariation', 'bArmStyle',
            'bLetterForm', 'bMidline', 'bXHeight']
    i.openTypeOS2Panose = [p[k] if isinstance(p, dict) else getattr(p, k) for k in keys]
    i.postscriptUnderlinePosition, i.postscriptUnderlineThickness = post.underlinePosition, post.underlineThickness
    i.postscriptIsFixedPitch = bool(post.isFixedPitch)
    if 'gasp' in f:
        i.openTypeGaspRangeRecords = [{'rangeMaxPPEM': k, 'rangeGaspBehavior': [b for b in range(4) if v >> b & 1]}
                                      for k, v in sorted(f['gasp'].gaspRange.items())]
    u.features.text = '# Derleme betiğinin ürettiği OpenType özellikleri (sources/*.py); UFO ile birlikte yeniden üretilir.\n' + fea
    if os.path.exists(path): shutil.rmtree(path)
    os.makedirs(UFO_DIR, exist_ok=True)
    u.save(path)
    print('UFO', os.path.relpath(path, HERE))
    return path


def to_designspace(ttf_path, fea):
    """Değişken font: eksen durakları (gvar tepe noktaları) birer UFO olur; rvrn değiştirmeleri designspace kuralı olur."""
    f = TTFont(ttf_path)
    axes = f['fvar'].axes
    def denorm(ax, v, snap=True):
        x = ax.defaultValue + v * ((ax.defaultValue - ax.minValue) if v < 0 else (ax.maxValue - ax.defaultValue))
        if not snap: return round(x, 4)                   # kural sınırları olduğu gibi (12'nin hemen altı gibi)
        x = round(x, 2)                                   # kaynak konumları: F2Dot14 yuvarlama artığını temizle (20.001 → 20)
        return float(round(x)) if abs(x - round(x)) < 0.01 else x
    peaks = set()
    for tvs in f['gvar'].variations.values():
        for tv in tvs:
            peaks.add(tuple(sorted((tag, denorm(next(a for a in axes if a.axisTag == tag), p[1]))
                                   for tag, p in tv.axes.items())))
    default = tuple(sorted((a.axisTag, a.defaultValue) for a in axes))
    locs = [default] + sorted(peaks - {default})
    fam = (_nm(f, 16) or _nm(f, 1)).replace(' ', '')
    doc = DesignSpaceDocument(); names = {}
    for a in axes:
        ad = AxisDescriptor(); ad.tag = a.axisTag; ad.name = f['name'].getDebugName(a.axisNameID) or a.axisTag
        ad.minimum, ad.default, ad.maximum = a.minValue, a.defaultValue, a.maxValue
        doc.addAxis(ad); names[a.axisTag] = ad.name
    for loc in locs:
        tag = '-'.join(f'{t}{v:g}' for t, v in loc)
        if loc == default:
            inst = f; uname = fam if len(locs) == 1 else f'{fam}-{tag}'
        else:
            inst = instancer.instantiateVariableFont(TTFont(ttf_path), dict(loc), updateFontNames=False)
            uname = f'{fam}-{tag}'
        up = to_ufo(inst, fea, ttf_path, uname)
        sd = SourceDescriptor(); sd.filename = os.path.relpath(up, HERE); sd.name = uname
        sd.location = {names[t]: v for t, v in loc}
        if loc == default: sd.copyLib = sd.copyInfo = sd.copyFeatures = sd.copyGroups = True
        doc.addSource(sd)
    if len(locs) == 1:
        # dış hatlar eksen boyunca değişmiyorsa (yalnızca rvrn kuralları), derleyiciler değişken font kursun diye
        # aynı UFO eksenin her iki ucunda da kaynak olarak gösterilir; farkı sıfırdır
        for a in axes:
            for v in (a.minValue, a.maxValue):
                if v == a.defaultValue: continue
                sd = SourceDescriptor(); sd.filename = doc.sources[0].filename; sd.name = f'{doc.sources[0].name}-{a.axisTag}{v:g}'
                sd.location = dict(doc.sources[0].location); sd.location[names[a.axisTag]] = v
                doc.addSource(sd)
    fv = f['GSUB'].table.FeatureVariations if 'GSUB' in f and getattr(f['GSUB'].table, 'FeatureVariations', None) else None
    if fv:
        lookups = f['GSUB'].table.LookupList.Lookup
        for i, rec in enumerate(fv.FeatureVariationRecord):
            rd = RuleDescriptor(); rd.name = f'rule{i + 1}'
            rd.conditionSets = [[{'name': names[axes[c.AxisIndex].axisTag],
                                  'minimum': denorm(axes[c.AxisIndex], c.FilterRangeMinValue, False),
                                  'maximum': denorm(axes[c.AxisIndex], c.FilterRangeMaxValue, False)}
                                 for c in rec.ConditionSet.ConditionTable]]
            subs = {}
            for sr in rec.FeatureTableSubstitution.SubstitutionRecord:
                for li in sr.Feature.LookupListIndex:
                    for st in lookups[li].SubTable: subs.update(st.mapping)
            rd.subs = sorted(subs.items())
            doc.addRule(rd)
        doc.rulesProcessingLast = False      # kurallar rvrn özelliğine yazılır (asıl fonttaki gibi)
    for inst in f['fvar'].instances:
        idsc = InstanceDescriptor(); idsc.familyName = _nm(f, 16) or _nm(f, 1)
        idsc.styleName = f['name'].getDebugName(inst.subfamilyNameID)
        idsc.location = {names[t]: v for t, v in inst.coordinates.items()}
        doc.addInstance(idsc)
    dpath = os.path.join(HERE, fam + '.designspace')
    doc.write(dpath)
    print('DESIGNSPACE', os.path.relpath(dpath, HERE), len(locs), 'kaynak,', len(doc.rules), 'kural')


if __name__ == '__main__':
    script = os.path.join(HERE, BUILD)
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'fonts')
    os.chdir(HERE); sys.path.insert(0, HERE)
    sys.argv = [script, out]
    runpy.run_path(script, run_name='__main__')
