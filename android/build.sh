#!/usr/bin/env bash
# Baut die signierte APK ohne Gradle. Braucht: JDK 17+, ANDROID_HOME (build-tools 35.0.0, platform android-34),
# KEYSTORE und KEYSTORE_PASS (gleicher Schlüssel für jedes Update, nie einchecken).
set -euo pipefail
cd "$(dirname "$0")"
BT="$ANDROID_HOME/build-tools/35.0.0"; JAR="$ANDROID_HOME/platforms/android-34/android.jar"
export KEYSTORE_PASS; rm -rf build; mkdir -p build/{gen,cls,dex,assets/www/fonts}
cp ../scanner/{index.html,core.js,three.min.js} build/assets/www/; cp fonts/*.woff2 fonts/fonts.css build/assets/www/fonts/
sed -i 's#https://fonts.googleapis.com/[^"]*#fonts/fonts.css#' build/assets/www/index.html
"$BT/aapt2" compile --dir res -o build/res.zip
"$BT/aapt2" link -o build/base.apk -I "$JAR" --manifest AndroidManifest.xml --java build/gen -A build/assets \
  --min-sdk-version 29 --target-sdk-version 34 --version-code "${VERSION_CODE:-1}" --version-name "${VERSION_NAME:-1.0}" build/res.zip
javac -Xlint:-options -source 11 -target 11 -encoding UTF-8 -cp "$JAR" -d build/cls $(find src build/gen -name '*.java')
"$BT/d8" --release --min-api 29 --lib "$JAR" --output build/dex $(find build/cls -name '*.class')
(cd build/dex && zip -q ../base.apk classes.dex)
"$BT/zipalign" -f -p 4 build/base.apk build/aligned.apk
"$BT/apksigner" sign --ks "$KEYSTORE" --ks-pass env:KEYSTORE_PASS --out build/CAD-Scanner.apk build/aligned.apk
"$BT/apksigner" verify --print-certs build/CAD-Scanner.apk | head -1
