# Fortnite Optimizer

Ein Windows-Tool, das deinen PC und Fortnite auf **wenig Input-Lag, stabile FPS und niedrige Latenz** einstellt. Vor jeder Änderung wird ein Backup angelegt, und mit einem Klick ist alles wieder rückgängig.

## Starten

1. Den Ordner `FortniteOptimizer` auf den PC kopieren (z. B. auf den Desktop).
2. **Fortnite komplett schließen.**
3. Doppelklick auf **`Start.bat`** und die Admin-Abfrage mit „Ja“ bestätigen.
4. Haken prüfen, Profil und FPS-Limit wählen und auf **Optimieren** klicken.
5. PC neu starten.

> Warnt Windows SmartScreen beim ersten Start, klicke auf „Weitere Informationen“ und dann „Trotzdem ausführen“. Das Tool ist ein lesbares PowerShell-Skript (`FortniteOptimizer.ps1`), du kannst also vorher genau nachlesen, was es macht.

Rückgängig machen geht über den Button **Rückgängig machen** oder mit `Wiederherstellen.bat`.

## Was das Tool ändert

### Windows
| Option | Wirkung |
|---|---|
| Energieplan „Ultimative Leistung“ | Die CPU taktet nicht herunter, dadurch gibt es weniger Ruckler und Frametime-Spikes. |
| Windows-Spielmodus | Windows gibt dem Spiel Vorrang, Updates warten. |
| Game DVR / Hintergrundaufnahme aus | Spart GPU-Leistung. |
| Fortnite auf Hochleistungs-GPU | Bei Laptops läuft Fortnite nie auf der schwachen Onboard-Grafik. |
| Optimierungen für Fenstermodus-Spiele | Unter Windows 11 sinkt die Latenz im randlosen Fenster. |
| Mausbeschleunigung aus | Die Maus bewegt sich 1:1, das gibt konstantes Aim. |
| GPU-Planung (HAGS), optional | Kann die Latenz leicht senken und ist für DLSS Frame Generation nötig. Standardmäßig aus. |

### Fortnite (`GameUserSettings.ini`)
- **Competitive**: Performance-Modus (höchste FPS, niedrigste Latenz auf den meisten PCs)
- **Balanced**: DirectX 12 mit niedrigen Details, damit NVIDIA Reflex „Ein + Boost“ nutzbar ist (gut für starke NVIDIA-Karten)
- Beide Profile setzen: echtes Vollbild, V-Sync aus, Motion Blur aus, Gras aus, Schatten, Effekte und Nachbearbeitung niedrig, 3D-Auflösung 100 %, Sichtweite weit, FPS-Anzeige an und dein FPS-Limit.

Backups liegen unter `%LOCALAPPDATA%\FortniteOptimizer\Backups`.

## Sicherheit und Anti-Cheat
Das Tool verändert **keine Spieldateien**, greift nicht in den Fortnite-Prozess ein und fasst Easy Anti-Cheat nicht an. Es ändert nur Windows-Einstellungen und die Einstellungsdatei, die Fortnite selbst schreibt, wenn du im Menü etwas speicherst.

## Danach noch von Hand einstellen (größter Effekt)
1. **Im Spiel**: Video > *NVIDIA Reflex Low Latency* auf **Ein + Boost** (nur mit DirectX 11/12, nicht im Performance-Modus).
2. **NVIDIA-App / Systemsteuerung**: *Modus für niedrige Latenz* auf **Aus**, weil Reflex das übernimmt. Energieverwaltung auf **Maximale Leistung bevorzugen**.
3. **AMD**: In Adrenalin für Fortnite *Radeon Anti-Lag* einschalten.
4. **Monitor**: In Windows unter Anzeige > Erweiterte Anzeige die **höchste Bildwiederholrate** wählen. Ein 144/240-Hz-Monitor läuft oft ab Werk auf 60 Hz! Das DisplayPort-Kabel kommt in die **Grafikkarte**, nicht ins Mainboard.
5. **Netzwerk**: Ein **LAN-Kabel statt WLAN** bringt am meisten gegen Lag. Im Spiel die Region mit dem niedrigsten Ping wählen. Mit dem Button *Netzwerk testen* misst du Ping, Jitter und Paketverlust.
6. **Grafiktreiber** aktuell halten, Hintergrundprogramme (Browser, Overlays, RGB-Software) beim Spielen schließen.
7. **Maus**: 1000 Hz Polling-Rate (oder höher) in der Maus-Software.

## Hinweise
- Fortnite muss beim Optimieren geschlossen sein, sonst überschreibt das Spiel die Einstellungen beim Beenden.
- Fehlt die Einstellungsdatei, starte Fortnite einmal bis in die Lobby und schließ es wieder.
- Kommandozeile: `Start.bat -Apply -Preset Competitive -FpsLimit 240` wendet alles ohne Oberfläche an. `-FpsLimit 0` heißt unbegrenzt.
