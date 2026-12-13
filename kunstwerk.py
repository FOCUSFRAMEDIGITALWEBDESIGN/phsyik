#!/usr/bin/env python3
"""
kunstwerk.py - Endlose, zufaellige Lilien-Ausstellung im Terminal.

Laeuft von alleine wie ein Video / ein lebendes Bild an der Wand:
jede Szene wird zufaellig gebaut (eine grosse Lilie, ein ganzes Lilienfeld,
eine Reihe, ein Strauss, Blick von oben ...), mit zufaelligen Farben,
Kamerafahrten, Wetter (Sterne, Gluehwuermchen, Bluetenregen) und
Schmetterlingen. Am Ende verwelken die Blumen oder die Szene blendet aus,
dann beginnt die naechste.

Start:    python3 kunstwerk.py         (oder kunstwerk.bat / ./kunstwerk.sh)
Optionen: --seed 42      immer dieselbe Abfolge
          --ohne-titel   keine Szenentitel einblenden
          --spalten 200 --zeilen 60   Groesse erzwingen (z.B. auf dem iPad)
Tasten:   N / Leertaste  naechste Szene     P  Pause     Q  Ende
"""

import argparse
import math
import os
import random
import shutil
import sys
import time

import lilie as L

FADE_IN = 1.5
FADE_OUT = 2.5
WILT = 5.0

THEMES = L.THEME_NAMES

NAMES = {
    "solo": ["Die eine", "Allein im Dunkeln", "Portrait einer Lilie", "Erwachen"],
    "feld": ["Lilienfeld", "Die Wiese", "Ein Feld voller Licht", "Fruehling"],
    "reihe": ["Die Welle", "Nacheinander", "Reihe"],
    "strauss": ["Strauss", "Fuer dich", "Drei Schwestern"],
    "oben": ["Von oben", "Sternblueten", "Mandala"],
}
WEATHER_NAMES = {"sterne": "bei Nacht", "gluehwuermchen": "im Sommer",
                 "bluetenregen": "im Bluetenregen", "klar": "", "alles": "im Traum"}


