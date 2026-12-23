#!/usr/bin/env bash
# Cross-compile the PyQt6.sip module (plain C) for Android's Python.
set -eu
repo=$(cd "$(dirname "$0")/.." && pwd); work=${GIS_WORK:-$(dirname "$repo")}
. "$repo/versions.env"
cc=$HOME/Android/Sdk/ndk/$NDK_VERSION/toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android$ANDROID_MIN_API-clang
py=$work/build/python-android/prefix pv=${PYTHON_VERSION%.*} src=$(echo "$work"/build/pyqt/pyqt6_sip-*)
out=$work/build/python-site/PyQt6; mkdir -p "$out"
"$cc" -shared -fPIC -O2 -DNDEBUG -I"$py/include/python$pv" "$src"/*.c -L"$py/lib" -lpython$pv \
  -Wl,-z,max-page-size=16384 -Wl,--no-undefined -o "$out/sip.cpython-${pv/./}-aarch64-linux-android.so"
echo "OK $out/sip"
