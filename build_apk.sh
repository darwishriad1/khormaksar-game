#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export JAVA_HOME="$HOME/workspace/tooling/jdk21"
export PATH="$JAVA_HOME/bin:$PATH"
SDK="$HOME/workspace/tooling/android-sdk"
BT="$SDK/build-tools/36.0.0"
ANDROID_JAR="$SDK/platforms/android-34/android.jar"
OUT="$HOME/workspace/your_files/Khormaksar-Game.apk"
rm -rf build4 && mkdir -p build4/classes build4/dex build4/compiled
"$BT/aapt2" compile --dir res -o build4/compiled/res.zip
"$BT/aapt2" link -o build4/unsigned.apk -I "$ANDROID_JAR" \
  --manifest AndroidManifest.xml -A assets build4/compiled/res.zip
javac -source 8 -target 8 -cp "$ANDROID_JAR" -d build4/classes \
  src/com/aden/khormaksar/MainActivity.java
"$BT/d8" --min-api 26 --lib "$ANDROID_JAR" --output build4/dex \
  build4/classes/com/aden/khormaksar/*.class
cd build4/dex && zip -q ../unsigned.apk classes.dex && cd ../..
"$BT/zipalign" -f 4 build4/unsigned.apk build4/aligned.apk
"$BT/apksigner" sign --ks "${KEYSTORE:-debug.keystore}" --ks-pass "pass:${KEYSTORE_PASS:-android}" \
  --key-pass "pass:${KEY_PASS:-android}" --out "$OUT" build4/aligned.apk
"$BT/apksigner" verify --verbose "$OUT" | head -5
"$BT/aapt2" dump badging "$OUT" | head -4
ls -l "$OUT"
sha256sum "$OUT"
