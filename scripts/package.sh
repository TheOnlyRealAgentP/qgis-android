#!/usr/bin/env bash
# Turn a finished build into an installable app.
# Usage: package.sh current|lts [apk|aab]      Result: WORKSPACE/dist/
set -eu
repo=$(cd "$(dirname "$0")/.." && pwd); work=${GIS_WORK:-$(dirname "$repo")}
. "$repo/versions.env"
case $1 in
  current) v=$QGIS_CURRENT id=$APP_ID name=$APP_NAME ;;
  lts)     v=$QGIS_LTS id=$APP_ID.lts name="$APP_NAME LTS" ;;
esac
kind=${2:-apk}
export ANDROID_SDK_ROOT=${ANDROID_SDK_ROOT:-$HOME/Android/Sdk}; export ANDROID_HOME=$ANDROID_SDK_ROOT
export ANDROID_NDK_ROOT=$ANDROID_SDK_ROOT/ndk/$NDK_VERSION
export JAVA_HOME=${QGIS_JAVA_HOME:-$(ls -d "$HOME"/.local/share/jdk/jdk-21* | head -1)} PATH="$work/tools/env/bin:$PATH"
qt=$work/qt/$QT_VERSION/android_arm64_v8a col=$work/build/collect-$v app=$work/build/app-$v
IFS=. read -r a b c <<< "$v"; code=$(( a * 1000000 + b * 10000 + c * 100 + APP_BUILD ))

python3 "$repo/scripts/collect.py" "$work" "$v" "$col"

