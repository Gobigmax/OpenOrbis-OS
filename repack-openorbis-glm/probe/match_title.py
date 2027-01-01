#!/usr/bin/env python3
"""Identify which OpenOrbis-OS screen is shown by matching text bands
against candidates rendered with the OS's own fonts."""
import sys
from PIL import Image, ImageDraw, ImageFont

FONTS = [
    "/tmp/openorbis/rootfs/opt/ps4os/shell/assets/PS4System-Bold.otf",
    "/tmp/openorbis/rootfs/opt/ps4os/shell/assets/PS4System-Medium.otf",
    "/tmp/openorbis/rootfs/opt/ps4os/shell/assets/PS4System-Roman.otf",
    "/tmp/openorbis/rootfs/opt/ps4os/shell/assets/PS4Footer-Light.otf",
]

CANDIDATES = [
    "OpenOrbis-OS Installation & Setup",
    "Install OpenOrbis-OS to a Partition (Dual-Boot Safe)",
    "Install OpenOrbis-OS to Whole Drive (Erase SSD / HDD)",
    "Test Now (Use OpenOrbis-OS Without Installing)",
    "Test Now (Continue Live from USB/ISO)",
    "Select Main Hard Drive / SSD (Whole Drive)",
    "Select Target Partition (Dual-Boot Safe)",
    "Welcome Back to PlayStation",
    "Who is using this controller?",
    "Welcome to PlayStation 4",
    "Select Language",
    "Connect to the Internet",
    "Set Up Later",
    "Connect PlayStation Camera",
    "Time Zone",
    "Date and Time",
    "Power Save Settings",
    "Create Your User",
    "System Software License Agreement",
    "Setup Complete",
    "Start Now",
    "Next",
    "Back",
    "Skip",
    "Accept",
]


def find_bands(im, ymax=600):
    g = im.convert("L")
    W, H = g.size
    px = g.load()
    bands = []
    y = 50
    while y < min(H, ymax):
        row = [x for x in range(0, W, 2) if px[x, y] > 185]
        if len(row) > 4:
            y0 = y
            xs = list(row)
            while y < min(H, ymax):
                r2 = [x for x in range(0, W, 2) if px[x, y] > 185]
                if len(r2) <= 1:
                    break
                xs += r2
                y += 1
            bands.append((y0, y, min(xs), max(xs)))
            y += 3
        else:
            y += 1
    return [b for b in bands if (b[3] - b[2]) > 150 and 12 <= (b[1] - b[0]) <= 60]


def band_mask(im, band, pad=2):
    y0, y1, x0, x1 = band
    crop = im.convert("L").crop((max(0, x0 - pad), max(0, y0 - pad), x1 + pad, y1 + pad))
    return crop.point(lambda v: 255 if v > 185 else 0)


def render_candidate(text, fontpath, height):
    f = ImageFont.truetype(fontpath, 64)
    img = Image.new("L", (3000, 250), 0)
    d = ImageDraw.Draw(img)
    d.text((100, 70), text, font=f, fill=255)
    bb = img.getbbox()
    if not bb:
        return None
    crop = img.crop(bb)
    w = max(1, round(crop.width * height / crop.height))
    return crop.resize((w, height))


def iou(a, b):
    W = max(a.width, b.width) + 8
    H = max(a.height, b.height) + 8
    A = Image.new("1", (W, H), 0)
    B = Image.new("1", (W, H), 0)
    A.paste(a, ((W - a.width) // 2, (H - a.height) // 2))
    B.paste(b, ((W - b.width) // 2, (H - b.height) // 2))
    pa, pb = A.tobytes(), B.tobytes()
    inter = sum(1 for x, y in zip(pa, pb) if x and y)
    union = sum(1 for x, y in zip(pa, pb) if x or y)
    return inter / union if union else 0


def identify(path, top=3):
    im = Image.open(path)
    bands = find_bands(im)
    print(f"== {path}")
    for band in bands[:top]:
        y0, y1, x0, x1 = band
        mask = band_mask(im, band)
        results = []
        for cand in CANDIDATES:
            best = 0
            for fp in FONTS:
                try:
                    tmpl = render_candidate(cand, fp, mask.height)
                except Exception:
                    continue
                if tmpl is None:
                    continue
                if abs(tmpl.width - mask.width) > max(70, mask.width * 0.38):
                    continue
                best = max(best, iou(mask, tmpl))
            results.append((best, cand))
        results.sort(reverse=True)
        line = f"  band y{y0}-{y1} x{x0}-{x1}: "
        line += " | ".join(f"{s:.2f} {c}" for s, c in results[:3])
        print(line)


if __name__ == "__main__":
    for p in sys.argv[1:]:
        identify(p)
