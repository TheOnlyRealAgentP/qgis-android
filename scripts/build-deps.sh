#!/usr/bin/env bash
# Build the Android libraries in deps/vcpkg.json. Extra arguments go to vcpkg (e.g. --dry-run).
set -eu
repo=$(cd "$(dirname "$0")/.." && pwd); work=${GIS_WORK:-$(dirname "$repo")}
. "$repo/versions.env"
export ANDROID_NDK_HOME=${ANDROID_NDK_HOME:-$HOME/Android/Sdk/ndk/$NDK_VERSION}
export PATH="$work/tools/env/bin:$PATH" VCPKG_DISABLE_METRICS=1
unset CONDA_PREFIX    # GDAL looks for zstd differently inside Conda
export VCPKG_MAX_CONCURRENCY=${JOBS:-10}      # leaves the desktop usable on 16 threads
export VCPKG_DEFAULT_BINARY_CACHE=$work/cache/vcpkg; mkdir -p "$VCPKG_DEFAULT_BINARY_CACHE"
ov=$work/build/overlay-ports; mkdir -p "$ov"  # QField's Android fixes, without its Qt ports
for p in arrow exiv2 expat geos libiconv libpq libspatialindex libspatialite pcre2 poppler snappy sqlite3 thrift tiff; do
  ln -sfn "$work/upstream/QField/vcpkg/ports/$p" "$ov/$p"
done
for p in "$repo"/deps/ports/*/; do ln -sfn "${p%/}" "$ov/$(basename "$p")"; done   # our own fixes win
exec nice -n 10 "$work/tools/vcpkg/vcpkg" install --triplet arm64-android-qgis --host-triplet x64-linux \
  --x-manifest-root="$repo/deps" --x-install-root="$work/build/deps" \
  --overlay-triplets="$repo/deps/triplets" --overlay-ports="$ov" "$@"
