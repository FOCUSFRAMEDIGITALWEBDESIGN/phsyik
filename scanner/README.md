# CAD-Kamerascanner

Scanner für Handys ohne LiDAR. Läuft komplett im Browser, Bilder verlassen das Gerät nicht. Die Kamera braucht HTTPS.

- **Körper:** Umrisse aus 12 bis 24 Fotos einer vollen Drehung werden zu einem Volumen geschnitten (Visual Hull), skaliert mit Höhe, Abstand, Breite und Tiefe. Export: STL, OBJ.
- **Flachteil:** Foto auf A4, A3 oder eigenem Rechteck, entzerrt, Kontur mit Löchern, skaliert mit Länge und Breite. Export: DXF, SVG, STL.

`core.js` ist der Rechenkern ohne DOM, `index.html` die Oberfläche, `three.min.js` ist three.js r128 (MIT). Alle Einheiten in Millimetern.

## Android-App

`android/` packt diese Seite in eine APK (ab Android 10). `android/build.sh` baut und signiert ohne Gradle, die nötigen Variablen stehen oben im Skript. Der Signaturschlüssel gehört nicht ins Repo.
