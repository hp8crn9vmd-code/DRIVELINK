#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sdk="${ANDROID_SDK_ROOT:?Android SDK required}"
jarfile="$sdk/platforms/android-35/android.jar"
tools="$sdk/build-tools/36.0.0"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/classes" "$work/tests" "$work/dex" out
javac --release 8 -d "$work/tests" src/com/drivelink/runtime/CarLifeReceiver.java src/com/drivelink/runtime/CarLifeHandshake.java src/com/drivelink/runtime/AdaptiveGeometry.java src/com/drivelink/runtime/Yuv420.java src/com/drivelink/runtime/RuntimePolicy.java src/com/drivelink/runtime/MediaWire.java src/com/drivelink/runtime/RecoveryHint.java src/com/drivelink/runtime/LauncherLayout.java src/com/drivelink/runtime/AvcStream.java src/com/drivelink/runtime/AuthorizationExchange.java src/com/drivelink/runtime/SessionNegotiation.java src/com/drivelink/runtime/FeatureNegotiation.java test/com/drivelink/runtime/ReceiverTest.java test/com/drivelink/runtime/HandshakeTest.java test/com/drivelink/runtime/VideoContractTest.java test/com/drivelink/runtime/RuntimePolicyTest.java test/com/drivelink/runtime/MediaRecoveryTest.java test/com/drivelink/runtime/LauncherAvcTest.java test/com/drivelink/runtime/AuthorizationExchangeTest.java test/com/drivelink/runtime/SessionNegotiationTest.java
java -cp "$work/tests" com.drivelink.runtime.ReceiverTest
java -cp "$work/tests" com.drivelink.runtime.HandshakeTest
java -cp "$work/tests" com.drivelink.runtime.VideoContractTest
java -cp "$work/tests" com.drivelink.runtime.RuntimePolicyTest
java -cp "$work/tests" com.drivelink.runtime.MediaRecoveryTest
java -cp "$work/tests" com.drivelink.runtime.LauncherAvcTest
java -cp "$work/tests" com.drivelink.runtime.AuthorizationExchangeTest
java -cp "$work/tests" com.drivelink.runtime.SessionNegotiationTest
javac --release 8 -encoding UTF-8 -cp "$jarfile" -d "$work/classes" $(find src -name '*.java' -print)
jar cf "$work/classes.jar" -C "$work/classes" .
"$tools/d8" --lib "$jarfile" --min-api 29 --output "$work/dex" "$work/classes.jar"
"$tools/aapt2" link -I "$jarfile" --manifest AndroidManifest.xml --version-code 10 --version-name 0.10.0 -o "$work/raw.apk"
(cd "$work/dex"; zip -q "$work/raw.apk" classes*.dex)
"$tools/zipalign" -f 4 "$work/raw.apk" "$work/aligned.apk"
# Ephemeral test-only key, never distributed or committed.
keytool -genkeypair -keystore "$work/test.jks" -storepass android -keypass android -alias test -keyalg RSA -keysize 2048 -validity 30 -dname "CN=DRIVELINK Development Test" -noprompt
"$tools/apksigner" sign --ks "$work/test.jks" --ks-pass pass:android --key-pass pass:android --out out/DRIVELINK-runtime-test.apk "$work/aligned.apk"
"$tools/apksigner" verify --verbose --print-certs out/DRIVELINK-runtime-test.apk
"$tools/aapt2" dump badging out/DRIVELINK-runtime-test.apk > out/APK-INFO.txt
"$tools/aapt2" dump permissions out/DRIVELINK-runtime-test.apk > out/PERMISSIONS.txt
test "$(cat out/PERMISSIONS.txt)" = "package: com.drivelink.runtime"
(cd out; sha256sum DRIVELINK-runtime-test.apk > SHA256SUMS.txt)
