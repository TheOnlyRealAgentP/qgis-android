#!/usr/bin/env bash
# Build the Qt add-on libraries QGIS needs, against the prebuilt Qt for Android.
# Usage: build-qt-libs.sh qtkeychain|qscintilla|qca|qwt|qtforandroid ...
set -eu
repo=$(cd "$(dirname "$0")/.." && pwd); work=${GIS_WORK:-$(dirname "$repo")}
. "$repo/versions.env"
export ANDROID_SDK_ROOT=${ANDROID_SDK_ROOT:-$HOME/Android/Sdk}
export ANDROID_NDK_ROOT=$ANDROID_SDK_ROOT/ndk/$NDK_VERSION
export PATH="$work/tools/env/bin:$PATH"
qt=$work/qt/$QT_VERSION/android_arm64_v8a host=$work/qt/$QT_VERSION/gcc_64
deps=$work/build/deps/arm64-android-qgis out=$work/build/qtlibs bld=$work/build/qtlibs-build
jobs=${JOBS:-5}; mkdir -p "$out" "$bld" "$work/downloads"

get() { # name url sha512 -> unpacked in $bld/name-src
  local f=$work/downloads/$1.tar.gz
  "$(dirname "$0")/fetch.sh" "$2" "$f"
  echo "$3  $f" | sha512sum -c --quiet - || { echo "bad checksum: $f"; exit 1; }
  rm -rf "$bld/$1-src"; mkdir -p "$bld/$1-src"; tar -xzf "$f" -C "$bld/$1-src" --strip-components=1
}
cm() { # source build-dir options...
  local s=$1 b=$2; shift 2
  "$qt/bin/qt-cmake" -S "$s" -B "$b" -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$out" \
    -DQT_HOST_PATH="$host" -DANDROID_SDK_ROOT="$ANDROID_SDK_ROOT" -DANDROID_NDK_ROOT="$ANDROID_NDK_ROOT" \
    -DANDROID_ABI="$ANDROID_ABI" -DANDROID_PLATFORM="android-$ANDROID_MIN_API" -DCMAKE_FIND_ROOT_PATH="$out;$deps;$qt" \
    -DCMAKE_SHARED_LINKER_FLAGS=-Wl,-z,max-page-size=16384 "$@"
  nice -n 10 cmake --build "$b" -j "$jobs"; cmake --install "$b"
}

