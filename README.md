# Şekil

**A variable pixel typeface: one axis, six pixel shapes.**

![Şekil shapes](documentation/sekil-shapes.png)

Şekil (Turkish for "shape") is built on the same 16-pixel skeleton as [Modul](https://github.com/serkankosemek-maker/modul), but every letter is made of one single pixel. A variable axis changes that pixel, and every letter changes with it: square, dot, diamond, plus, barcode bar and scanline. Every value in between is a shape of its own.

![Along the axis](documentation/sekil-axis.png)

## The axis

`ELSH` (Element Shape), 0 to 100, default 0. It is registered in the [Google Fonts Axis Registry](https://github.com/google/fonts/tree/main/axisregistry).

| ELSH | Pixel |
|---|---|
| 0 | Square |
| 20 | Dot |
| 40 | Diamond |
| 60 | Plus |
| 80 | Bar |
| 100 | Scanline |

```css
font-family: 'Sekil';
font-variation-settings: 'ELSH' 20;   /* dots */
```

![Şekil dot](documentation/sekil-dot.png)

## Specs

- One variable font: `Sekil[ELSH].ttf`; the family name inside the font is ASCII, `Sekil`
- Cap height 10 px, x-height 7 px, ascenders 11 px, descender 3 px; 1 pixel = 128 units of a 2048-unit em; default line height 1.25 em
- Latin: Turkish and all Western, Central and Eastern European alphabets (GF Latin Core), 361 characters plus 14 combining marks
- OpenType: `kern`, `tnum` (tabular figures), `zero` (slashed zero), `ccmp`, `mark`, `mkmk`

## Building

The letters are defined pixel by pixel in Python (`sources/glifler.py`, `sources/genis.py`) and shared with Modul. `sources/sekil.py` builds every letter from components of one `pixel` glyph and gives only that glyph its variations. Every build gives byte-identical fonts.

```
cd sources
pip install -r requirements.txt
python sekil.py ../fonts   # writes fonts/ttf and fonts/woff2
```

### UFO sources

The editable sources for font editors and for the Google Fonts toolchain are one UFO for each of the six pixel shapes (ELSH 0, 20, 40, 60, 80, 100) and `sources/Sekil.designspace`, which joins them on the Element Shape axis. They are generated from the Python sources by `sources/ufo.py`, which runs the build and exports every font with its exact OpenType feature code (`features.fea`), so the two never drift apart. Built with fontmake or gftools, the designspace gives the same glyphs, metrics, features and shaping as the Python build.

```
cd sources
python ufo.py ../fonts          # rebuilds the fonts and regenerates the UFO sources
gftools builder config.yaml     # builds the fonts from the UFO sources (Google Fonts toolchain)
```

## License

Copyright 2026 The Sekil Project Authors. This Font Software is licensed under the SIL Open Font License, Version 1.1 (see `OFL.txt`). The license is also available with a FAQ at https://openfontlicense.org

## Author

Serkan KÖSEMEK, Istanbul. More: [barkodyap.com/font](https://barkodyap.com/font)

---

**Türkçe:** Şekil, değişken bir piksel fonttur: tek bir eksen her pikseli kareden noktaya, elmasa, artıya, barkod çubuğuna ve tarama çizgisine çevirir. Ücretsizdir; SIL Open Font License 1.1 ile kişisel ve ticari işlerde kullanılabilir, değiştirilebilir ve dağıtılabilir.
