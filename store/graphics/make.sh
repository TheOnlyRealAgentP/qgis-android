#!/bin/sh
# Draws the store icon and banner. The banner's map is a real sheet made with the app's own tools: map.png is cropped from TP-1.
# Usage: make.sh TP-1-topographic.png
cd "$(dirname "$0")" || exit 1; tmp=$(mktemp -d)
[ -n "$1" ] && ffmpeg -v error -y -i "$1" -vf "crop=1000:753:640:420" map.png
shot() { google-chrome --headless=new --disable-gpu --hide-scrollbars --user-data-dir="$tmp" --allow-file-access-from-files --window-size="$2" --screenshot="$PWD/$1" "file://$PWD/graphics.html?$3" 2>/dev/null; }
shot qtabgis-icon.png 512,512 "kind=icon&color=0F4C5C&name=qTabGIS";     shot qtabgis-lts-icon.png 512,512 "kind=icon&color=5B2A5E&name=qTabGIS"
shot qtabgis-feature.png 1024,500 "kind=feature&color=0F4C5C&name=qTabGIS"; shot qtabgis-lts-feature.png 1024,500 "kind=feature&color=5B2A5E&name=qTabGIS%20LTS"
rm -rf "$tmp"; file ./*.png
