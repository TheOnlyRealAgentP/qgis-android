#!/usr/bin/env bash
# Python packages that desktop QGIS installs alongside itself. Usage: build-python-packages.sh pure|numpy|psycopg2|yaml|lxml|osgeo ...
set -eu
repo=$(cd "$(dirname "$0")/.." && pwd); work=${GIS_WORK:-$(dirname "$repo")}
. "$repo/versions.env"
out=$work/build/python-pure host=$work/tools/hostpy pv=${PYTHON_VERSION%.*} dl=$work/downloads/py
py=$work/build/python-android/prefix deps=$work/build/deps/arm64-android-qgis
bin=$HOME/Android/Sdk/ndk/$NDK_VERSION/toolchains/llvm/prebuilt/linux-x86_64/bin
suffix=.cpython-${pv/./}-aarch64-linux-android.so
mkdir -p "$out" "$dl"

pure() {   # no compiled code, or an Android build on PyPI
  "$host/bin/python" -m pip install -q --upgrade --no-compile --target "$out" --only-binary=:all: --implementation cp \
    --python-version "$pv" --abi "cp${pv/./}" --platform "android_24_arm64_v8a" --platform any --no-deps \
    -r "$repo/deps/python-packages.txt"
}
cibw() {   # sdist name, version, build settings
  local d=$work/build/cibw/$1; mkdir -p "$d" "$work/tools/sdk/ndk"
  # A private SDK folder: cibuildwheel would otherwise install another NDK into yours.
  for x in build-tools platforms platform-tools cmdline-tools licenses; do ln -sfn "$HOME/Android/Sdk/$x" "$work/tools/sdk/$x"; done
  local want; want=$(sed -n 's/^ndk_version=//p' "$work/build/python-android/android-env.sh")
  ln -sfn "$HOME/Android/Sdk/ndk/$NDK_VERSION" "$work/tools/sdk/ndk/$want"
  "$host/bin/python" -m pip install -q cibuildwheel
  "$host/bin/python" -m pip download -q --no-deps --no-binary=:all: --no-build-isolation -d "$dl" "$1==$2" 2>/dev/null || \
    "$repo/scripts/sdist.py" "$1" "$2" "$dl"
  rm -rf "$d/src"; mkdir -p "$d/src"; tar -xzf "$(ls "$dl/$1-$2".tar.gz)" -C "$d/src" --strip-components=1
  (cd "$d/src" && ANDROID_HOME=$work/tools/sdk CIBW_BUILD="cp${pv/./}-android_arm64_v8a" CIBW_TEST_SKIP='*' CIBW_BEFORE_BUILD_ANDROID=true \
     CIBW_CONFIG_SETTINGS_ANDROID="$3" CIBW_ENVIRONMENT_ANDROID="LDFLAGS='-Wl,-z,max-page-size=16384'" \
     nice -n 10 "$host/bin/python" -m cibuildwheel --platform android --archs arm64_v8a --output-dir "$d/dist" .)
  "$host/bin/python" -m zipfile -e "$d"/dist/*.whl "$out"
  # Everything in the app must share one C++ runtime, so point these at it instead of the wheel's private copy.
  local f; for f in "$out/$1.libs"/libc++_shared-*.so; do
    find "$out/$1" -name '*.so' -exec "$work/tools/env/bin/patchelf" --replace-needed "$(basename "$f")" libc++_shared.so {} +; done
  rm -rf "$out/$1.libs"
}
numpy() { cibw numpy 2.5.5 "setup-args=-Dallow-noblas=true setup-args=-Dblas=none setup-args=-Dlapack=none setup-args=--cross-file=$repo/deps/numpy-android.ini"; }   # uses NumPy's built-in lapack_lite
psycopg2() {
  local s=$work/build/psycopg2; "$repo/scripts/sdist.py" psycopg2 2.9.13 "$dl"
  rm -rf "$s"; mkdir -p "$s" "$out/psycopg2"; tar -xzf "$dl/psycopg2-2.9.13.tar.gz" -C "$s" --strip-components=1
  local src=(); for f in "$s"/psycopg/*.c; do case $f in */typecast_*) ;; *) src+=("$f");; esac; done   # typecast.c includes those
  "$bin/aarch64-linux-android$ANDROID_MIN_API-clang" -shared -fPIC -O2 -DNDEBUG -DPSYCOPG_VERSION='"2.9.13 (dt dec pq3 ext lo64)"' \
    -DPG_VERSION_NUM=180004 -DHAVE_LO64=1 -I"$s" -I"$py/include/python$pv" -I"$deps/include" -I"$deps/include/postgresql/server" "${src[@]}" \
    -L"$py/lib" -lpython$pv -L"$deps/lib" -lpq -Wl,-z,max-page-size=16384 -Wl,--no-undefined -o "$out/psycopg2/_psycopg$suffix"
  cp "$s"/lib/*.py "$out/psycopg2/"
}
yaml() {   # its optional C half only makes it faster
  local s=$work/build/pyyaml; "$repo/scripts/sdist.py" pyyaml 6.0.5 "$dl"
  rm -rf "$s"; mkdir -p "$s"; tar -xzf "$dl/pyyaml-6.0.5.tar.gz" -C "$s" --strip-components=1; cp -r "$s/lib/yaml" "$out/"
}
lxml() {   # OWSLib, and so MetaSearch, reads XML with it
  local s=$work/build/lxml x=$work/build/libxslt v=1.1.45 u=https://download.gnome.org/sources/libxslt/1.1; mkdir -p "$x"
  "$repo/scripts/fetch.sh" "$u/libxslt-$v.tar.xz" "$dl/libxslt-$v.tar.xz"; "$repo/scripts/fetch.sh" "$u/libxslt-$v.sha256sum" "$dl/libxslt-$v.sha256sum"
  (cd "$dl" && grep "libxslt-$v.tar.xz" "libxslt-$v.sha256sum" | sha256sum -c --quiet -)
  rm -rf "$x/src" "$x/build"; mkdir "$x/src"; tar -xJf "$dl/libxslt-$v.tar.xz" -C "$x/src" --strip-components=1
  "$work/tools/env/bin/cmake" -S "$x/src" -B "$x/build" -G Ninja -DCMAKE_MAKE_PROGRAM="$work/tools/env/bin/ninja" -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_TOOLCHAIN_FILE="$HOME/Android/Sdk/ndk/$NDK_VERSION/build/cmake/android.toolchain.cmake" -DANDROID_ABI="$ANDROID_ABI" \
    -DANDROID_PLATFORM="android-$ANDROID_MIN_API" -DCMAKE_FIND_ROOT_PATH="$deps" -DCMAKE_PREFIX_PATH="$deps" -DCMAKE_INSTALL_PREFIX="$x/out" \
    -DBUILD_SHARED_LIBS=OFF -DCMAKE_POSITION_INDEPENDENT_CODE=ON -DLIBXSLT_WITH_PYTHON=OFF -DLIBXSLT_WITH_TESTS=OFF -DLIBXSLT_WITH_PROGRAMS=OFF
  nice -n 10 "$work/tools/env/bin/cmake" --build "$x/build" -j 6; "$work/tools/env/bin/cmake" --install "$x/build" > /dev/null
  "$repo/scripts/sdist.py" lxml 6.2.1 "$dl"; rm -rf "$s"; mkdir -p "$s"; tar -xzf "$dl/lxml-6.2.1.tar.gz" -C "$s" --strip-components=1
  mkdir -p "$out/lxml"; (cd "$s/src/lxml" && find . -name '*.py' -o -name '*.rng' -o -name '*.xsl' | cpio -pdm --quiet "$out/lxml")
  local m; for m in etree objectify sax builder _elementpath html/diff html/_difflib; do
    "$bin/aarch64-linux-android$ANDROID_MIN_API-clang" -shared -fPIC -O2 -DNDEBUG -w -DCYTHON_CLINE_IN_TRACEBACK=0 -I"$py/include/python$pv" \
      -I"$s/src" -I"$s/src/lxml/includes" -I"$x/out/include" -I"$deps/include/libxml2" -I"$deps/include" "$s/src/lxml/$m.c" \
      -L"$x/out/lib" -lexslt -lxslt -L"$deps/lib" -lxml2 -L"$py/lib" -lpython$pv -lm -Wl,-z,max-page-size=16384 -Wl,--no-undefined \
      -o "$out/lxml/$m$suffix"
  done
}
osgeo() {  # GDAL's own Python module; the release tarball carries the generated wrappers
  local v; v=$(sed -n 's/^#[ ]*define GDAL_RELEASE_NAME *"\(.*\)"/\1/p' "$deps/include/gdal_version.h")
  local s=$work/build/osgeo; "$repo/scripts/sdist.py" gdal "$v" "$dl"
  rm -rf "$s"; mkdir -p "$s" "$out/osgeo"; tar -xzf "$dl/gdal-$v.tar.gz" -C "$s" --strip-components=1
  local np; np=$out/numpy/_core/include
  for w in gdal:gdal_wrap.cpp gdalconst:gdalconst_wrap.c osr:osr_wrap.cpp ogr:ogr_wrap.cpp gnm:gnm_wrap.cpp gdal_array:gdal_array_wrap.cpp; do
    "$bin/aarch64-linux-android$ANDROID_MIN_API-clang++" $([ "${w##*.}" = c ] && echo -xc) -shared -fPIC -O2 -DNDEBUG -w -DSWIG_PYTHON_SILENT_MEMLEAK \
      -I"$py/include/python$pv" -I"$np" -I"$deps/include" "$s/extensions/${w#*:}" -xnone -L"$py/lib" -lpython$pv -L"$deps/lib" -lgdal \
      -Wl,-z,max-page-size=16384 -o "$out/osgeo/_${w%%:*}$suffix"
  done
  cp "$s"/osgeo/*.py "$out/osgeo/"; cp -r "$s/gdal-utils/osgeo_utils" "$out/"
}
for t in "$@"; do "$t"; echo "OK $t"; done
