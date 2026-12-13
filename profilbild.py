#!/usr/bin/env python3
"""
profilbild.py - Erzeugt ein quadratisches Profilbild der ASCII-Lilie (PNG).

Start:    python3 profilbild.py
Optionen: --size 1080   Bildgroesse in Pixeln
          --out lilie-profilbild.png
          --text lilie  Bluete aus Woertern statt Zeichen
Braucht:  pip install pillow
"""
import argparse
import os
import re

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops

import lilie

FONTS = [
    "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
    "C:/Windows/Fonts/consolab.ttf",
    "/System/Library/Fonts/Menlo.ttc",
]


def load_font(px):
    for f in FONTS:
        if os.path.exists(f):
            return ImageFont.truetype(f, px)
    return ImageFont.load_default()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--size", type=int, default=1080)
    ap.add_argument("--out", default="lilie-profilbild.png")
    ap.add_argument("--text", default="")
    ap.add_argument("--farbe", default="rosa", choices=lilie.THEME_NAMES)
    ap.add_argument("--rows", type=int, default=90, help="Detailgrad (Zeilen)")
    args = ap.parse_args()

    rows = args.rows
    cols = rows * 2                       # Zeichen sind etwa doppelt so hoch wie breit
    cam = {"yaw": 0.55, "pitch": 0.9, "ycenter": 0.25, "zoom": 1.2, "detail": 3.0, "leaves": False}
    frame = lilie.render(14.0, cols, rows, args.text, True, "", cam=cam,
                         opts={"theme": args.farbe, "extras": False})

    S = args.size * 2                     # erst doppelt so gross, dann verkleinern (glatter)
    cell_h = S / rows
    cell_w = S / cols
    font = load_font(int(cell_h * 0.95))
    img = Image.new("RGB", (S, S), (0, 0, 0))
    d = ImageDraw.Draw(img)

    for r, line in enumerate(frame.split("\n")[:rows]):
        rgb = (255, 255, 255)
        c = 0
        for tok in re.split(r"(\x1b\[[0-9;]*m)", line):
            m = re.match(r"\x1b\[38;2;(\d+);(\d+);(\d+)m", tok)
            if m:
                rgb = tuple(int(x) for x in m.groups())
                continue
            if tok.startswith("\x1b"):
                continue
            for ch in tok:
                if ch != " ":
                    # etwas heller als im Terminal, damit es leuchtet
                    col = tuple(min(255, int(v * 1.12 + 8)) for v in rgb)
                    d.text((c * cell_w + cell_w / 2, r * cell_h + cell_h / 2), ch,
                           fill=col, font=font, anchor="mm")
                c += 1

    # Glow wie im Video: unscharfe Kopien drueberlegen
    glow1 = img.filter(ImageFilter.GaussianBlur(S / 160))
    glow2 = img.filter(ImageFilter.GaussianBlur(S / 45))
    glow = Image.blend(glow1, glow2, 0.45).point(lambda v: int(v * 1.3))
    out = ImageChops.add(img, glow)

    # sanfte dunkle Vignette am Rand (sieht im runden Profilbild-Ausschnitt gut aus)
    vig = Image.radial_gradient("L").resize((S, S))
    vig = vig.point(lambda v: 255 - max(0, v - 150) * 2)
    out = Image.composite(out, Image.new("RGB", (S, S)), vig)

    out = out.resize((args.size, args.size), Image.LANCZOS)
    out.save(args.out)
    print("gespeichert:", args.out)


if __name__ == "__main__":
    main()