# ---------------------------------------------------------------- Szenen bauen
def scatter(rng, n, radius, min_dist):
    """Zufaellige Punkte in einem Kreis, die sich nicht zu nah kommen."""
    pts = []
    tries = 0
    while len(pts) < n and tries < 3000:
        tries += 1
        a = rng.uniform(0, 2 * math.pi)
        r = radius * math.sqrt(rng.random())
        p = (r * math.cos(a), r * math.sin(a))
        if all((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 > min_dist ** 2 for q in pts):
            pts.append(p)
    return pts


def make_scene(rng, number):
    kind = rng.choice(["solo", "solo", "feld", "feld", "feld", "reihe", "strauss", "oben"])
    one_color = rng.random() < 0.4
    main = rng.choice(THEMES)

    def color():
        return main if one_color else rng.choice(THEMES)

    sc = {"kind": kind, "number": number, "seed": rng.randrange(1 << 30)}
    plants = []          # (x, z, Groesse, Verzoegerung, Farbe)
    radius = 0.0
    if kind == "solo":
        plants = [(0.0, 0.0, 1.0, 0.0, main)]
        sc["zoom"] = (rng.uniform(1.0, 1.25), rng.uniform(1.25, 1.6))
        sc["pitch"] = rng.uniform(0.25, 0.7)
        sc["ycenter"] = rng.uniform(-0.1, 0.25)
    elif kind == "oben":
        n = rng.choice([1, 1, 3])
        pts = [(0.0, 0.0)] if n == 1 else scatter(rng, n, 1.3, 1.9)
        plants = [(x, z, rng.uniform(0.85, 1.0), rng.uniform(0, 2.5) * (n > 1), color())
                  for x, z in pts]
        radius = 1.3 if n > 1 else 0.0
        sc["zoom"] = (rng.uniform(1.0, 1.2), rng.uniform(1.2, 1.45))
        sc["pitch"] = rng.uniform(1.05, 1.3)
        sc["ycenter"] = 0.0
    elif kind == "strauss":
        pts = scatter(rng, 3, 0.9, 1.0)
        plants = [(x, z, rng.uniform(0.8, 1.0), rng.uniform(0, 2.0), color()) for x, z in pts]
        radius = 1.0
        sc["zoom"] = (rng.uniform(0.95, 1.1), rng.uniform(1.1, 1.35))
        sc["pitch"] = rng.uniform(0.3, 0.7)
        sc["ycenter"] = 0.0
    elif kind == "reihe":
        n = rng.randint(4, 6)
        gap = 1.7
        order = 1 if rng.random() < 0.5 else -1
        plants = [((i - (n - 1) / 2) * gap, rng.uniform(-0.3, 0.3), rng.uniform(0.75, 0.95),
                   (i if order > 0 else n - 1 - i) * 1.1, color()) for i in range(n)]
        radius = (n - 1) / 2 * gap
        sc["zoom"] = (rng.uniform(1.05, 1.2), rng.uniform(1.0, 1.15))
        sc["pitch"] = rng.uniform(0.3, 0.55)
        sc["ycenter"] = -0.1
    else:  # feld
        radius = rng.uniform(2.4, 3.6)
        n = rng.randint(6, 11)
        pts = scatter(rng, n, radius, 1.45)
        pts.sort(key=lambda p: p[0] ** 2 + p[1] ** 2)
        wave = rng.random() < 0.5         # von innen nach aussen aufbluehen?
        plants = []
        for i, (x, z) in enumerate(pts):
            d = math.sqrt(x * x + z * z)
            delay = d * 1.4 if wave else rng.uniform(0, 6)
            plants.append((x, z, rng.uniform(0.55, 1.0), delay, color()))
        sc["zoom"] = (rng.uniform(0.9, 1.0), rng.uniform(1.0, 1.2))
        sc["pitch"] = rng.uniform(0.35, 0.8)
        sc["ycenter"] = -0.75

    sc["plants"] = plants
    sc["radius"] = radius
    sc["yaw0"] = rng.uniform(0, 2 * math.pi)
    if kind == "reihe":                   # Reihe von vorne ansehen
        sc["yaw0"] = rng.choice([0.0, math.pi]) + rng.uniform(-0.25, 0.25)
    spin = 0.03 if kind == "reihe" else rng.uniform(0.05, 0.16)
    sc["spin"] = spin * rng.choice([-1, 1])
    sc["weather"] = rng.choice(["sterne", "gluehwuermchen", "bluetenregen", "klar", "alles"])
    sc["butterflies"] = rng.choice([0, 1, 1, 2, 3])
    sc["wings"] = [rng.choice([((110, 190, 255), (80, 150, 240)),
                               ((255, 190, 80), (240, 140, 40)),
                               ((255, 255, 255), (220, 220, 235)),
                               ((200, 120, 255), (160, 90, 230))])
                   for _ in range(sc["butterflies"])]
    sc["falling"] = rng.random() < 0.7
    sc["wilt"] = rng.random() < 0.65
    last = max(p[3] for p in plants)
    hold = rng.uniform(8, 13)
    sc["length"] = last + L.FULL + hold + (WILT if sc["wilt"] else 0) + FADE_OUT
    words = WEATHER_NAMES[sc["weather"]]
    sc["title"] = ("Nr. %d  -  %s %s" % (number, rng.choice(NAMES[kind]), words)).strip()
    return sc


# ---------------------------------------------------------------- Wetter
def petal_rain(view, t, sc):
    """Bluetenblaetter, die von oben durchs Bild segeln."""
    R = sc["radius"] + 2.0
    every, life = 0.55, 11.0
    now = int(t / every)
    for k in range(max(0, now - int(life / every)), now + 1):
        age = t - k * every
        if age < 0:
            continue
        x0 = (L.rnd(sc["seed"], k, 1) * 2 - 1) * R
        z0 = (L.rnd(sc["seed"], k, 2) * 2 - 1) * R
        fall = 0.35 + 0.15 * L.rnd(sc["seed"], k, 3)
        y = 3.0 - fall * age
        if y < L.GROUND + 0.03:
            continue
        x = x0 + 0.35 * math.sin(age * 1.2 + k) + 0.1 * age
        z = z0 + 0.3 * math.cos(age * 0.9 + k)
        th = L.THEMES[sc["plants"][k % len(sc["plants"])][4]]
        tumble = 1.1 + 0.9 * math.sin(age * 2.0 + k)
        L.blade(view, (x, y, z, 0.0), age * 1.7 + k, 0.3, 0.1,
                lambda u, a=tumble: a + 0.5 * u, 0.4, 0.0, 9, 4,
                L.petal_color(1.0, th), 300 + k)


# ---------------------------------------------------------------- Szene zeichnen
def render_scene(sc, t, cols, rows, color=True, detail=1.0, titles=True):
    length = sc["length"]
    z0, z1 = sc["zoom"]
    zoom = L.lerp(z0, z1, L.smoothstep(t / length)) / (1.0 + 0.4 * sc["radius"])
    yaw = sc["yaw0"] + sc["spin"] * t
    pitch = sc["pitch"] + 0.06 * math.sin(t * 0.15)
    sway = 0.03 * math.sin(t * 1.3)
    view = L.View(cols, rows, yaw, pitch, sway, "", color)
    view.ycenter = sc["ycenter"]
    view.K *= zoom

    n = len(sc["plants"])
    scale = view.K / view.D
    budget = detail * (1.0 if n <= 3 else 0.75 if n <= 6 else 0.6)
    nu = int(L.clamp(scale * 1.3, 30, 110) * budget)
    nv = int(L.clamp(scale * 0.7, 12, 50) * budget)

    wilt_start = length - FADE_OUT - WILT
    wilt = L.smoothstep((t - wilt_start) / WILT) if sc["wilt"] else 0.0

    for i, (px, pz, s, delay, theme) in enumerate(sc["plants"]):
        view.px, view.pz, view.psc = px, pz, s
        tt = max(0.0, t - delay)
        th = L.THEMES[theme]
        L.draw_plant(view, tt, th, max(14, int(nu * s)), max(6, int(nv * s)), True, wilt)
        if sc["falling"] and i < 4 and wilt < 0.5:
            L.falling_petals(view, tt, th)
    # Schmetterlinge kreisen um die ersten Blumen
    for b in range(sc["butterflies"]):
        px, pz, s, delay, _ = sc["plants"][b % n]
        view.px, view.pz, view.psc = px, pz, s
        L.butterfly(view, t - delay - 1.5 * b, phase=b * 2.1, wings=sc["wings"][b])
    view.px, view.pz, view.psc = 0.0, 0.0, 1.0

    first_bloom = min(p[3] for p in sc["plants"])
    night = L.smoothstep((t - first_bloom - L.BUD_TIME) / 4.0) * (1 - 0.5 * wilt)
    w = sc["weather"]
    if w in ("bluetenregen", "alles"):
        petal_rain(view, t, sc)
    if w in ("sterne", "alles"):
        L.stars(view, t, 0.3 + 0.7 * night, warm_ratio=0.1)
    elif w == "gluehwuermchen":
        L.stars(view, t * 1.6, 0.2 + 0.8 * night, warm_ratio=0.9)
    else:
        L.stars(view, t, 0.25 * night)

    view.fade = min(L.smoothstep(t / FADE_IN), L.smoothstep((length - t) / FADE_OUT))

    if titles and 1.0 < t < 7.0:
        a = min(L.smoothstep((t - 1.0) / 1.5), L.smoothstep((7.0 - t) / 1.5))
        view.write(rows - 2, sc["title"], (170 * a, 130 * a, 165 * a))
    return view


# ---------------------------------------------------------------- Hauptprogramm
def main():
    ap = argparse.ArgumentParser(description="Endlose, zufaellige Lilien-Ausstellung.")
    ap.add_argument("--seed", type=int, default=None, help="Zufallszahl fuer feste Abfolge")
    ap.add_argument("--ohne-titel", action="store_true", help="keine Szenentitel")
    ap.add_argument("--fps", type=float, default=20.0)
    ap.add_argument("--no-color", action="store_true")
    ap.add_argument("--spalten", type=int, default=0,
                    help="Breite in Zeichen erzwingen (falls die Groesse falsch erkannt wird)")
    ap.add_argument("--zeilen", type=int, default=0,
                    help="Hoehe in Zeilen erzwingen")
    args = ap.parse_args()

    if os.name == "nt":
        os.system("")
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    rng = random.Random(args.seed)
    number = 1
    sc = make_scene(rng, number)
    t = 0.0
    paused = False
    out = sys.stdout
    keys = L.Keys()
    out.write("\x1b[?1049h\x1b[?25l\x1b[2J")
    last = time.time()
    size = None
    try:
        while True:
            now = time.time()
            dt = min(0.2, now - last)
            last = now
            skip = False
            for k in keys.read():
                if k in ("q", "Q", "\x1b"):
                    raise KeyboardInterrupt
                if k in ("n", "N", " "):
                    skip = True
                if k in ("p", "P"):
                    paused = not paused
            if not paused:
                t += dt
            if t > sc["length"] or skip:
                number += 1
                sc = make_scene(rng, number)
                t = 0.0
            cols, rows = shutil.get_terminal_size((100, 42))
            cols = args.spalten or cols
            rows = args.zeilen or rows
            if (cols, rows) != size:          # Groesse geaendert -> Bildschirm leeren
                out.write("\x1b[2J")
                size = (cols, rows)
            view = render_scene(sc, t, cols, rows, not args.no_color,
                                titles=not args.ohne_titel)
            out.write("\x1b[H" + view.frame())
            out.flush()
            time.sleep(max(0.0, 1.0 / args.fps - (time.time() - now)))
    except KeyboardInterrupt:
        pass
    finally:
        keys.close()
        out.write("\x1b[0m\x1b[?25h\x1b[?1049l")
        out.flush()


if __name__ == "__main__":
    main()
