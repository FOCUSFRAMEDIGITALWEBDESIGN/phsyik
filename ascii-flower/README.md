# 🌸 bloom.py – a flower that blooms in the terminal

Eine ASCII-Rose, die sich im Terminal Blatt für Blatt öffnet: Glitch-Decode-Effekt beim Wachsen,
„let it bloom“ in die Blütenblätter eingewoben, langsames Atmen/Drehen und aufsteigende Pollen.

![bloom](preview/bloom.gif)

## Starten

```bash
python3 bloom.py                       # aufblühen und weiterleben
python3 bloom.py --loop                # verwelken & neu aufblühen, endlos
python3 bloom.py --phrase "love you "  # eigener Text in den Blättern
python3 bloom.py --hue 200             # blaue Rose (Farbton drehen)
```

Nur Python 3, keine Pakete. Braucht ein Terminal mit Truecolor (Windows Terminal, iTerm2,
GNOME Terminal, VS Code …). Tipp: Terminal-Fenster groß machen / Schrift kleiner (Strg + −).
Beenden mit `Strg+C`.

## Vorschau neu rendern

`python3 render_preview.py` (braucht Pillow + ffmpeg) → `preview/` (PNG, GIF, MP4 mit Glow).

## Wie es funktioniert

Die Rose ist komplett prozedural: 7 Lagen Blütenblätter (innen 3, außen 8), jede Lage ist eine
polare Kurve mit runden „Lappen“. Jede Zelle des Terminals fragt: in welcher Lage liege ich, wie weit
vom Rand, wie tief im Schatten? Daraus folgen Zeichen (`_ / | \` an Kanten, `X%` hell,
Text mittel, `o:-.` dunkel) und Farbe. Die Lagen öffnen von außen nach innen mit Ease-Out-Back.
