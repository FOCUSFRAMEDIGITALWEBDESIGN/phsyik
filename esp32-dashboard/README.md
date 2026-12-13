# NEXUS – animiertes Crypto/Tech-Dashboard für ESP32

![overview](docs/screenshots/overview.png)

320×240 SPI-TFT (ILI9341, z. B. „Cheap Yellow Display“ ESP32-2432S028R). 5 Szenen, die alle 9 s
mit Slide-Übergang wechseln, plus Laufschrift-Ticker:

| Szene | Inhalt |
|---|---|
| BITCOIN | rollender Live-Preis, 7-Tage-Chart mit Reveal-Animation & Glow, pulsierender Live-Punkt, 24h High/Low/Volume |
| MARKETS | 6 Coin-Karten mit Sparklines, gestaffeltes Einfliegen, Grün/Rot-Flash bei Kursänderung |
| SENTIMENT | Fear & Greed-Tacho mit federnder Nadel, Market Cap, Dominanz-Balken |
| SYSTEM | CPU-0/1- und Heap-Ringe, WLAN-Signal-Verlauf, Uptime, Chiptemperatur, FPS, IP |
| BLOOM | aufblühende Blume: wachsender Stiel, 3 Lagen Blütenblätter, Fibonacci-Blütenkern, Pollen |

Daten: CoinGecko (`/coins/markets`, `/global`) + alternative.me Fear & Greed, alle 60 s, ohne API-Key.

## Flashen (PlatformIO)

```bash
cp src/secrets.example.h src/secrets.h   # WLAN + Coins eintragen
pio run -e cyd -t upload                 # Cheap Yellow Display
pio run -e devkit_ili9341 -t upload      # ESP32 DevKit + ILI9341-Modul (Pins in platformio.ini)
```

Bleibt das Bild bei deinem CYD weiß/gespiegelt: in `platformio.ini` `ILI9341_2_DRIVER` gegen
`ILI9341_DRIVER` (oder `ST7789_DRIVER`) tauschen.

## Technik

- Eigene kleine Anti-Aliasing-Engine (`lib/nexus_ui/gfx.*`): SDF-Rundrechtecke, Bögen, Glow,
  Ellipsen, Flächen-Charts, 4-Bit-AA-Fonts (Inter / JetBrains Mono, generiert per `tools/gen_fonts.py`).
- Gerendert wird in 48-Zeilen-Streifen mit doppeltem DMA-Puffer (2 × 30 KB) → läuft ohne PSRAM.
- Netzwerk auf Core 0, Rendering auf Core 1.

## Screenshots

Die Bilder in `docs/` kommen aus einem Desktop-Simulator (`sim/sim.cpp`), der **denselben UI-Code**
mit Demo-Daten ausführt – die Kurse darauf sind Beispielwerte. Neu erzeugen: `python3 tools/make_screenshots.py`.