qtkeychain() {
  get qtkeychain-0.17.0 https://github.com/frankosterfeld/qtkeychain/archive/0.17.0.tar.gz 7a9c6a4f5b19c36283c18b426ee057e08250266411eaa7012af54d2453b9a91edcfba17be2508405fab9b42732bc33202fc708cc59f2ee9e650d978782e49703
  cm "$bld/qtkeychain-0.17.0-src" "$bld/qtkeychain" -DBUILD_WITH_QT5=OFF -DBUILD_WITH_QT6=ON -DBUILD_TEST_APPLICATION=OFF \
    -DBUILD_TESTING=OFF -DBUILD_TRANSLATIONS=OFF -DBUILD_SHARED_LIBS=ON
}
qscintilla() {
  get QScintilla-2.14.1 https://www.riverbankcomputing.com/static/Downloads/QScintilla/2.14.1/QScintilla_src-2.14.1.tar.gz 19e2f9e0a14947501c575018df368d24eb7f8c74e74faa5246db36415bf28dc0beee507ed0e73107c02b36a99bbaf55f0ef3349f479d2332e1b92b2c4a32788a
  for p in "$repo"/patches/qscintilla/*.patch; do patch -p1 -f -F0 -d "$bld/QScintilla-2.14.1-src" < "$p"; done
  mkdir -p "$bld/qscintilla"; cd "$bld/qscintilla"
  "$qt/bin/qmake" "$bld/QScintilla-2.14.1-src/src/qscintilla.pro" CONFIG+=release ANDROID_ABIS="$ANDROID_ABI" \
    QMAKE_LFLAGS+=-Wl,-z,max-page-size=16384
  nice -n 10 make -j "$jobs"
  mkdir -p "$out/include" "$out/lib"; cp -r "$bld/QScintilla-2.14.1-src/src/Qsci" "$out/include/"; cp libqscintilla2_qt6*.so "$out/lib/"
}
qca() {
  [ -e "$deps/lib/libssl.so" ] || [ -e "$deps/lib/libssl.a" ] || { echo "qca needs OpenSSL from build-deps.sh first"; exit 1; }
  get qca-2.3.10 https://github.com/KDE/qca/archive/v2.3.10.tar.gz 21bbc483f78d8c6b99bf2a4375db6a1bcc8a1a16df01e2295dc6a5b43fa27ccbef39114ee33d456071f712a00aca0ab3bc1bf767df82333c2f98ea35f7d35b45
  # Android can't discover the OpenSSL plugin as a loose file, so it goes inside libqca.so and registers itself.
  # One shared library, not a static one: every QGIS library has to see the same QCA.
  cm "$bld/qca-2.3.10-src" "$bld/qca" -DBUILD_WITH_QT6=ON -DBUILD_TESTS=OFF -DBUILD_TOOLS=OFF -DBUILD_PLUGINS=ossl \
    -DBUILD_SHARED_LIBS=OFF -DCMAKE_POSITION_INDEPENDENT_CODE=ON -DQCA_SUFFIX=OFF -DOPENSSL_ROOT_DIR="$deps"
  printf '#include <QtPlugin>\nQ_IMPORT_PLUGIN(opensslPlugin)\n' > "$bld/qca/import.cpp"
  "$ANDROID_NDK_ROOT"/toolchains/llvm/prebuilt/linux-x86_64/bin/clang++ --target=aarch64-linux-android"$ANDROID_MIN_API" -std=c++17 -O2 \
    -shared -fPIC -Wl,-soname,libqca.so -Wl,-z,max-page-size=16384 -Wl,--no-undefined -I"$qt/include" -I"$qt/include/QtCore" "$bld/qca/import.cpp" \
    -Wl,--whole-archive "$out/lib/libqca.a" "$out/lib/qca/crypto/libqca-ossl.a" -Wl,--no-whole-archive \
    -L"$qt/lib" -lQt6Core5Compat_"$ANDROID_ABI" -lQt6Core_"$ANDROID_ABI" -L"$deps/lib" -lssl -lcrypto -o "$out/lib/libqca.so"
  rm "$out/lib/libqca.a"
}
qwt() {   # only the LTS needs it: the current QGIS carries this same Qwt inside its own source
  local s=$work/src/qgis-$QGIS_CURRENT/external/qwt-6.3.0 b=$bld/qwt; mkdir -p "$b"
  cp "$repo/deps/qwt/CMakeLists.txt" "$b/"; cm "$b" "$b/build" -DQWT_SOURCE="$s"
}
qtforandroid() {   # Qt's own Android platform plugin with our patch, nothing else of Qt is rebuilt
  local f=$work/downloads/qtbase-$QT_VERSION.tar.xz s=$bld/qtbase-src top=qtbase-everywhere-src-$QT_VERSION
  "$(dirname "$0")/fetch.sh" "https://download.qt.io/official_releases/qt/${QT_VERSION%.*}/$QT_VERSION/submodules/$top.tar.xz" "$f"
  echo "46de0710b594945a5d446ae44354daa386141c6903c53781b2ca547bc62f8f8f  $f" | sha256sum -c --quiet -
  rm -rf "$s"; mkdir -p "$s"
  tar -xJf "$f" -C "$s" --strip-components=1 "$top/src/plugins/platforms/android" "$top/src/3rdparty/android"
  for p in "$repo"/patches/qtbase/*.patch; do patch -p1 -f -F0 -d "$s" < "$p"; done
  cm "$repo/deps/qtforandroid" "$bld/qtforandroid" -DPLUGIN_SOURCE="$s/src/plugins/platforms/android" -DANDROID_3RDPARTY="$s/src/3rdparty/android"
}
for t in "$@"; do "$t"; echo "OK $t"; done
