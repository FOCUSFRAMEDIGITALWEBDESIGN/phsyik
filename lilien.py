#!/usr/bin/env python3
"""
kunstwerk.py - Endlose, zufaellige Lilien-Ausstellung im Terminal.

Laeuft von alleine wie ein Video / ein lebendes Bild an der Wand:
jede Szene wird zufaellig gebaut (eine grosse Lilie, ein ganzes Lilienfeld,
eine Reihe, ein Strauss, Blick von oben ...), mit zufaelligen Farben,
Kamerafahrten, Wetter (Sterne, Gluehwuermchen, Bluetenregen) und
Schmetterlingen. Am Ende verwelken die Blumen oder die Szene blendet aus,
dann beginnt die naechste.

Start:    python3 lilien.py   (alles in einer Datei, z.B. fuer iPad / a-Shell)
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

import types

# ---- eingebautes Lilien-Modell (lilie.py), damit nur diese eine Datei noetig ist
_LILIE = r'''#!/usr/bin/env python3
"""
lilie.py - Eine ASCII-Lilie, die im Terminal aufbluet.

Die Bluete ist ein echtes 3D-Modell (6 Bluetenblaetter, Staubblaetter,
Stempel, Stiel, Blaetter), das pro Frame mit Z-Buffer und Licht in
ASCII-Zeichen gerendert wird. Erst sieht man eine geschlossene Knospe,
dann oeffnen sich die Blaetter und rollen sich zurueck wie bei einer
echten Lilie.

Start:      python3 lilie.py          (oder start.bat / ./start.sh)
Optionen:   --loop                  immer wieder von vorne aufbluehen
            --farbe orange          rosa, weiss, orange, gelb, lila, rot
            --wiese                 eine ganze Lilienwiese
            --nachricht "Fuer dich" Text, der nach dem Aufbluehen erscheint
            --text "lilie"          Flaechen mit einem Wort fuellen statt mit Zeichen
            --speed 1.5             schneller/langsamer
            --ohne-extras           ohne Schmetterling, Sterne und fallende Blaetter
            --no-color              ohne Farben

Tasten:     Pfeile links/rechts  drehen      Pfeile hoch/runter  kippen
            + / -                zoomen      Leertaste           neu aufbluehen
            F  Farbe wechseln    W  Wiese an/aus    P  Pause    H  Hilfe    Q  Ende
