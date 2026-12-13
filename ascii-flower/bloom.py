#!/usr/bin/env python3
"""
bloom.py - a rose that blooms in your terminal.

    python3 bloom.py                 # bloom once and keep living
    python3 bloom.py --loop          # bloom, wither, bloom again ...
    python3 bloom.py --phrase "love you " --hue 330

Pure Python 3 standard library. Needs a terminal with truecolor (24-bit) ANSI
support (Windows Terminal, iTerm2, GNOME Terminal, VS Code, ...).
Ctrl+C to quit.
"""
import argparse
import math
import os
import random
import shutil
import sys
import time

TAU = math.tau
ASPECT = 2.05          # terminal cells are ~2x taller than wide
SCRAMBLE = "!#$%&*+=?<>/\\|{}[]~^@"


def clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else hi if v > hi else v


def ease_out_back(t):
    t = clamp(t)
    c1 = 1.4
    c3 = c1 + 1
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


def ease_in_out(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    t = clamp(t)
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def hue_shift(c, deg):
    """Rotate an RGB colour around the grey axis (cheap hue shift)."""
    if not deg:
        return c
    a = math.radians(deg)
    cs, sn = math.cos(a), math.sin(a)
    k = 1 / 3
    sq = math.sqrt(k)
    m = [[cs + (1 - cs) * k, k * (1 - cs) - sq * sn, k * (1 - cs) + sq * sn],
         [k * (1 - cs) + sq * sn, cs + k * (1 - cs), k * (1 - cs) - sq * sn],
         [k * (1 - cs) - sq * sn, k * (1 - cs) + sq * sn, cs + k * (1 - cs)]]
    return tuple(clamp(sum(m[i][j] * c[j] for j in range(3)), 0, 255) for i in range(3))


# (petal count, final radius, twist, open delay [s])  - innermost first
LAYERS = [
    (3, 0.13, 0.0, 2.10),
    (4, 0.25, 0.9, 1.75),
    (5, 0.39, 2.1, 1.40),
    (5, 0.53, 0.4, 1.05),
    (6, 0.68, 1.6, 0.70),
    (7, 0.84, 2.7, 0.35),
    (8, 0.99, 0.2, 0.00),
]
OPEN_DUR = 1.9
BLOOM_DONE = LAYERS[0][3] + OPEN_DUR


class Bloom:
    def __init__(self, cols, rows, phrase="let it bloom ", hue=0, seed=7):
        self.cols, self.rows = cols, rows
        self.phrase = phrase if phrase.endswith(" ") else phrase + " "
        self.hue = hue
        self.rng = random.Random(seed)
        self.cx, self.cy = (cols - 1) / 2, (rows - 1) / 2
        self.S = min(cols / 2, rows * ASPECT / 2) * 0.94
        self.born = {}
        # palette (before hue shift)
        P = lambda c: hue_shift(c, hue)
        self.c_deep = P((92, 18, 48))
        self.c_mid = P((196, 78, 136))
        self.c_light = P((255, 182, 214))
        self.c_edge = P((240, 132, 184))
        self.c_gold = (255, 214, 120)
        self.pollen = [(self.rng.uniform(-1.1, 1.1), self.rng.random(), self.rng.uniform(0.05, 0.13),
                        self.rng.random() * TAU) for _ in range(26)]

    # -- geometry -------------------------------------------------------
    def layer_radius(self, k, theta, t, opening):
        n, R, twist, _ = LAYERS[k]
        rot = twist + t * 0.05 * (1 if k % 2 else -1)
        s = ((theta - rot) / TAU * n) % 1.0
        bump = math.sin(math.pi * s) ** 0.55
        breathe = 1 + 0.018 * math.sin(t * 1.7 + k * 1.3)
        bud = 0.035 + 0.012 * k
        r = bud + (R - bud) * opening[k]
        return r * (0.80 + 0.20 * bump) * breathe, s, bump

    def openings(self, t):
        return [ease_out_back((t - d) / OPEN_DUR) for (_, _, _, d) in LAYERS]

    # -- one frame ------------------------------------------------------
    def frame(self, t, wither=0.0):
        """Returns rows x cols list of (char, (r,g,b)) or None for empty cells."""
        cols, rows, S = self.cols, self.rows, self.S
        opening = self.openings(t)
        if wither > 0:
            opening = [o * (1 - ease_in_out(wither * 1.4 - (len(LAYERS) - 1 - k) * 0.06))
                       for k, o in enumerate(opening)]
        out = [[None] * cols for _ in range(rows)]
        cell = 1.0 / S                      # one cell in world units
        rng = self.rng
        alive = clamp((t - BLOOM_DONE) / 1.5)

        for row in range(rows):
            wy = (row - self.cy) * ASPECT / S
            for col in range(cols):
                wx = (col - self.cx) / S
                r = math.hypot(wx, wy)
                if r > 1.08:
                    continue
                theta = math.atan2(wy, wx)
                hit = None
                prev_R = 0.0
                for k in range(len(LAYERS)):
                    Rk, s, bump = self.layer_radius(k, theta, t, opening)
                    if r <= Rk:
                        hit = (k, Rk, s, bump)
                        break
                    prev_R = Rk
                key = (row, col)
                if hit is None:
                    self.born.pop(key, None)
                    continue
                k, Rk, s, bump = hit
                u = clamp((r - prev_R) / max(Rk - prev_R, 1e-6))
                inten = (0.08 + 0.92 * u ** 1.15) * (0.45 + 0.55 * bump)
                if k == 0:
                    inten = 0.35 + 0.5 * u

                # decode / scramble effect for freshly grown cells
                b = self.born.get(key)
                if b is None:
                    self.born[key] = b = t
                age = t - b

                n = LAYERS[k][0]
                arc = min(s, 1 - s) * TAU * r / n      # distance to petal notch
                on_edge = (Rk - r) < cell * 1.15
                on_notch = arc < cell * 0.9 and u > 0.25 and k > 0

                if age < 0.32 and t < BLOOM_DONE + 0.6:
                    ch = rng.choice(SCRAMBLE)
                    col_rgb = mix(self.c_light, (255, 255, 255), 0.6)
                elif on_edge or on_notch:
                    ch = self.edge_char(wx, wy, theta, k, t, opening, radial=on_notch and not on_edge)
                    col_rgb = mix(self.c_edge, (255, 235, 245), 0.25 * u)
                else:
                    ch = self.fill_char(row, col, inten, k)
                    if k == 0:
                        col_rgb = mix(self.c_mid, self.c_gold, 0.65)
                    else:
                        col_rgb = mix(self.c_deep, self.c_mid, inten * 1.5) if inten < 0.66 \
                            else mix(self.c_mid, self.c_light, (inten - 0.66) / 0.34)
                # shimmer
                if alive > 0 and rng.random() < 0.0035 * alive:
                    col_rgb = (255, 255, 255)
                    ch = "*" if ch == " " else ch
                if wither > 0:
                    col_rgb = mix(col_rgb, (60, 40, 55), wither)
                out[row][col] = (ch, col_rgb)

        self.draw_pollen(out, t, alive)
        return out

    def edge_char(self, wx, wy, theta, k, t, opening, radial=False):
        if radial:
            tx, ty = math.cos(theta), math.sin(theta)
        else:
            h = 0.004
            def g(x, y):
                th = math.atan2(y, x)
                return math.hypot(x, y) - self.layer_radius(k, th, t, opening)[0]
            gx = (g(wx + h, wy) - g(wx - h, wy)) / (2 * h)
            gy = (g(wx, wy + h) - g(wx, wy - h)) / (2 * h)
            tx, ty = -gy, gx
        a = math.degrees(math.atan2(-ty, tx)) % 180      # screen-space angle, up = +
        if a < 22 or a > 158:
            return "_" if (wy > 0 and not radial) else "-"
        if a < 68:
            return "/"
        if a < 112:
            return "|"
        return "\\"

    def fill_char(self, row, col, inten, k):
        if k == 0:
            return "X" if inten > 0.6 else "x" if inten > 0.45 else "%"
        if inten < 0.16:
            return " "
        if inten < 0.24:
            return "."
        if inten < 0.32:
            return ":" if (row + col) % 2 else "-"
        if inten < 0.42:
            return "o"
        if inten < 0.70:
            p = self.phrase
            return p[(col + row * 7) % len(p)]
        if inten < 0.86:
            return "X"
        return "%"

    def draw_pollen(self, out, t, alive):
        if alive <= 0:
            return
        for (x0, ph, spd, wob) in self.pollen:
            life = (t * spd + ph) % 1.0
            wx = x0 + 0.05 * math.sin(t * 1.3 + wob)
            wy = 0.95 - life * 2.2
            col = int(round(self.cx + wx * self.S))
            row = int(round(self.cy + wy * self.S / ASPECT))
            if 0 <= row < self.rows and 0 <= col < self.cols and out[row][col] is None:
                f = math.sin(life * math.pi) * alive
                c = mix((0, 0, 0), self.c_light, f)
                out[row][col] = ("*" if f > 0.6 else "." if f < 0.3 else "+", c)


# -- terminal output ------------------------------------------------------
def to_ansi(frame, color=True):
    lines = []
    for row in frame:
        parts = []
        last = None
        for cell in row:
            if cell is None:
                parts.append(" ")
                continue
            ch, (r, g, b) = cell
            if color:
                c = (int(r), int(g), int(b))
                if c != last:
                    parts.append(f"\x1b[38;2;{c[0]};{c[1]};{c[2]}m")
                    last = c
            parts.append(ch)
        lines.append("".join(parts) + "\x1b[0m")
    return "\n".join(lines)


def typed(text, t, start, cps=18):
    n = int(clamp((t - start) * cps, 0, len(text)))
    cursor = "_" if (t * 2) % 1 < 0.5 and n < len(text) + 4 else " "
    return text[:n] + cursor


def main():
    ap = argparse.ArgumentParser(description="A flower that blooms in the terminal.")
    ap.add_argument("--phrase", default="let it bloom ", help="text woven into the petals")
    ap.add_argument("--caption", default="a flower that blooms in the terminal.")
    ap.add_argument("--hue", type=float, default=0, help="hue shift in degrees (e.g. 200 = blue rose)")
    ap.add_argument("--fps", type=float, default=20)
    ap.add_argument("--size", type=int, default=0, help="width in columns (default: fit terminal)")
    ap.add_argument("--loop", action="store_true", help="wither and bloom again forever")
    ap.add_argument("--no-color", action="store_true")
    args = ap.parse_args()

    if os.name == "nt":
        os.system("")  # enable ANSI escape handling on Windows 10+

    term = shutil.get_terminal_size((100, 48))
    cols = args.size or min(term.columns - 1, 110)
    rows = min(term.lines - 3, int(cols / ASPECT) + 1)
    cols = min(cols, int(rows * ASPECT) + 1)
    bloom = Bloom(cols, rows, args.phrase, args.hue)
    pad = " " * max(0, (term.columns - cols) // 2)

    out = sys.stdout
    out.write("\x1b[?25l\x1b[2J")
    t0 = time.perf_counter()
    cycle = 16.0
    try:
        while True:
            frame_start = time.perf_counter()
            t = frame_start - t0
            wither = 0.0
            if args.loop:
                t %= cycle
                if t < 1 / args.fps:
                    bloom.born.clear()
                wither = clamp((t - (cycle - 3.0)) / 2.5)
            frame = bloom.frame(t, wither)
            text = to_ansi(frame, not args.no_color)
            cap = typed(args.caption, t, BLOOM_DONE + 0.3).center(cols)
            buf = "\x1b[H" + "\n".join(pad + ln for ln in text.split("\n"))
            buf += "\n\n" + pad + ("" if args.no_color else "\x1b[38;2;255;190;215m") + cap + "\x1b[0m"
            out.write(buf)
            out.flush()
            time.sleep(max(0.0, 1 / args.fps - (time.perf_counter() - frame_start)))
    except KeyboardInterrupt:
        pass
    finally:
        out.write("\x1b[0m\x1b[?25h\n")


if __name__ == "__main__":
    main()
