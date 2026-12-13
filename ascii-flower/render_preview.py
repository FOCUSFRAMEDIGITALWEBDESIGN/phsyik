#!/usr/bin/env python3
"""Render bloom.py into a glowing GIF / MP4 / PNG preview (needs Pillow + ffmpeg)."""
import os
import subprocess
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

import bloom

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "preview")
FONT = "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Bold.ttf"
COLS, ROWS, FPS, DUR = 100, 49, 24, 12.0
STILLS = {1.2: "01_bud", 2.6: "02_opening", 7.0: "03_bloom"}


def main():
    os.makedirs(OUT, exist_ok=True)
    font = ImageFont.truetype(FONT, 12)
    cw = font.getlength("M")
    lh = round(cw * bloom.ASPECT)
    W, H = int(COLS * cw) + 80, ROWS * lh + 110
    W += W % 2
    H += H % 2
    b = bloom.Bloom(COLS, ROWS)
    cap_font = ImageFont.truetype(FONT, 15)
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
                           "-pix_fmt", "yuv420p", "-crf", "20", os.path.join(OUT, "bloom.mp4")],
                          stdin=subprocess.PIPE)
    n = int(DUR * FPS)
    for i in range(n):
        t = i / FPS
        frame = b.frame(t)
        img = Image.new("RGB", (W, H), (4, 2, 6))
        d = ImageDraw.Draw(img)
        for r, row in enumerate(frame):
            for c, cell in enumerate(row):
                if cell:
                    ch, col = cell
                    d.text((40 + c * cw, 30 + r * lh), ch, font=font, fill=tuple(int(v) for v in col))
        cap = bloom.typed("a flower that blooms in the terminal.", t, bloom.BLOOM_DONE + 0.3)
        d.text((W / 2, H - 45), cap, font=cap_font, fill=(255, 190, 215), anchor="mm")
        # bloom glow
        g1 = img.filter(ImageFilter.GaussianBlur(4))
        g2 = img.filter(ImageFilter.GaussianBlur(14))
        img = ImageChops.add(ImageChops.add(img, g1, scale=1.25), g2, scale=0.9)
        ff.stdin.write(img.tobytes())
        for ts, name in STILLS.items():
            if abs(t - ts) < 0.5 / FPS:
                img.save(os.path.join(OUT, name + ".png"), optimize=True)
    ff.stdin.close()
    ff.wait()
    subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-i", os.path.join(OUT, "bloom.mp4"), "-vf",
                           "fps=12,scale=480:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=64[p];"
                           "[b][p]paletteuse=dither=sierra2_4a", os.path.join(OUT, "bloom.gif")])
    print("\ndone ->", OUT)


if __name__ == "__main__":
    main()