rm -rf "$app" "$app-src"; mkdir -p "$app/libs/$ANDROID_ABI"; cp -r "$repo/android" "$app-src"
sed -i "s|@APP_ID@|$id|; s|@APP_NAME@|$name|" "$app-src/AndroidManifest.xml" "$app-src/res/values/strings.xml"
# the generated R class takes the application id, which the LTS app does not share with the Java package
[ "$id" = "$APP_ID" ] || sed -i "s|^package .*;|&\nimport $id.R;|" "$app-src/src/io/github/theonlyrealagentp/qtabgis/SetupActivity.java"
[ "$id" = "$APP_ID" ] || cp "$app-src"/lts/drawable/* "$app-src/res/drawable/"      # its own icon, so the two are easy to tell apart
rm -rf "$app-src/lts"
cp "$col/libs/$ANDROID_ABI/libqgis_$ANDROID_ABI.so" "$app/libs/$ANDROID_ABI/"
python3 - "$app-settings.json" <<PY
import json, sys
json.dump({
    "description": "QGIS for Android", "application-binary": "qgis",
    "qt": {"$ANDROID_ABI": "$qt"}, "qtDataDirectory": {"$ANDROID_ABI": "."}, "qtLibExecsDirectory": {"$ANDROID_ABI": "libexec"},
    "qtLibsDirectory": {"$ANDROID_ABI": "lib"}, "qtPluginsDirectory": {"$ANDROID_ABI": "plugins"}, "qtQmlDirectory": {"$ANDROID_ABI": "qml"},
    "sdk": "$ANDROID_SDK_ROOT", "sdkBuildToolsRevision": "$BUILD_TOOLS", "ndk": "$ANDROID_NDK_ROOT", "ndk-host": "linux-x86_64",
    "toolchain-prefix": "llvm", "tool-prefix": "llvm", "toolchain-version": "clang", "useLLVM": True,
    "architectures": {"$ANDROID_ABI": "aarch64-linux-android"},
    "stdcpp-path": "$ANDROID_NDK_ROOT/toolchains/llvm/prebuilt/linux-x86_64/sysroot/usr/lib",
    "android-min-sdk-version": "$ANDROID_MIN_API", "android-target-sdk-version": "$ANDROID_TARGET_API",
    "android-package-name": "$id", "android-app-name": "$name", "android-version-name": "$v", "android-version-code": "$code",
    "android-package-source-directory": "$app-src", "android-legacy-packaging": True,
    "extraPrefixDirs": ["$work/build/qtlibs"], "extraLibraryDirs": ["$col/libs/$ANDROID_ABI"],
    "qml-root-path": "$repo/scripts/qml",
    "qml-importscanner-binary": "$work/qt/$QT_VERSION/gcc_64/libexec/qmlimportscanner", "rcc-binary": "$work/qt/$QT_VERSION/gcc_64/libexec/rcc",
}, open(sys.argv[1], "w"), indent=2)
PY
"$work/qt/$QT_VERSION/gcc_64/bin/androiddeployqt" --input "$app-settings.json" --output "$app" \
  --android-platform "android-$ANDROID_COMPILE_API" --jdk "$JAVA_HOME" --gradle --release --aux-mode
cp -f "$col/libs/$ANDROID_ABI"/*.so "$app/libs/$ANDROID_ABI/"
# --aux-mode stops before the Gradle files, so add Qt's own
cp -r "$qt/src/3rdparty/gradle/." "$app/"; sed -i '/@EXTRA_PROPERTIES@/d' "$app/gradle.properties"
cat >> "$app/gradle.properties" <<PROPS
androidPackageName=$id
androidCompileSdkVersion=android-$ANDROID_COMPILE_API
androidBuildToolsVersion=$BUILD_TOOLS
androidNdkVersion=$NDK_VERSION
qtAndroidDir=$qt/src/android/java
qtMinSdkVersion=$ANDROID_MIN_API
qtTargetSdkVersion=$ANDROID_TARGET_API
qtTargetAbiList=$ANDROID_ABI
qtGradlePluginType=com.android.application
legacyPackaging=true
buildDir=build
PROPS
echo "sdk.dir=$ANDROID_SDK_ROOT" > "$app/local.properties"
mkdir -p "$app/assets"; cp "$col"/assets/* "$app/assets/"

# Your own signing key: made once, kept outside the repository. Losing it means never updating the app again.
keys=$work/keys; if [ ! -e "$keys/release.jks" ]; then
  mkdir -p "$keys"; chmod 700 "$keys"; (umask 077; head -c 24 /dev/urandom | base64 | tr -d '/+=\n' > "$keys/password")
  "$JAVA_HOME/bin/keytool" -genkeypair -keystore "$keys/release.jks" -storepass:file "$keys/password" -keypass:file "$keys/password" \
    -alias release -keyalg RSA -keysize 4096 -validity 20000 -dname "CN=$APP_NAME" 2>/dev/null
fi
cd "$app"; task=$([ "$kind" = aab ] && echo bundleRelease || echo assembleRelease)
if [ "$kind" = aab ]; then      # Play allows 200 MB for the app itself, so the data travels beside it and is installed with it
  mkdir -p desktop_data/src/main/assets; mv assets/desktop.zip desktop_data/src/main/assets/
  echo "include ':desktop_data'" > settings.gradle; echo 'android { assetPacks = [":desktop_data"] }' >> build.gradle
  printf "apply plugin: 'com.android.asset-pack'\nassetPack { packName = 'desktop_data'; dynamicDelivery { deliveryType = 'install-time' } }\n" > desktop_data/build.gradle
fi
nice -n 10 ./gradlew --no-daemon -q "$task"
mkdir -p "$work/dist"; out=$work/dist/$(echo "$name" | tr ' A-Z' '-a-z')-$v
if [ "$kind" = aab ]; then
  cp build/outputs/bundle/release/*.aab "$out.aab"
  "$JAVA_HOME/bin/jarsigner" -keystore "$keys/release.jks" -storepass:file "$keys/password" "$out.aab" release >/dev/null
else
  bt=$ANDROID_SDK_ROOT/build-tools/$BUILD_TOOLS
  "$bt/zipalign" -f -P 16 4 "$(ls build/outputs/apk/release/*.apk | head -1)" "$out.tmp"
  "$bt/apksigner" sign --ks "$keys/release.jks" --ks-pass "file:$keys/password" --out "$out.apk" "$out.tmp"; rm "$out.tmp"
  "$bt/apksigner" verify "$out.apk"
fi
ls -la "$out.$kind"