"""

import argparse
import math
import os
import shutil
import sys
import time

RAMP = ".,:;-=+*#%@"           # dunkel -> hell
LIGHT = (-0.45, 0.65, -0.62)    # Lichtrichtung (Kamera-Koordinaten)
_ll = math.sqrt(sum(c * c for c in LIGHT))
LIGHT = tuple(c / _ll for c in LIGHT)

BUD_TIME = 2.5      # Sekunden als Knospe
BLOOM_TIME = 7.0    # Dauer des Aufbluehens
CYCLE = 24.0        # Laenge eines Durchlaufs bei --loop
GROUND = -1.7       # y-Position des Stielendes


# ---------------------------------------------------------------- Helfer
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def smoothstep(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def lerp(a, b, t):
    return a + (b - a) * t


def mix(c1, c2, t):
    return (lerp(c1[0], c2[0], t), lerp(c1[1], c2[1], t), lerp(c1[2], c2[2], t))


def rnd(*keys):
    """Deterministischer Hash -> [0, 1)  (fuer stabile Punkte auf den Blaettern)."""
    x = 2166136261
    for k in keys:
        x = ((x ^ (k & 0xFFFFFFFF)) * 16777619) & 0xFFFFFFFF
    x ^= x >> 13
    x = (x * 1274126177) & 0xFFFFFFFF
    x ^= x >> 16
    return x / 4294967296.0


# ---------------------------------------------------------------- Kamera + Leinwand
class View:
    def __init__(self, cols, rows, yaw, pitch, sway, text, color):
        self.cols, self.rows = cols, rows
        self.cyw, self.syw = math.cos(yaw), math.sin(yaw)
        self.cp, self.sp = math.cos(pitch), math.sin(pitch)
        self.cs, self.ss = math.cos(sway), math.sin(sway)
        self.D = 6.0
        self.ycenter = -0.15
        # Weltbereich ca. x: +-1.6, y: -1.7..1.4 ; Zeichen sind ~2x so hoch wie breit
        self.K = self.D * min(cols * 0.96 / 6.4, rows * 0.96 / 3.2)
        self.zbuf = [0.0] * (cols * rows)
        self.chars = [" "] * (cols * rows)
        self.cols_rgb = [None] * (cols * rows)
        self.text = text
        self.color = color
        self.px, self.pz, self.psc = 0.0, 0.0, 1.0   # Position/Groesse der aktuellen Pflanze
        self.fade = 1.0                               # Helligkeit (Ein-/Ausblenden)

    def rot(self, x, y, z):
        """Rotation (ohne Verschiebung) Welt -> Kamera, auch fuer Normalen."""
        x, y = x * self.cs - y * self.ss, x * self.ss + y * self.cs
        x, z = x * self.cyw + z * self.syw, -x * self.syw + z * self.cyw
        y, z = y * self.cp + z * self.sp, -y * self.sp + z * self.cp
        return x, y, z

    def point(self, x, y, z):
        x = x * self.psc + self.px
        z = z * self.psc + self.pz
        y = (y - GROUND) * self.psc      # Wiegen um den Boden als Drehpunkt
        x, y = x * self.cs - y * self.ss, x * self.ss + y * self.cs
        y += GROUND
        x, z = x * self.cyw + z * self.syw, -x * self.syw + z * self.cyw
        y, z = y * self.cp + z * self.sp, -y * self.sp + z * self.cp
        return x, y - self.ycenter, z

    def plot(self, x, y, z, inten, rgb):
        depth = z + self.D
        if depth <= 0.1:
            return
        inv = 1.0 / depth
        sx = int(self.cols * 0.5 + 2.0 * self.K * x * inv + 0.5)
        sy = int(self.rows * 0.5 - self.K * y * inv + 0.5)
        if 0 <= sx < self.cols and 0 <= sy < self.rows:
            i = sy * self.cols + sx
            if inv > self.zbuf[i]:
                self.zbuf[i] = inv
                inten = clamp(inten)
                if self.text:
                    self.chars[i] = self.text[(sx + sy * 3) % len(self.text)]
                else:
                    self.chars[i] = RAMP[int(inten * (len(RAMP) - 1) + 0.5)]
                k = 0.28 + 0.85 * inten
                self.cols_rgb[i] = (min(255, int(rgb[0] * k)),
                                    min(255, int(rgb[1] * k)),
                                    min(255, int(rgb[2] * k)))

    def project(self, x, y, z):
        """Kamera-Koordinaten -> (Spalte, Zeile, 1/Tiefe)."""
        inv = 1.0 / max(0.1, z + self.D)
        return (int(self.cols * 0.5 + 2.0 * self.K * x * inv + 0.5),
                int(self.rows * 0.5 - self.K * y * inv + 0.5), inv)

    def put(self, sx, sy, ch, rgb, inv=None, only_empty=False):
        """Ein Zeichen direkt auf den Bildschirm setzen (Sprites, Text)."""
        if 0 <= sx < self.cols and 0 <= sy < self.rows:
            i = sy * self.cols + sx
            if only_empty and self.chars[i] != " ":
                return
            if inv is not None:
                if inv < self.zbuf[i]:
                    return
                self.zbuf[i] = inv
            self.chars[i] = ch
            self.cols_rgb[i] = tuple(int(clamp(c, 0, 255)) for c in rgb)

    def write(self, sy, text, rgb):
        """Text zentriert in Zeile sy schreiben."""
        x0 = (self.cols - len(text)) // 2
        for k, ch in enumerate(text):
            if ch != " ":
                self.put(x0 + k, sy, ch, rgb)

    def shade(self, nx, ny, nz):
        """Licht fuer eine (Kamera-)Normale. Gibt (Helligkeit, Rueckseite?) zurueck."""
        back = False
        if nz > 0:                       # zeigt von der Kamera weg -> andere Seite
            nx, ny, nz = -nx, -ny, -nz
            back = True
        d = nx * LIGHT[0] + ny * LIGHT[1] + nz * LIGHT[2]
        diff = d if d > 0 else 0.0
        spec = diff ** 12 * 0.35
        half = 0.5 + 0.5 * d                 # weiches Licht, damit nichts absaeuft
        return 0.18 + 0.55 * half * half + 0.35 * diff + spec, back

    def frame(self, caption=""):
        out = []
        reset = "\x1b[0m" if self.color else ""
        for r in range(self.rows):
            line = []
            last = None
            base = r * self.cols
            for c in range(self.cols):
                ch = self.chars[base + c]
                if self.color:
                    rgb = self.cols_rgb[base + c]
                    if rgb is not None:
                        if self.fade < 1.0:
                            rgb = (int(rgb[0] * self.fade), int(rgb[1] * self.fade),
                                   int(rgb[2] * self.fade))
                        q = (rgb[0] & 0xF8, rgb[1] & 0xF8, rgb[2] & 0xF8)
                        if q != last:
                            line.append("\x1b[38;2;%d;%d;%dm" % q)
                            last = q
                line.append(ch)
            line.append(reset)
            out.append("".join(line))
        if caption:
            caption = caption[: self.cols]
            pad = max(0, (self.cols - len(caption)) // 2)
            cap = " " * pad + caption
            cap = cap[: self.cols].ljust(self.cols)
            out.append(("\x1b[38;2;150;110;140m" + cap + reset) if self.color else cap)
        return "\n".join(out)


# ---------------------------------------------------------------- Geometrie
def blade(view, origin, phi, length, width, alpha_fn, cup, wave, nu, nv,
          color_fn, seed):
    """Zeichnet ein gebogenes Blatt (Bluetenblatt oder Laubblatt).

    Die Mittellinie liegt in der Ebene (radial, oben) unter dem Winkel phi.
    alpha_fn(u) = Neigung gegen die Senkrechte an der Stelle u (0=Basis, 1=Spitze).
    """
    ox, oy, oz, r0 = origin
    R = (math.cos(phi), math.sin(phi))   # radial (x, z)
    S = (-math.sin(phi), math.cos(phi))  # seitlich (x, z)
    ds = length / nu

    # Mittellinie integrieren
    cr, cy = r0, 0.0
    center = []
    for i in range(nu + 1):
        u = i / nu
        a = alpha_fn(u)
        center.append((cr, cy, a))
        cr += math.sin(a) * ds
        cy += math.cos(a) * ds

    # Gitter der Oberflaechenpunkte
    grid = []
    for i in range(nu + 1):
        u = i / nu
        r, y, a = center[i]
        w = width * (math.sin(math.pi * u ** 0.72) ** 0.85 * (1 - u ** 8) + 0.12 * (1 - u))
        inr, iny = -math.cos(a), math.sin(a)   # Innenseite der Mittellinie
        row = []
        for j in range(nv + 1):
            v = j / nv * 2 - 1
            off = cup * w * v * v + wave * math.sin(u * 23 + v * 3) * abs(v) ** 3
            rr = r + off * inr
            yy = y + off * iny
            side = v * w
            row.append((ox + rr * R[0] + side * S[0],
                        oy + yy,
                        oz + rr * R[1] + side * S[1]))
        grid.append(row)

    for i in range(nu + 1):
        u = i / nu
        i0, i1 = max(0, i - 1), min(nu, i + 1)
        for j in range(nv + 1):
            v = j / nv * 2 - 1
            j0, j1 = max(0, j - 1), min(nv, j + 1)
            p = grid[i][j]
            a, b = grid[i1][j], grid[i0][j]
            du = (a[0] - b[0], a[1] - b[1], a[2] - b[2])
            a, b = grid[i][j1], grid[i][j0]
            dv = (a[0] - b[0], a[1] - b[1], a[2] - b[2])
            # Normale zeigt zur Innenseite des Blattes
            nx = dv[1] * du[2] - dv[2] * du[1]
            ny = dv[2] * du[0] - dv[0] * du[2]
            nz = dv[0] * du[1] - dv[1] * du[0]
            nl = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            nx, ny, nz = view.rot(nx / nl, ny / nl, nz / nl)
            inten, back = view.shade(nx, ny, nz)
            x, y, z = view.point(*p)
            view.plot(x, y, z, inten, color_fn(u, v, back, i, j, seed))


def tube(view, path, radius, rgb, rings=10):
    """Duenne Roehre entlang eines Pfades (Stiel, Staubfaeden)."""
    for k in range(len(path) - 1):
        p, q = path[k], path[k + 1]
        steps = 3
        for s in range(steps):
            t = s / steps
            cx, cy, cz = lerp(p[0], q[0], t), lerp(p[1], q[1], t), lerp(p[2], q[2], t)
            for m in range(rings):
                ang = 2 * math.pi * m / rings
                nx, nz = math.cos(ang), math.sin(ang)
                x, y, z = view.point(cx + nx * radius, cy, cz + nz * radius)
                rnx, rny, rnz = view.rot(nx, 0.0, nz)
                inten, _ = view.shade(rnx, rny, rnz)
                view.plot(x, y, z, inten, rgb)


def blob(view, c, r, rgb, n=7):
    """Kleine Kugel (Staubbeutel, Narbe)."""
    for i in range(n + 1):
        th = math.pi * i / n
        for j in range(2 * n):
            ph = math.pi * j / n
            nx = math.sin(th) * math.cos(ph)
            ny = math.cos(th)
            nz = math.sin(th) * math.sin(ph)
            x, y, z = view.point(c[0] + nx * r, c[1] + ny * r * 0.8, c[2] + nz * r)
            rnx, rny, rnz = view.rot(nx, ny, nz)
            inten, _ = view.shade(rnx, rny, rnz)
            view.plot(x, y, z, inten, rgb)


def curve(r0, phi, length, alpha_fn, n=24, y0=0.0):
    pts = []
    r, y = r0, y0
    ds = length / n
    for i in range(n + 1):
        pts.append((r * math.cos(phi), y, r * math.sin(phi)))
        a = alpha_fn(i / n)
        r += math.sin(a) * ds
        y += math.cos(a) * ds
    return pts


# ---------------------------------------------------------------- Farben
THROAT = (200, 235, 120)
BUD_GREEN = (150, 200, 110)
LEAF = (70, 170, 80)
STEM = (90, 180, 85)

# Farbthemen: Mitte, Rand, Aussenseite, Sprenkel (None = keine)
THEMES = {
    "rosa":   {"deep": (235, 55, 135), "edge": (255, 215, 235), "back": (245, 175, 205),
               "spot": (140, 15, 70)},
    "weiss":  {"deep": (255, 240, 205), "edge": (255, 255, 255), "back": (225, 230, 225),
               "spot": None},
    "orange": {"deep": (255, 105, 20), "edge": (255, 175, 70), "back": (240, 140, 60),
               "spot": (70, 20, 10)},
    "gelb":   {"deep": (255, 195, 30), "edge": (255, 240, 150), "back": (240, 210, 110),
               "spot": (170, 90, 20)},
    "lila":   {"deep": (165, 60, 225), "edge": (235, 205, 255), "back": (200, 160, 235),
               "spot": (80, 10, 110)},
    "rot":    {"deep": (215, 20, 40), "edge": (255, 120, 120), "back": (220, 90, 100),
               "spot": (90, 0, 20)},
}
THEME_NAMES = list(THEMES)


def petal_color(bloom, th):
    def fn(u, v, back, i, j, seed):
        if back:
            c = mix(th["back"], th["edge"], abs(v) ** 1.5)
        else:
            c = mix(th["deep"], th["edge"], clamp(abs(v) ** 1.3 + max(0, u - 0.75) * 1.2))
            # Lilien-Sprenkel auf der Innenseite
            if (th["spot"] and 0.12 < u < 0.6 and abs(v) < 0.6
                    and rnd(seed, i, j) < 0.07 * bloom):
                c = th["spot"]
        if u < 0.2:                                    # gruener Schlund
            c = mix(THROAT, c, u / 0.2)
        return mix(BUD_GREEN, c, clamp(0.25 + bloom * 0.9))
    return fn


def leaf_color(u, v, back, i, j, seed):
    c = mix(LEAF, (150, 220, 120), abs(v) * 0.4 + u * 0.2)
    return mix(c, (60, 140, 70), 0.3) if back else c


WILT_BROWN = (125, 90, 55)


def wilted(fn, wilt):
    """Farbfunktion, die mit dem Verwelken braun und blass wird."""
    if wilt <= 0:
        return fn
    return lambda *a: mix(fn(*a), WILT_BROWN, wilt * 0.75)


def bloom_at(t):
    return 0.0 if t < BUD_TIME else smoothstep((t - BUD_TIME) / BLOOM_TIME)


# ---------------------------------------------------------------- Pflanze
def draw_plant(view, t, th, nu, nv, leaves=True, wilt=0.0):
    """wilt: 0 = frisch, 1 = verwelkt (Blaetter haengen, Farbe wird braun)."""
    bloom = bloom_at(t)
    breathe = math.sin(t * 1.1) * 0.04 * bloom

    # Stiel + Laubblaetter
    stem = [(0.04 * math.sin(s * 2.0), -s, 0.0) for s in [k * 0.1 for k in range(18)]]
    stem.insert(0, (0.0, 0.05, 0.0))
    tube(view, stem, 0.045, STEM, rings=12)
    blob(view, (0.0, -0.05, 0.0), 0.085, (120, 190, 90), n=8)   # Fruchtknoten

    if leaves:
        for k, (y0, phi, ln) in enumerate([(-0.7, 0.6, 0.8), (-1.0, 3.6, 0.9),
                                           (-1.3, 2.1, 0.75)]):
            blade(view, (0.0, y0, 0.0, 0.04), phi, ln, 0.1,
                  lambda u: 0.45 + 1.1 * u ** 1.5, 0.35, 0.0,
                  max(18, nu // 3), max(6, nv // 3), wilted(leaf_color, wilt * 0.6), 100 + k)

    # Staubblaetter + Stempel (wachsen mit dem Aufbluehen heraus)
    flen = lerp(0.55, 0.85, bloom)
    for k in range(6):
        phi = math.pi / 6 + k * math.pi / 3
        spread = lerp(0.05, 0.3, bloom) + 0.03 * math.sin(k * 2.3) + 0.9 * wilt
        pts = curve(0.02, phi, flen, lambda u, s=spread: s + 0.3 * u * bloom, n=20)
        tube(view, pts, 0.011, (215, 235, 195), rings=6)
        blob(view, pts[-1], 0.045, (190, 80, 30), n=5)
    pts = curve(0.0, 0.3, lerp(0.6, 0.85, bloom), lambda u: 0.06 + 0.18 * u * bloom, n=20)
    tube(view, pts, 0.018, (190, 225, 150), rings=7)
    blob(view, pts[-1], 0.045, (160, 210, 110), n=6)

    # Bluetenblaetter: 3 aeussere, 3 innere (die inneren oeffnen etwas spaeter)
    col = wilted(petal_color(bloom, th), wilt)
    for k in range(6):
        inner = k % 2 == 1
        phi = k * math.pi / 3 + (0.0 if inner else 0.05)
        b = smoothstep((bloom - 0.08) / 0.92) if inner else smoothstep(bloom / 0.92)
        jitter = 0.05 * math.sin(k * 1.7)

        if inner:
            open_a = lambda u: 0.42 + 1.25 * u ** 1.8
        else:
            open_a = lambda u: 0.52 + 1.45 * u ** 1.8
        bud_a = lambda u: 0.52 - 1.12 * u

        def alpha(u, b=b, open_a=open_a, bud_a=bud_a, j=jitter):
            return lerp(bud_a(u), open_a(u) + j + breathe * u, b) + wilt * (0.5 + 1.3 * u)

        length = (1.32 if inner else 1.25) * lerp(0.82, 1.0, b) * (1 - 0.2 * wilt)
        width = (0.36 if inner else 0.3) * lerp(0.62, 1.0, b)
        cup = lerp(0.9, 0.3, b)
        wave = (0.035 if inner else 0.02) * b
        blade(view, (0.0, 0.0, 0.0, 0.05), phi, length, width, alpha, cup, wave,
              nu, nv, col, k)
    return bloom


# ---------------------------------------------------------------- Extras
FULL = BUD_TIME + BLOOM_TIME          # ab hier ist die Bluete ganz offen


def pollen(view, t, bloom):
    if bloom < 0.85:
        return
    fade = (bloom - 0.85) / 0.15
    for k in range(10):
        ph = rnd(k, 7) * 6.283 + t * (0.2 + rnd(k, 3) * 0.3)
        rr = 0.6 + rnd(k, 1) * 1.1
        yy = 0.2 + ((rnd(k, 9) + t * 0.05 * (1 + rnd(k, 2))) % 1.0) * 1.4
        x, y, z = view.point(rr * math.cos(ph), yy, rr * math.sin(ph))
        view.plot(x, y, z, 0.0, (255 * fade, 200 * fade, 160 * fade))


def falling_petals(view, t, th):
    """Nach dem Aufbluehen loesen sich ab und zu Bluetenblaetter und segeln herab."""
    start, every, life = FULL + 1.5, 2.6, 9.0
    if t < start:
        return
    now = int((t - start) / every)
    col = petal_color(1.0, th)
    for k in range(max(0, now - 4), now + 1):
        age = t - (start + k * every)
        if age < 0 or age > life:
            continue
        ph0 = rnd(k, 11) * 2 * math.pi
        r0 = 0.9 + 0.35 * rnd(k, 12)
        fall = 0.3 + 0.12 * rnd(k, 13)
        y = 0.45 - fall * age
        landed = y < GROUND + 0.03
        if landed:
            age_l = (0.45 - GROUND - 0.03) / fall
            y = GROUND + 0.03
        else:
            age_l = age
        x = r0 * math.cos(ph0) + 0.3 * math.sin(age_l * 1.3 + k) + 0.06 * age_l
        z = r0 * math.sin(ph0) + 0.25 * math.cos(age_l * 1.1 + k)
        spin = ph0 + age_l * 1.6
        tumble = 1.57 if landed else 1.1 + 0.9 * math.sin(age_l * 2.2 + k)
        blade(view, (x, y, z, 0.0), spin, 0.32, 0.11,
              lambda u, a=tumble: a + 0.5 * u, 0.4, 0.0, 10, 4, col, 50 + k)


BUTTERFLY = [
    [r"\\ //", r" )o( ", r"// \\"],      # Fluegel offen
    [r" \ / ", r" )o( ", r" / \ "],      # Fluegel halb
    [r"  |  ", r" |o| ", r"  |  "],      # Fluegel zu
]


def butterfly(view, t, phase=0.0, wings=((110, 190, 255), (80, 150, 240))):
    """Ein Schmetterling fliegt heran und kreist um die Bluete."""
    t0 = FULL - 1.0
    if t < t0:
        return
    a = t * 0.55 + phase
    r = 1.35 + 0.25 * math.sin(phase * 3) + 4.0 * max(0.0, 1.0 - (t - t0) / 4.0)
    h = 0.75 + 0.35 * math.sin(t * 0.9 + phase)
    x, y, z = view.point(r * math.cos(a), h, r * math.sin(a))
    sx, sy, inv = view.project(x, y, z)
    frame = BUTTERFLY[[0, 1, 2, 1][int(t * 10) % 4]]
    for dy, line in enumerate(frame):
        for dx, ch in enumerate(line):
            if ch != " ":
                rgb = (255, 225, 170) if ch in "o" else wings[0] if dy != 1 else wings[1]
                view.put(sx - 2 + dx, sy - 1 + dy, ch, rgb, inv + 0.02)


def stars(view, t, amount, warm_ratio=0.25):
    """Funkelnder Sternenhimmel / Gluehwuermchen im Hintergrund."""
    if amount <= 0:
        return
    n = int(view.cols * view.rows / 90)
    for k in range(n):
        sx = int(rnd(k, 21) * view.cols)
        sy = int(rnd(k, 22) * view.rows)
        tw = 0.5 + 0.5 * math.sin(t * (0.8 + 2.0 * rnd(k, 23)) + k * 7.0)
        b = tw * amount
        if b < 0.15:
            continue
        ch = "*" if b > 0.85 else "+" if b > 0.6 else "." if b > 0.3 else "·"
        warm = rnd(k, 24) < warm_ratio          # ein paar warme Gluehwuermchen
        rgb = (255 * b, 220 * b, 120 * b) if warm else (170 * b, 180 * b, 255 * b)
        view.put(sx, sy, ch, rgb, only_empty=True)


def message(view, t, text, th):
    """Persoenliche Nachricht, die nach dem Aufbluehen erscheint (Schreibmaschine)."""
    if not text or t < FULL - 0.5:
        return
    n = int((t - (FULL - 0.5)) * 10)
    shown = " ".join(text)[: n]
    pulse = 0.75 + 0.25 * math.sin(t * 2.5)
    rgb = tuple(c * pulse for c in mix(th["deep"], (255, 255, 255), 0.35))
    view.write(1, shown, rgb)


# ---------------------------------------------------------------- Szene
def render(t, cols, rows, text, color, caption, cam=None, opts=None):
    """cam: optional yaw, pitch, pitch_off, ycenter, zoom, detail, leaves.
    opts: theme, extras, wiese, message."""
    cam = cam or {}
    opts = opts or {}
    theme = opts.get("theme", "rosa")
    th = THEMES[theme]
    extras = opts.get("extras", True)
    wiese = opts.get("wiese", False)

    bloom = bloom_at(t)
    yaw = cam.get("yaw", 0.35 + t * 0.22)
    pitch = cam.get("pitch", 0.25 + 0.3 * bloom + cam.get("pitch_off", 0.0))
    sway = 0.045 * math.sin(t * 1.4) * (1 - 0.6 * bloom)
    view = View(cols, rows, yaw, pitch, sway, text, color)
    view.ycenter = cam.get("ycenter", view.ycenter)
    view.K *= cam.get("zoom", 1.0) * (0.5 if wiese else 1.0)

    scale = view.K / view.D
    detail = cam.get("detail", 1.0)
    nu = int(clamp(scale * 1.3, 36, 110) * detail)
    nv = int(clamp(scale * 0.7, 14, 50) * detail)

    if wiese:
        # mehrere Lilien in verschiedenen Farben, die nacheinander aufbluehen
        idx = THEME_NAMES.index(theme)
        plants = [(0.0, 0.0, 1.0, 0.0, idx),
                  (-2.6, 1.3, 0.85, 1.5, idx + 2),
                  (2.5, 1.1, 0.9, 3.0, idx + 3),
                  (-1.5, -2.0, 0.7, 4.2, idx + 1),
                  (1.7, -1.9, 0.75, 2.2, idx + 4)]
        for px, pz, sc, delay, ti in plants:
            view.px, view.pz, view.psc = px, pz, sc
            tt = max(0.0, t - delay)
            draw_plant(view, tt, THEMES[THEME_NAMES[ti % len(THEME_NAMES)]],
                       int(nu * sc * 0.8), int(nv * sc * 0.8), cam.get("leaves", True))
        view.px, view.pz, view.psc = 0.0, 0.0, 1.0
    else:
        draw_plant(view, t, th, nu, nv, cam.get("leaves", True))

    if extras:
        pollen(view, t, bloom)
        falling_petals(view, t, th)
        butterfly(view, t)
        stars(view, t, 0.25 + 0.75 * bloom)
    message(view, t, opts.get("message", ""), th)

    return view.frame(caption)


# ---------------------------------------------------------------- Tastatur
class Keys:
    """Liest Tasten ohne Enter (Windows und Linux/macOS)."""

    def __init__(self):
        self.ok = sys.stdin.isatty()
        self.old = None
        if self.ok and os.name != "nt":
            try:                         # manche Tablet-Apps koennen das nicht
                import termios
                import tty
                self.fd = sys.stdin.fileno()
                self.old = termios.tcgetattr(self.fd)
                tty.setcbreak(self.fd)
            except Exception:
                self.ok = False

    def close(self):
        if self.old is not None:
            import termios
            termios.tcsetattr(self.fd, termios.TCSADRAIN, self.old)

    def read(self):
        keys = []
        if not self.ok:
            return keys
        if os.name == "nt":
            import msvcrt
            while msvcrt.kbhit():
                ch = msvcrt.getwch()
                if ch in ("\x00", "\xe0"):
                    keys.append({"H": "up", "P": "down", "K": "left", "M": "right"}
                                .get(msvcrt.getwch(), ""))
                else:
                    keys.append(ch)
            return keys
        import select
        data = ""
        try:
            ready = select.select([sys.stdin], [], [], 0)[0]
        except Exception:
            self.ok = False
            return keys
        while ready:
            c = os.read(self.fd, 64).decode("utf-8", "ignore")
            if not c:
                break
            data += c
            ready = select.select([sys.stdin], [], [], 0)[0]
        arrows = {"\x1b[A": "up", "\x1b[B": "down", "\x1b[C": "right", "\x1b[D": "left",
                  "\x1bOA": "up", "\x1bOB": "down", "\x1bOC": "right", "\x1bOD": "left"}
        i = 0
        while i < len(data):
            seq = data[i:i + 3]
            if seq in arrows:
                keys.append(arrows[seq])
                i += 3
            else:
                keys.append(data[i])
                i += 1
        return keys


HELP = "←→ drehen  ↑↓ kippen  +/- zoom  Leertaste neu  F farbe  W wiese  P pause  H hilfe  Q ende"


# ---------------------------------------------------------------- Hauptprogramm
def main():
    ap = argparse.ArgumentParser(description="Eine ASCII-Lilie, die im Terminal aufbluet.")
    ap.add_argument("--loop", action="store_true", help="Aufbluehen in Dauerschleife")
    ap.add_argument("--speed", type=float, default=1.0, help="Geschwindigkeit (Standard 1.0)")
    ap.add_argument("--text", default="", help="Flaechen mit diesem Wort fuellen")
    ap.add_argument("--farbe", default="rosa", choices=THEME_NAMES, help="Farbe der Lilie")
    ap.add_argument("--wiese", action="store_true", help="eine ganze Lilienwiese")
    ap.add_argument("--nachricht", default="", help='z.B. --nachricht "Fuer dich"')
    ap.add_argument("--ohne-extras", action="store_true",
                    help="ohne Schmetterling, Sterne und fallende Blaetter")
    ap.add_argument("--no-color", action="store_true", help="ohne Farben")
    ap.add_argument("--fps", type=float, default=24.0)
    ap.add_argument("--snapshot", type=float, metavar="SEK",
                    help="nur ein Einzelbild zum Zeitpunkt SEK ausgeben")
    args = ap.parse_args()

    if os.name == "nt":
        os.system("")   # ANSI-Farben unter Windows aktivieren
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    text = args.text.replace(" ", ".")
    color = not args.no_color
    opts = {"theme": args.farbe, "wiese": args.wiese, "message": args.nachricht,
            "extras": not args.ohne_extras}

    if args.snapshot is not None:
        cols, rows = shutil.get_terminal_size((100, 42))
        print(render(args.snapshot, cols, rows - 2, text, color, "", opts=opts))
        return

    out = sys.stdout
    keys = Keys()
    out.write("\x1b[?1049h\x1b[?25l\x1b[2J")
    t, spin = 0.0, 0.0
    yaw_off, pitch_off, zoom = 0.0, 0.0, 1.0
    paused, show_help, help_touched, runtime = False, True, False, 0.0
    last = time.time()
    try:
        while True:
            now = time.time()
            dt = min(0.2, now - last) * args.speed
            last = now

            for k in keys.read():
                if k in ("q", "Q", "\x1b"):
                    raise KeyboardInterrupt
                elif k == "left":
                    yaw_off -= 0.2
                elif k == "right":
                    yaw_off += 0.2
                elif k == "up":
                    pitch_off = clamp(pitch_off + 0.1, -0.5, 0.9)
                elif k == "down":
                    pitch_off = clamp(pitch_off - 0.1, -0.5, 0.9)
                elif k in ("+", "="):
                    zoom = clamp(zoom * 1.12, 0.4, 3.0)
                elif k in ("-", "_"):
                    zoom = clamp(zoom / 1.12, 0.4, 3.0)
                elif k == " ":
                    t = 0.0
                elif k in ("f", "F"):
                    i = THEME_NAMES.index(opts["theme"])
                    opts["theme"] = THEME_NAMES[(i + 1) % len(THEME_NAMES)]
                elif k in ("w", "W"):
                    opts["wiese"] = not opts["wiese"]
                    t = 0.0
                elif k in ("p", "P"):
                    paused = not paused
                elif k in ("h", "H"):
                    show_help = not show_help
                    help_touched = True

            t += dt
            if not paused:
                spin += dt * 0.22
            if args.loop and t > CYCLE + (5.0 if opts["wiese"] else 0.0):
                t = 0.0

            cols, rows = shutil.get_terminal_size((100, 42))
            runtime += dt
            if not help_touched and runtime > 8.0:   # Hilfe nach 8 s ausblenden
                show_help = False
            caption = HELP if show_help else "a lily that blooms in the terminal.  (H = hilfe)"
            cam = {"yaw": 0.35 + spin + yaw_off, "pitch_off": pitch_off, "zoom": zoom}
            frame = render(t, cols, rows - 1, text, color, caption, cam=cam, opts=opts)
            out.write("\x1b[H" + frame)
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
'''
L = types.ModuleType("lilie")
exec(compile(_LILIE, "lilie.py", "exec"), L.__dict__)
sys.modules["lilie"] = L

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
