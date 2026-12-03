#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sdk="${ANDROID_SDK_ROOT:-${ANDROID_HOME:?Android SDK required}}"
platform="$sdk/platforms/android-35/android.jar"
tools="$sdk/build-tools/35.0.0"
test -f "$platform"
python3 -m unittest discover -s . -p 'test_verify_apk.py' -v
mkdir -p build
# Preserve the local diagnostic signing identity, but never reuse compiled outputs.
rm -rf -- build/classes build/dex build/dist build/test
rm -f -- build/classes.jar build/unsigned.apk build/aligned.apk build/resources.zip
mkdir -p build/classes build/dex build/dist build/test
javac -encoding UTF-8 -d build/test src/com/drivelink/usbprobe/ProbePolicy.java test/com/drivelink/usbprobe/ProbePolicyTest.java
java -cp build/test com.drivelink.usbprobe.ProbePolicyTest
javac -encoding UTF-8 --release 8 -classpath "$platform" -d build/classes src/com/drivelink/usbprobe/*.java
jar cf build/classes.jar -C build/classes .
"$tools/d8" --min-api 29 --lib "$platform" --output build/dex build/classes.jar
"$tools/aapt2" compile --dir res -o build/resources.zip
"$tools/aapt2" link -I "$platform" --manifest AndroidManifest.xml -o build/unsigned.apk build/resources.zip
zip -j build/unsigned.apk build/dex/classes.dex
"$tools/zipalign" -f 4 build/unsigned.apk build/aligned.apk
if [[ ! -f build/debug.jks ]]; then
  (umask 077; keytool -genkeypair -keystore build/debug.jks -storepass android -keypass android -alias probe -keyalg RSA -keysize 2048 -validity 365 -dname "CN=DRIVELINK Temporary Test")
fi
"$tools/apksigner" sign --ks build/debug.jks --ks-pass pass:android --key-pass pass:android --out build/dist/DRIVELINK-USB-Probe-0.3.apk build/aligned.apk
"$tools/apksigner" verify --verbose --print-certs build/dist/DRIVELINK-USB-Probe-0.3.apk
"$tools/zipalign" -c 4 build/dist/DRIVELINK-USB-Probe-0.3.apk
(cd build/dist && sha256sum DRIVELINK-USB-Probe-0.3.apk > SHA256SUMS.txt)
python3 verify_apk.py build/dist/DRIVELINK-USB-Probe-0.3.apk --aapt2 "$tools/aapt2"
ls -lh build/dist
