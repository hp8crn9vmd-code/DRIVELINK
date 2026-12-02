#!/usr/bin/env bash
set -euo pipefail
sdk="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-/usr/local/lib/android/sdk}}"
if [[ ! -d "$sdk" || ! -w "$sdk" ]]; then sdk="$RUNNER_TEMP/drivelink-android-sdk"; fi
mkdir -p "$sdk"
export ANDROID_HOME="$sdk" ANDROID_SDK_ROOT="$sdk"
if [[ ! -f "$sdk/platforms/android-35/android.jar" || ! -x "$sdk/build-tools/36.0.0/d8" || ! -x "$sdk/build-tools/36.0.0/aapt2" || ! -x "$sdk/build-tools/36.0.0/apksigner" || ! -x "$sdk/build-tools/36.0.0/zipalign" ]]; then
  manager="$sdk/cmdline-tools/drivelink-15859902/bin/sdkmanager"
  if [[ ! -x "$manager" ]]; then
    tmp="$(mktemp -d)"
    trap 'rm -rf "$tmp"' EXIT
    curl --fail --silent --show-error --location --retry 3 https://dl.google.com/android/repository/commandlinetools-linux-15859902_latest.zip -o "$tmp/tools.zip"
    echo "4e4c464f145a7512b57d088ac6c278c03c9eea610886b35a5e0804e74eedf583  $tmp/tools.zip" | sha256sum -c -
    unzip -q "$tmp/tools.zip" -d "$tmp"
    mkdir -p "$sdk/cmdline-tools"
    test ! -e "$sdk/cmdline-tools/drivelink-15859902"
    mv "$tmp/cmdline-tools" "$sdk/cmdline-tools/drivelink-15859902"
    manager="$sdk/cmdline-tools/drivelink-15859902/bin/sdkmanager"
  fi
  (set +o pipefail; yes | "$manager" --sdk_root="$sdk" --licenses >/dev/null)
  "$manager" --sdk_root="$sdk" "platforms;android-35" "build-tools;36.0.0"
fi
test -f "$sdk/platforms/android-35/android.jar"
for tool in d8 aapt2 apksigner zipalign; do test -x "$sdk/build-tools/36.0.0/$tool"; done
printf 'ANDROID_HOME=%s\nANDROID_SDK_ROOT=%s\n' "$sdk" "$sdk" >> "$GITHUB_ENV"
java -version
