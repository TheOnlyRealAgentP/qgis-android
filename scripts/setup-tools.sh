#!/usr/bin/env bash
# Build tools and prebuilt Qt, all inside the workspace: nothing is installed system-wide.
set -u
repo=$(cd "$(dirname "$0")/.." && pwd); work=${GIS_WORK:-$(dirname "$repo")}
. "$repo/versions.env"
export CONDA_PKGS_DIRS=$work/cache/conda-pkgs; mkdir -p "$CONDA_PKGS_DIRS" "$work/logs" "$work/tools" "$work/qt"
env=$work/tools/env; conda=${CONDA:-$HOME/miniconda3/bin/conda}
retry() { local n=$1; shift; for i in $(seq 1 "$n"); do "$@" && return 0; echo "retry $i: $1"; sleep 8; done; return 1; }

if [ ! -x "$env/bin/autoconf" ]; then
  retry 6 "$conda" create -y -q -p "$env" --override-channels -c conda-forge python=3.13 cmake ninja meson \
    autoconf automake libtool autoconf-archive pkg-config nasm patchelf gperf m4 || exit 1
fi
[ -x "$env/bin/aqt" ] || retry 6 "$env/bin/python" -m pip install -q --retries 10 aqtinstall 'sip>=6.10' PyQt-builder || exit 1
# QGIS's CMake wants the build-side Python to match the one it compiles against.
hostpy=$work/tools/hostpy
[ -x "$hostpy/bin/python" ] || retry 6 "$conda" create -y -q -p "$hostpy" --override-channels -c conda-forge "python=${PYTHON_VERSION%.*}" pip || exit 1
[ -x "$hostpy/bin/pyuic6" ] || retry 6 "$hostpy/bin/python" -m pip install -q --retries 10 'sip>=6.10' PyQt-builder PyQt6==6.11.0 PyQt6-QScintilla==2.14.1 || exit 1
echo "OK tools"

mods="qtpositioning qtmultimedia qtserialport qtcharts qt3d qtimageformats qtwebsockets qtshadertools qtconnectivity qtsensors qtlocation qtwebview qtquick3d qt5compat qtwebchannel qtscxml"
cd "$work/qt"
[ -d "$QT_VERSION/gcc_64" ]            || retry 8 "$env/bin/aqt" install-qt linux desktop "$QT_VERSION" linux_gcc_64 -m $mods || exit 1
[ -d "$QT_VERSION/android_arm64_v8a" ] || retry 8 "$env/bin/aqt" install-qt all_os android "$QT_VERSION" android_arm64_v8a -m $mods || exit 1
echo "OK qt $QT_VERSION: $(ls "$QT_VERSION" | tr '\n' ' ')"
