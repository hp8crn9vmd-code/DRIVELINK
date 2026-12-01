#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
bash build.sh
key_before="$(sha256sum build/debug.jks)"
for dir in classes dex dist test; do
  touch "build/$dir/.rebuild-test-stale"
done
bash build.sh
[[ "$key_before" == "$(sha256sum build/debug.jks)" ]]
for dir in classes dex dist test; do
  test ! -e "build/$dir/.rebuild-test-stale"
done
(cd build/dist && sha256sum -c SHA256SUMS.txt)
echo "Repeat-build regression: PASS"
