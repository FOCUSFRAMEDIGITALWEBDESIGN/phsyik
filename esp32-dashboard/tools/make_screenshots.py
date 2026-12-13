#!/usr/bin/env python3
"""Build the desktop simulator and render screenshots / GIF / MP4 of the UI.

The simulator compiles the *same* lib/nexus_ui sources as the firmware, so the
images are pixel-identical to what the ESP32 draws (RGB565 incl.).

Usage:  python3 tools/make_screenshots.py
"""
import os
import shutil
import subprocess
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "docs")
SHOTS = os.path.join(OUT, "screenshots")
W, H, FPS, DUR, SCENE_MS = 320, 240, 30, 38000, 7000

STILLS = [  # (ms, name)
    (1900, "01_boot"),
    (7100, "02_bitcoin"),
    (13100, "03_markets"),
    (19600, "04_sentiment"),
    (27600, "05_system"),
    (10000, "06_transition"),
    (31500, "07_bloom_opening"),
    (35500, "08_bloom"),
]


def build():
    os.makedirs(os.path.join(ROOT, "build"), exist_ok=True)
    lib = os.path.join(ROOT, "lib", "nexus_ui")
    srcs = [os.path.join(ROOT, "sim", "sim.cpp")] + [
        os.path.join(lib, f) for f in sorted(os.listdir(lib)) if f.endswith(".cpp")]
    exe = os.path.join(ROOT, "build", "sim")
    subprocess.check_call(["g++", "-O2", "-std=c++17", "-I" + lib, *srcs, "-o", exe])
    return exe


def mockup(screen: Image.Image) -> Image.Image:
    s = 2
    scr = screen.resize((W * s, H * s), Image.NEAREST)
    pad, bez = 70, 26
    cw, ch = W * s + 2 * (pad + bez), H * s + 2 * (pad + bez) + 30
    bg = Image.new("RGB", (cw, ch))
    d = ImageDraw.Draw(bg)
    for y in range(ch):  # backdrop gradient
        t = y / ch
        d.line([(0, y), (cw, y)], fill=(int(14 + 10 * t), int(18 + 12 * t), int(30 + 22 * t)))
    # shadow
    sh = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(sh).rounded_rectangle(
        [pad + 6, pad + 22, cw - pad + 6, pad + 22 + H * s + 2 * bez], 28, fill=170)
    sh = sh.filter(ImageFilter.GaussianBlur(22))
    bg.paste((0, 0, 0), (0, 0), sh)
    # bezel
    box = [pad, pad, cw - pad, pad + H * s + 2 * bez]
    d.rounded_rectangle(box, 26, fill=(22, 24, 30), outline=(58, 62, 74), width=2)
    d.rounded_rectangle([box[0] + 6, box[1] + 6, box[2] - 6, box[3] - 6], 22, outline=(34, 37, 46), width=1)
    bg.paste(scr, (pad + bez, pad + bez))
    # glass reflection
    gl = Image.new("L", scr.size, 0)
    gd = ImageDraw.Draw(gl)
    gd.polygon([(0, 0), (int(W * s * 0.55), 0), (int(W * s * 0.30), H * s), (0, H * s)], fill=10)
    bg.paste((255, 255, 255), (pad + bez, pad + bez), gl)
    try:
        f = ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-Medium.otf", 15)
    except OSError:
        f = ImageFont.load_default()
    label = "NEXUS  ·  ESP32 + ILI9341 320×240  ·  rendered by the firmware UI code"
    d.text((cw / 2, box[3] + 34), label, font=f, fill=(120, 132, 160), anchor="mm")
    return bg


def main():
    exe = build()
    os.makedirs(os.path.join(SHOTS, "raw"), exist_ok=True)
    proc = subprocess.Popen([exe, str(FPS), str(DUR), str(SCENE_MS)], stdout=subprocess.PIPE)
    want = {int(ms * FPS / 1000): name for ms, name in STILLS}
    fs = W * H * 3
    frames = []
    i = 0
    while True:
        buf = proc.stdout.read(fs)
        if len(buf) < fs:
            break
        img = Image.frombytes("RGB", (W, H), buf)
        frames.append(img)
        if i in want:
            img.save(os.path.join(SHOTS, "raw", want[i] + ".png"))
            mockup(img).save(os.path.join(SHOTS, want[i] + ".png"), optimize=True)
        i += 1
    proc.wait()
    print(f"{len(frames)} frames rendered")

    # overview sheet (2x3)
    tiles = [Image.open(os.path.join(SHOTS, "raw", n + ".png")) for _, n in STILLS]
    g = 12
    rows = (len(tiles) + 2) // 3
    sheet = Image.new("RGB", (3 * W * 2 + 4 * g, rows * H * 2 + (rows + 1) * g), (10, 14, 24))
    for k, t in enumerate(tiles):
        sheet.paste(t.resize((W * 2, H * 2), Image.NEAREST),
                    (g + (k % 3) * (W * 2 + g), g + (k // 3) * (H * 2 + g)))
    sheet.save(os.path.join(SHOTS, "overview.png"), optimize=True)

    # MP4 (2x, nearest neighbour)
    if shutil.which("ffmpeg"):
        p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                              "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                              "-vf", "scale=640:480:flags=neighbor", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                              "-crf", "18", os.path.join(OUT, "nexus_demo.mp4")], stdin=subprocess.PIPE)
        for f in frames:
            p.stdin.write(f.tobytes())
        p.stdin.close()
        p.wait()
        # compact GIF (15 fps, native size) via palettegen
        mp4 = os.path.join(OUT, "nexus_demo.mp4")
        subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-i", mp4, "-vf",
                               "fps=15,scale=320:240:flags=area,split[a][b];[a]palettegen=max_colors=160[p];"
                               "[b][p]paletteuse=dither=bayer:bayer_scale=4",
                               os.path.join(OUT, "nexus_demo.gif")])
    print("done ->", OUT)


if __name__ == "__main__":
    main()
