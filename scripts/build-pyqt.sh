#!/usr/bin/env bash
# Cross-compile one PyQt package for Android. Usage: build-pyqt.sh PACKAGE_DIR_PREFIX [configure]
#   e.g. build-pyqt.sh pyqt6-6      (with "configure", stop before compiling)
set -eu
repo=$(cd "$(dirname "$0")/.." && pwd); work=${GIS_WORK:-$(dirname "$repo")}
. "$repo/versions.env"
export ANDROID_SDK_ROOT=${ANDROID_SDK_ROOT:-$HOME/Android/Sdk}
export ANDROID_NDK_ROOT=$ANDROID_SDK_ROOT/ndk/$NDK_VERSION PATH="$work/tools/env/bin:$PATH"
export PYQT_QT=$work/qt/$QT_VERSION/android_arm64_v8a
export PYQT_CXX=$ANDROID_NDK_ROOT/toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android$ANDROID_MIN_API-clang++
py=$work/build/python-android/prefix pv=${PYTHON_VERSION%.*}
src=$(ls -d "$work"/build/pyqt/$1*/ | head -1); src=${src%/}; cd "$src"
[ -e pyproject.toml.orig ] || cp pyproject.toml pyproject.toml.orig
cp pyproject.toml.orig pyproject.toml
python3 - "$py/include/python$pv" "$pv" "$ANDROID_ABI" "$work/build/python-site" <<'PY'
import re, sys
inc, pv, abi, site = sys.argv[1:]
s = open('pyproject.toml').read()
extra = (f'py-include-dir = "{inc}"\npy-major-version = {pv.split(".")[0]}\npy-minor-version = {pv.split(".")[1]}\n'
         f'android-abis = ["{abi}"]\n')
if '[tool.sip.project]' in s:
    s = s.replace('[tool.sip.project]\n', '[tool.sip.project]\n' + extra, 1)
else:
    s += '\n[tool.sip.project]\n' + extra
open('pyproject.toml', 'w').write(s)
PY
args=(--qmake "$PYQT_QT/bin/qmake" --target-dir "$work/build/python-site" --build-dir "$src/build-android" --no-make
      --qmake-setting "LIBS += -L$py/lib -lpython$pv" --qmake-setting "QMAKE_LFLAGS += -Wl,-z,max-page-size=16384"
      --qmake-setting "DEFINES += GL_RGBA8=0x8058"   # missing from Android's GLES 2 headers
      --qmake-setting "INCLUDEPATH += $work/build/qtlibs/include" --qmake-setting "LIBS += -L$work/build/qtlibs/lib")
case $1 in pyqt6-6*) args+=(--confirm-license --no-designer-plugin --no-qml-plugin --no-dbus-python --no-tools --qt-shared
  --disable QtBluetooth --disable QtNfc --disable QtDesigner --disable QtHelp --disable QtDBus --disable QtRemoteObjects
  --disable QtSpatialAudio --disable QtTextToSpeech --disable QtQuick3D);; esac
python3 "$repo/scripts/pyqt_android.py" "${args[@]}"
[ "${2:-}" = configure ] && exit 0
nice -n 10 make -C "$src/build-android" -j "${JOBS:-5}"
echo "OK $1"
