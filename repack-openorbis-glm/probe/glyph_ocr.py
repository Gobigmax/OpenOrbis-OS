#!/usr/bin/env python3
"""Per-glyph OCR for OpenOrbis-OS screenshots using the OS's own PS4System fonts.

Usage:
  glyph_ocr.py <image> <x0> <y0> <x1> <y1> [--th 170]   -> decode text in box
  glyph_ocr.py <image> line <y0> <y1> [xmax]            -> auto-find text row and decode
"""
import sys
from PIL import Image, ImageDraw, ImageFont

FONTS = [f"/tmp/openorbis/rootfs/opt/ps4os/shell/assets/PS4System-{w}.otf"
         for w in ["Bold", "Medium", "Roman", ""] ]
FONTS = [f for f in FONTS if f.endswith(".otf")]
CHARS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789()-.,:"


def render_char(ch, fp, h):
    try:
        f = ImageFont.truetype(fp, 64)
    except Exception:
        return None
    img = Image.new("L", (400, 200), 0)
    d = ImageDraw.Draw(img)
    d.text((100, 60), ch, font=f, fill=255)
    bb = img.getbbox()
    if not bb:
        return None
    c = img.crop(bb)
    return c.resize((max(1, round(c.width * h / c.height)), h))


def iou(a, b):
    W = max(a.width, b.width) + 6
    H = max(a.height, b.height) + 6
    A = Image.new("1", (W, H), 0)
    B = Image.new("1", (W, H), 0)
    A.paste(a, ((W - a.width) // 2, (H - a.height) // 2))
    B.paste(b, ((W - b.width) // 2, (H - b.height) // 2))
    pa, pb = A.tobytes(), B.tobytes()
    i = sum(1 for x, y in zip(pa, pb) if x and y)
    u = sum(1 for x, y in zip(pa, pb) if x or y)
    return i / u if u else 0


_TPL = {}


def templates(h):
    key = h
    if key not in _TPL:
        d = {}
        for ch in CHARS:
            best = None
            for fp in FONTS:
                t = render_char(ch, fp, h)
                if t is None:
                    continue
                if best is None or t.width > best.width:
                    best = t  # keep widest rendition per char at this height
            if best is not None:
                d[ch] = best
        _TPL[key] = d
    return _TPL[key]


def decode_box(im, box, th=170):
    crop = im.crop(box).convert("L")
    px = crop.load()
    W, H = crop.size
    cols = [sum(1 for y in range(H) if px[x, y] > th) for x in range(W)]
    # segment glyphs (merge gaps <= 2px)
    glyphs = []
    x = 0
    while x < W:
        if cols[x] > 0:
            x0 = x
            last = x
            while x < W:
                if cols[x] > 0:
                    last = x
                elif x - last > 3:
                    break
                x += 1
            glyphs.append((x0, last + 1))
        else:
            x += 1
    # rows actually containing ink (trim vertically)
    rows = [y for y in range(H) if any(px[x, y] > th for x in range(0, W, 2))]
    out = []
    for (x0, x1) in glyphs:
        gh = rows[-1] - rows[0] + 1 if rows else H
        g = crop.crop((x0, rows[0], x1, rows[-1] + 1)).point(lambda v: 255 if v > th else 0)
        # normalize to same height as templates
        gh = g.height
        tpls = templates(gh)
        best = ("?", 0)
        for ch, t in tpls.items():
            if abs(t.width - g.width) > max(8, g.width * 0.6):
                # width mismatch is strong evidence, but allow i/l
                if ch not in "ilI1.,:;":
                    continue
            s = iou(g, t)
            if s > best[1]:
                best = (ch, s)
        out.append((best[0], round(best[1], 2), x1 - x0))
    return "".join(c for c, s, w in out), glyphs, out


def main():
    path = sys.argv[1]
    im = Image.open(path)
    if sys.argv[2] == "line":
        y0, y1 = int(sys.argv[3]), int(sys.argv[4])
        xmax = int(sys.argv[5]) if len(sys.argv) > 5 else 1200
        g = im.convert("L")
        px = g.load()
        xs = [x for x in range(60, xmax, 2) for y in range(y0, y1) if px[x, y] > 170]
        if not xs:
            print("(no text found)")
            return
        text, glyphs, detail = decode_box(im, (min(xs) - 2, y0 - 4, max(xs) + 2, y1 + 4))
        print(f"TEXT: {text!r}")
        for c, s, w in detail:
            print(f"  {c!r} conf={s} w={w}")
    else:
        box = tuple(int(v) for v in sys.argv[2:6])
        th = int(sys.argv[6]) if len(sys.argv) > 6 else 170
        text, glyphs, detail = decode_box(im, box, th)
        print(f"TEXT: {text!r}")
        for c, s, w in detail:
            print(f"  {c!r} conf={s} w={w}")


if __name__ == "__main__":
    main()
