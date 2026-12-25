#!/usr/bin/env bash
# Turn an edit script into patches: make-patch.sh NAME EDIT.py FILE...
# Runs EDIT.py on copies of FILE from both QGIS versions and writes patches/common/NAME.patch when the
# result fits both, otherwise one patch per version.
set -eu
repo=$(cd "$(dirname "$0")/.." && pwd); work=${GIS_WORK:-$(dirname "$repo")}; . "$repo/versions.env"
name=$1 edit=$(realpath "$2"); shift 2
t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
for v in "$QGIS_CURRENT" "$QGIS_LTS"; do
  files=(); for f in "$@"; do [ -e "$work/src/qgis-$v/$f" ] && files+=("$f"); done      # some files live elsewhere in one version
  for f in "${files[@]}"; do for s in a b; do mkdir -p "$t/$v/$s/$(dirname "$f")"; cp "$work/src/qgis-$v/$f" "$t/$v/$s/$f"; done; done
  (cd "$t/$v/b" && python3 "$edit" "${files[@]}")
  (cd "$t/$v" && diff -u -r a b | grep -v '^diff ' | sed -E 's/^(---|\+\+\+) ([^\t]+)\t.*/\1 \2/' > p.patch) || true
  [ -s "$t/$v/p.patch" ] || { echo "no change for $v"; exit 1; }
done
if patch -p1 --dry-run -s -f -F0 -d "$work/src/qgis-$QGIS_LTS" < "$t/$QGIS_CURRENT/p.patch" >/dev/null 2>&1; then
  cp "$t/$QGIS_CURRENT/p.patch" "$repo/patches/common/$name.patch"; echo "common/$name.patch"
else
  cp "$t/$QGIS_CURRENT/p.patch" "$repo/patches/qgis-${QGIS_CURRENT%.*}/$name.patch"
  cp "$t/$QGIS_LTS/p.patch" "$repo/patches/qgis-${QGIS_LTS%.*}/$name.patch"; echo "one $name.patch per version"
fi
echo "now run build-qgis.sh current|lts patch"
