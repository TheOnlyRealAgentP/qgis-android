#!/bin/sh
# Real screenshots from a tablet: screens.sh ADB_SERIAL OUTPUT_DIR [full]      WAIT=15 for an emulator, which is slower
# With "full" the picture is the whole screen: on a 16:9 screen (adb shell wm size 2560x1440) that is the shape Google Play asks for.
# The app must be in front with its Python console open and the cursor in it. Only the app's own window is kept (no task bar), nothing else is changed.
D="adb -s $1"; out=$2; full=${3:-}; here=$(dirname "$0"); S="/sdcard/Documents/qTabGIS samples"; mkdir -p "$out"
front() { $D shell dumpsys activity activities | grep -m1 topResumedActivity | grep -q io.github.theonlyrealagentp; }
front || { echo "the app is not in front"; exit 1; }
tmp=$(mktemp); sed "s/^WAIT = 3.5 /WAIT = ${WAIT:-3.5} /" "$here/in_app.py" > "$tmp"; $D push "$tmp" "$S/_screens.py" > /dev/null; rm "$tmp"; $D shell "rm -f '$S/_ready' '$S/_taken' '$S/_error'"
$D shell "input text \"exec(open('/sdcard/Documents/qTabGIS%ssamples/_screens.py').read())\"; sleep 1; input keyevent 111; input keyevent 66"
n=0; last=
while [ $n -lt 400 ]; do
  n=$((n + 1)); sleep 0.7; set -- $($D shell "cat '$S/_ready' 2>/dev/null"); name=$1; [ -n "$name" ] && [ "$name" != "$last" ] || continue
  [ "$name" = END ] && break
  front || { echo "stopped: another app is in front"; break; }
  $D exec-out screencap -p > "$out/$name.raw.png"
  if [ -n "$full" ]; then mv "$out/$name.raw.png" "$out/$name.png"
  else ffmpeg -v error -y -i "$out/$name.raw.png" -vf "crop=$2:$3:0:0" "$out/$name.png" && rm "$out/$name.raw.png"; fi; echo "$name"; last=$name; $D shell "touch '$S/_taken'"
done
$D shell "cat '$S/_error' 2>/dev/null; rm -f '$S/_ready' '$S/_taken' '$S/_error' '$S/_screens.py'"
