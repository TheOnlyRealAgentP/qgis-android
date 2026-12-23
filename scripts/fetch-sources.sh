#!/usr/bin/env bash
# Fetch and verify the QGIS release tarballs, one at a time.
set -eu
here=${GIS_WORK:-$(cd "$(dirname "$0")/../.." && pwd)}   # workspace: downloads/ and src/ live here
for v in "$@"; do
  f=$here/downloads/qgis-$v.tar.bz2
  "$(dirname "$0")/fetch.sh" "https://qgis.org/downloads/qgis-$v.tar.bz2.sha256" "$f.sha256"
  "$(dirname "$0")/fetch.sh" "https://qgis.org/downloads/qgis-$v.tar.bz2" "$f"
  want=$(grep -oE '^[0-9a-f]{64}' "$f.sha256"); got=$(sha256sum "$f" | cut -d' ' -f1)
  [ "$want" = "$got" ] || { echo "CHECKSUM MISMATCH $v: want $want got $got"; exit 1; }
  mkdir -p "$here/src/qgis-$v"
  tar -xjf "$f" -C "$here/src/qgis-$v" --strip-components=1
  echo "OK qgis-$v ($(find "$here/src/qgis-$v" -type f | wc -l) files)"
done
