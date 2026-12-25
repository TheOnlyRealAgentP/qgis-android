#!/bin/sh
# Draws the store icon and banner. The banner's map is a real sheet made with the app's own tools: map.png is cropped from TP-1.
# Usage: make.sh TP-1-topographic.png
cd "$(dirname "$0")" || exit 1; tmp=$(mktemp -d)
[ -n "$1" ] && ffmpeg -v error -y -i "$1" -vf "crop=1000:753:640:420" map.png
shot() { google-chrome --headless=new --disable-gpu --hide-scrollbars --user-data-dir="$tmp" --allow-file-access-from-files --window-size="$2" --screenshot="$PWD/$1" "file://$PWD/graphics.html?$3" 2>/dev/null; }
python3 icons.py "$tmp/icons" qtabgis qtabgis-lts; for n in qtabgis qtabgis-lts; do shot $n-icon.png 512,512 "kind=icon&icon=$tmp/icons/$n-app.svg"; done
shot qtabgis-feature.png 1024,500 "kind=feature&color=2F5D1E&name=qTabGIS&icon=$tmp/icons/qtabgis-app.svg"; shot qtabgis-lts-feature.png 1024,500 "kind=feature&color=17382B&name=qTabGIS%20LTS&icon=$tmp/icons/qtabgis-lts-app.svg"
rm -rf "$tmp"; file ./*.png
