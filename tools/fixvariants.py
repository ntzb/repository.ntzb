"""Carry af3hebrew's Bold Hebrew into upstream's Bold-Lines, Bold-Lines-Tiny and Bold-Spaced.

The Lines fonts draw no letters, only a bar above and below each glyph's advance, so they
take our Bold's Hebrew advances. Spaced is Bold shifted right and widened, so it takes our
Bold's outlines with the same shift.

usage: fixvariants.py OURS_BOLD UPSTREAM_DIR OUT_DIR
"""
import os
import sys

from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

RANGES = ((0x0590, 0x05FF), (0xFB1D, 0xFB4F))
RESTORED = (0x05DA, 0x05DD, 0x05E5, 0xFB47, 0x200D, 0x25CE)
# Bars per Lines font: (overhang, (y0, y1), (y0, y1)), as upstream draws them
BARS = {"Bold-Lines": (48, (-1440, -1200), (2689, 2929)),
        "Bold-Lines-Tiny": (34, (-816, -645), (2134, 2305))}


def wanted(ours):
    cm = ours.getBestCmap()
    cps = [cp for lo, hi in RANGES for cp in range(lo, hi + 1) if cp in cm] + list(RESTORED)
    return {cp: cm[cp] for cp in cps}


def outline(font, name, dx=0):
    rec = DecomposingRecordingPen(font.getGlyphSet())
    font.getGlyphSet()[name].draw(rec)
    pen = TTGlyphPen(None)
    for op, args in rec.value:
        getattr(pen, op)(*[(x + dx, y) for x, y in args])
    return pen.glyph()


def bars(adv, over, lo, hi):
    pen = TTGlyphPen(None)
    for y0, y1 in (lo, hi):
        pen.moveTo((-over, y0))
        pen.lineTo((-over, y1))
        pen.lineTo((adv + over, y1))
        pen.lineTo((adv + over, y0))
        pen.closePath()
    return pen.glyph()


def put(font, name, cps, glyph, adv, lsb):
    if name not in font['glyf'].glyphs:
        font.setGlyphOrder(font.getGlyphOrder() + [name])
    font['glyf'][name] = glyph
    glyph.recalcBounds(font['glyf'])
    font['hmtx'][name] = (adv, getattr(glyph, 'xMin', 0) if glyph.numberOfContours else lsb)
    for t in font['cmap'].tables:
        if t.isUnicode():
            for cp in cps:
                if cp <= 0xFFFF or t.format in (12, 13):
                    t.cmap[cp] = name


def main(ours_path, updir, outdir):
    ours = TTFont(ours_path)
    bold = TTFont(os.path.join(updir, "Inter-Unicode-Bold.ttf"))
    names = {}
    for cp, name in wanted(ours).items():
        names.setdefault(name, []).append(cp)
    for variant in ("Bold-Lines", "Bold-Lines-Tiny", "Bold-Spaced"):
        font = TTFont(os.path.join(updir, "Inter-Unicode-%s.ttf" % variant))
        cm = font.getBestCmap()
        for name, cps in names.items():
            adv = ours['hmtx'][name][0]
            if variant in BARS:
                glyph = bars(adv, *BARS[variant]) if adv else TTGlyphPen(None).glyph()
                put(font, name, cps, glyph, adv, 0)
                continue
            up = cm.get(cps[0])
            if up is not None:
                dadv = font['hmtx'][up][0] - bold['hmtx'][up][0]
                dx = font['hmtx'][up][1] - bold['hmtx'][up][1]
            else:
                dadv, dx = (307, 153) if adv else (0, 0)
            put(font, name, cps, outline(ours, name, dx), adv + dadv, 0)
        out = os.path.join(outdir, "Inter-Unicode-%s.ttf" % variant)
        font.save(out)
        print("%-16s %d glyphs -> %s" % (variant, len(names), out))


if __name__ == "__main__":
    main(*sys.argv[1:4])
