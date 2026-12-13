#!/usr/bin/env python3
"""
video.py - Macht aus dem Lilien-Kunstwerk ein MP4-Video (mit Glow).

Das Video kann man auf jedem Fernseher / Bilderrahmen / Monitor in
Dauerschleife abspielen - wie ein lebendes Bild an der Wand.
Anfang und Ende sind schwarz, dadurch laeuft die Schleife nahtlos.

Start:    python3 video.py                       (2 Minuten, Full HD)
Optionen: --dauer 300          Laenge in Sekunden
          --seed 7             andere Zufalls-Abfolge
          --hochkant           1080x1920 (z.B. fuer TikTok / Handy)
          --breite / --hoehe   eigene Aufloesung
          --out datei.mp4
Braucht:  pip install pillow   und   ffmpeg
"""
import argparse
import multiprocessing as mp
import os
import random
import shutil
import subprocess
import sys
import time

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

import kunstwerk as K
import lilie as L

FONTS = [
    "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
    "C:/Windows/Fonts/consolab.ttf",
    "/System/Library/Fonts/Menlo.ttc",
    "/Library/Fonts/Courier New Bold.ttf",
]

_cfg = {}


def build_timeline(seed, dauer):
    rng = random.Random(seed)
    scenes, start, n = [], 0.0, 1
    while start < dauer:
        sc = K.make_scene(rng, n)
        scenes.append((start, sc))
        start += sc["length"]
        n += 1
    return scenes, start


def init_worker(cfg):
    _cfg.update(cfg)
    W, H, rows, cols = cfg["W"], cfg["H"], cfg["rows"], cfg["cols"]
    cw, ch = W / cols, H / rows
    font = None
    size = int(min(ch * 0.95, cw / 0.6))
    for f in FONTS:
        if os.path.exists(f):
            font = ImageFont.truetype(f, size)
            break
    if font is None:
        font = ImageFont.load_default()
    _cfg["cw"], _cfg["ch"] = cw, ch
    _cfg["glyphs"] = {}
    _cfg["font"] = font
    _cfg["scenes"], _ = build_timeline(cfg["seed"], cfg["dauer"])


def glyph(c):
    g = _cfg["glyphs"].get(c)
    if g is None:
        w, h = int(_cfg["cw"] + 2), int(_cfg["ch"] + 2)
        g = Image.new("L", (w, h), 0)
        ImageDraw.Draw(g).text((w / 2, h / 2), c, fill=255, font=_cfg["font"], anchor="mm")
        _cfg["glyphs"][c] = g
    return g


def render_frame(i):
    cfg = _cfg
    T = i / cfg["fps"]
    start, sc = cfg["scenes"][0]
    for s0, s in cfg["scenes"]:
        if s0 <= T:
            start, sc = s0, s
    t = T - start
    view = K.render_scene(sc, t, cfg["cols"], cfg["rows"], True, detail=1.4,
                          titles=cfg["titles"])
    W, H = cfg["W"], cfg["H"]
    cw, ch = cfg["cw"], cfg["ch"]
    img = Image.new("RGB", (W, H), (0, 0, 0))
    f = view.fade
    for idx, c in enumerate(view.chars):
        if c == " ":
            continue
        rgb = view.cols_rgb[idx]
        if rgb is None:
            continue
        col = (min(255, int(rgb[0] * f * 1.1 + 6)), min(255, int(rgb[1] * f * 1.1 + 6)),
               min(255, int(rgb[2] * f * 1.1 + 6)))
        if col[0] + col[1] + col[2] < 20:
            continue
        r, k = divmod(idx, view.cols)
        img.paste(col, (int(k * cw - 1), int(r * ch - 1)), glyph(c))
    # Glow (wie im TikTok-Video): unscharfe, verkleinerte Kopien drueberlegen
    g1 = img.resize((W // 4, H // 4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(2.5))
    g2 = img.resize((W // 10, H // 10), Image.BILINEAR).filter(ImageFilter.GaussianBlur(2.5))
    g1 = g1.resize((W, H), Image.BILINEAR)
    g2 = g2.resize((W, H), Image.BILINEAR).point(lambda v: min(255, int(v * 1.6)))
    out = ImageChops.add(img, ImageChops.add(g1, g2))
    return out.tobytes()


def main():
    ap = argparse.ArgumentParser(description="Lilien-Kunstwerk als MP4-Video.")
    ap.add_argument("--dauer", type=float, default=120.0, help="Laenge in Sekunden")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--breite", type=int, default=1920)
    ap.add_argument("--hoehe", type=int, default=1080)
    ap.add_argument("--hochkant", action="store_true", help="1080x1920 Hochformat")
    ap.add_argument("--zeilen", type=int, default=0, help="Detailgrad (Textzeilen)")
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--ohne-titel", action="store_true")
    ap.add_argument("--out", default="lilien-kunstwerk.mp4")
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 2)
    args = ap.parse_args()

    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg fehlt. Installieren: https://ffmpeg.org/download.html")

    W, H = (1080, 1920) if args.hochkant else (args.breite, args.hoehe)
    rows = args.zeilen or (128 if args.hochkant else 72)
    cols = int(round(rows * 2 * W / H))
    _, total = build_timeline(args.seed, args.dauer)
    # bis zum Ende der letzten Szene rendern -> endet schwarz, nahtlose Schleife
    frames = int(total * args.fps)
    cfg = {"W": W, "H": H, "rows": rows, "cols": cols, "fps": args.fps,
           "seed": args.seed, "dauer": args.dauer, "titles": not args.ohne_titel}

    print("Rendere %d Bilder (%.0f s, %dx%d) mit %d Prozessen ..." %
          (frames, total, W, H, args.jobs))
    ff = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", "%dx%d" % (W, H), "-r", str(args.fps), "-i", "-",
         "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
         "-movflags", "+faststart", args.out],
        stdin=subprocess.PIPE)
    t0 = time.time()
    with mp.Pool(args.jobs, initializer=init_worker, initargs=(cfg,)) as pool:
        for n, data in enumerate(pool.imap(render_frame, range(frames), chunksize=4), 1):
            ff.stdin.write(data)
            if n % args.fps == 0 or n == frames:
                el = time.time() - t0
                print("\r  %5.1f%%  noch ca. %3.0f s " %
                      (100 * n / frames, el / n * (frames - n)), end="", flush=True)
    ff.stdin.close()
    ff.wait()
    print("\nFertig:", args.out)


if __name__ == "__main__":
    main()
