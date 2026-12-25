#!/usr/bin/env bash
# Patch, configure and compile QGIS desktop for Android.
# Usage: build-qgis.sh current|lts [patch|configure|build]     (default: all three)
set -eu
repo=$(cd "$(dirname "$0")/.." && pwd); work=${GIS_WORK:-$(dirname "$repo")}
. "$repo/versions.env"
case $1 in current) v=$QGIS_CURRENT;; lts) v=$QGIS_LTS;; *) echo "current or lts?"; exit 2;; esac
step=${2:-all}
export ANDROID_SDK_ROOT=${ANDROID_SDK_ROOT:-$HOME/Android/Sdk}
export ANDROID_NDK_ROOT=$ANDROID_SDK_ROOT/ndk/$NDK_VERSION PATH="$work/tools/env/bin:$PATH"
src=$work/src/qgis-$v bld=$work/build/qgis-$v out=$work/build/qgis-$v-install
qt=$work/qt/$QT_VERSION/android_arm64_v8a deps=$work/build/deps/arm64-android-qgis
libs=$work/build/qtlibs py=$work/build/python-android/prefix host=$work/tools/hostpy pv=${PYTHON_VERSION%.*}

if [ "$step" = patch ] || [ "$step" = all ]; then
  for p in "$repo"/patches/common/*.patch "$repo/patches/qgis-${v%.*}"/*.patch; do
    [ -e "$p" ] || continue
    id="$(basename "$p") $(sha256sum < "$p" | cut -c1-16)"
    grep -qxF "$id" "$src/.android-patches" 2>/dev/null && continue
    if grep -q "^$(basename "$p") " "$src/.android-patches" 2>/dev/null; then
      echo "$(basename "$p") changed since it was applied: unpack qgis-$v again"; exit 1; fi
    echo "patch $(basename "$p")"; patch -p1 -f -F0 -d "$src" < "$p"; echo "$id" >> "$src/.android-patches"
  done
  # whole new source files: src/ for both versions (patch 0012 calls them), lts/ for the LTS only (0013)
  add() { (cd "$1" && find . -type f -not -path './lts/*' | sed 's|^\./||') | while read -r f; do
    cmp -s "$1/$f" "$src/$f" || { echo "add $f"; cp "$1/$f" "$src/$f"; }; done; }
  add "$repo/qgis-additions"
  case $v in 3.*) add "$repo/qgis-additions/lts";; esac
fi

if [ "$step" = configure ] || [ "$step" = all ]; then
  # -ffp-contract=off: ARM compilers join "a * b + c" into one step that rounds once. Desktop QGIS rounds twice, and tools
  # like slope, relief or random points should give the same numbers here (tests/stress checks that).
  # sip has to read the Android PyQt6 description, not the laptop's, which has X11 and Wayland parts
  hb=$(echo "$host"/lib/python$pv/site-packages/PyQt6)/bindings
  [ -e "$hb.host" ] || mv "$hb" "$hb.host"; rm -rf "$hb"; cp -r "$work/build/python-site/PyQt6/bindings" "$hb"
  extra=(); case $v in 3.*) extra+=(-DBUILD_WITH_QT6=ON -DWITH_QTWEBKIT=OFF);; esac
  "$qt/bin/qt-cmake" -S "$src" -B "$bld" -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$out" \
    -DQT_HOST_PATH="$work/qt/$QT_VERSION/gcc_64" -DANDROID_SDK_ROOT="$ANDROID_SDK_ROOT" -DANDROID_NDK_ROOT="$ANDROID_NDK_ROOT" \
    -DANDROID_ABI="$ANDROID_ABI" -DANDROID_PLATFORM="android-$ANDROID_MIN_API" \
    -DCMAKE_PREFIX_PATH="$libs;$deps" -DCMAKE_FIND_ROOT_PATH="$libs;$deps;$qt" \
    -DCMAKE_C_FLAGS=-ffp-contract=off -DCMAKE_CXX_FLAGS=-ffp-contract=off \
    -DCMAKE_SHARED_LINKER_FLAGS=-Wl,-z,max-page-size=16384 -DCMAKE_MODULE_LINKER_FLAGS=-Wl,-z,max-page-size=16384 \
    -DPKG_CONFIG_EXECUTABLE="$work/tools/env/bin/pkg-config" -DFLEX_EXECUTABLE=/usr/bin/flex -DBISON_EXECUTABLE=/usr/bin/bison \
    -DPython_CROSSCOMPILING_EMULATOR=/usr/bin/env -DPython_EXECUTABLE="$host/bin/python" -DPython_INCLUDE_DIR="$py/include/python$pv" -DPython_LIBRARY="$py/lib/libpython$pv.so" \
    -DSIP_BUILD_EXECUTABLE="$host/bin/sip-build" -DQMAKE_EXECUTABLE="$qt/bin/qmake" \
    -DProtobuf_PROTOC_EXECUTABLE="$work/build/deps/x64-linux/tools/protobuf/protoc" \
    -DNATIVE_CRSSYNC_BIN=/usr/bin/true -DENABLE_TESTS=OFF -DUSE_CCACHE=OFF -DUSE_OPENCL=OFF \
    -DWITH_DESKTOP=ON -DWITH_GUI=ON -DWITH_3D=ON -DWITH_PYTHON=ON -DWITH_BINDINGS=ON -DWITH_PDAL=ON -DWITH_EPT=ON -DWITH_COPC=ON \
    -DWITH_DRACO=ON -DWITH_SPATIALITE=ON -DWITH_POSTGRESQL=ON -DWITH_AUTH=ON -DWITH_QTPRINTER=ON -DWITH_QTSERIALPORT=ON \
    -DWITH_QTPOSITIONING=ON -DWITH_QGIS_PROCESS=ON -DWITH_INTERNAL_QWT=ON -DWITH_QTWEBENGINE=OFF -DWITH_GRASS8=OFF -DWITH_GRASS7=OFF -DWITH_WAYLAND=OFF \
    "${extra[@]}"
fi

if [ "$step" = build ] || [ "$step" = all ]; then
  nice -n 10 cmake --build "$bld" -j "${JOBS:-8}" -- -k 0
  cmake --install "$bld" >/dev/null && echo "OK qgis $v"
fi
