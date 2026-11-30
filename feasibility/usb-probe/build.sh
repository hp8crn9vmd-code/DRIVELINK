#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sdk="${ANDROID_SDK_ROOT:-${ANDROID_HOME:?Android SDK required}}"
platform="$sdk/platforms/android-35/android.jar"
tools="$sdk/build-tools/35.0.0"
test -f "$platform"
mkdir -p build/classes build/dex build/dist build/test
javac -encoding UTF-8 -d build/test src/com/drivelink/usbprobe/ProbePolicy.java test/com/drivelink/usbprobe/ProbePolicyTest.java
java -cp build/test com.drivelink.usbprobe.ProbePolicyTest
javac -encoding UTF-8 -source 8 -target 8 -bootclasspath "$platform" -d build/classes src/com/drivelink/usbprobe/*.java
jar cf build/classes.jar -C build/classes .
"$tools/d8" --min-api 29 --lib "$platform" --output build/dex build/classes.jar
"$tools/aapt2" link -I "$platform" --manifest AndroidManifest.xml -o build/unsigned.apk
zip -j build/unsigned.apk build/dex/classes.dex
"$tools/zipalign" -f 4 build/unsigned.apk build/aligned.apk
keytool -genkeypair -keystore build/debug.jks -storepass android -keypass android -alias probe -keyalg RSA -keysize 2048 -validity 365 -dname "CN=DRIVELINK Temporary Test"
"$tools/apksigner" sign --ks build/debug.jks --ks-pass pass:android --key-pass pass:android --out build/dist/DRIVELINK-USB-Probe-0.1.apk build/aligned.apk
"$tools/apksigner" verify --verbose --print-certs build/dist/DRIVELINK-USB-Probe-0.1.apk
"$tools/zipalign" -c 4 build/dist/DRIVELINK-USB-Probe-0.1.apk
(cd build/dist && sha256sum DRIVELINK-USB-Probe-0.1.apk > SHA256SUMS.txt)
ls -lh build/dist
