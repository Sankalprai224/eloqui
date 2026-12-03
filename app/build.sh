#!/usr/bin/env bash
# Build app/build/eloqui.apk. Needs JDK 17+, Node 20.19+, and an Android SDK with
# platform 35 and build-tools 35.0.0. No server details go into the app.
#   ELOQUI_KEYSTORE, ELOQUI_KEYSTORE_PASS   your signing key (a local one is made if unset)
set -euo pipefail
cd "$(dirname "$0")"
sdk=${ANDROID_HOME:-$HOME/Android/Sdk}
[ -z "${JAVA_HOME:-}" ] || export PATH=$JAVA_HOME/bin:$PATH
tools=$sdk/build-tools/35.0.0
jar=$sdk/platforms/android-35/android.jar
[ -f "$jar" ] && [ -x "$tools/aapt2" ] || { echo "Set ANDROID_HOME to an SDK with platform 35 and build-tools 35.0.0" >&2; exit 1; }

rm -rf build && mkdir -p build/classes build/dex
[ -d web/node_modules ] || (cd web && npm ci --no-fund --no-audit)
(cd web && npm test --silent && npm run build --silent -- --logLevel warn)
"$tools/aapt2" compile --dir res -o build/res.zip
"$tools/aapt2" link -I "$jar" --manifest AndroidManifest.xml -A web/dist -o build/base.apk build/res.zip
javac -Xlint:-options -source 11 -target 11 -classpath "$jar" -d build/classes src/app/eloqui/mobile/*.java
"$tools/d8" --release --min-api 33 --lib "$jar" --output build/dex $(find build/classes -name '*.class')
(cd build/dex && jar --update --file ../base.apk classes.dex)
"$tools/zipalign" -f 4 build/base.apk build/aligned.apk
store=${ELOQUI_KEYSTORE:-$HOME/.android/eloqui-local.keystore}
export ELOQUI_KEYSTORE_PASS=${ELOQUI_KEYSTORE_PASS:-android}
if [ ! -f "$store" ]; then
    mkdir -p "$(dirname "$store")"
    keytool -genkeypair -keystore "$store" -storepass:env ELOQUI_KEYSTORE_PASS -keypass:env ELOQUI_KEYSTORE_PASS \
        -alias eloqui -keyalg RSA -keysize 2048 -validity 10000 -dname CN=eloqui
fi
"$tools/apksigner" sign --ks "$store" --ks-pass env:ELOQUI_KEYSTORE_PASS --out build/eloqui.apk build/aligned.apk
echo "Built $PWD/build/eloqui.apk"
