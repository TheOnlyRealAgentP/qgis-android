#!/bin/bash
# life.sh SERIAL APPID [part...] : what Android does to an app, done on purpose. For an emulator: it changes screen size, language of the colors, fonts and network.
# Every part ends with the same question: is it still the same process, in front, and does it draw? Pictures go to $OUT.
D="adb -s $1"; A=$2; shift 2; O=${OUT:-.}; mkdir -p "$O"; T="app=${A##*.}"
case $($D shell getprop ro.boot.qemu </dev/null) in 1*) ;; *) echo "only for an emulator"; exit 1;; esac
sh() { $D shell "$@" </dev/null; }
pid() { sh pidof "$A" | tr -d '\r'; }
start() { sh monkey -p "$A" -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1; }
front() { sh dumpsys activity activities | grep -m1 topResumedActivity | grep -q " $A/"; }
shot() { $D exec-out screencap -p </dev/null > "$O/life-$1.png"; python3 - "$O/life-$1.png" <<'P'
import sys
from PIL import Image
im = Image.open(sys.argv[1]).convert('RGB'); s = im.resize((160, 100)); c = s.getcolors(16001); top = max(n for n, _ in c) / 16000
w, h = im.size; plain = lambda box: len(im.crop(box).getcolors(1 << 24)) < 3            # the program has to reach the right and the lower edge
print(f'{w}x{h}, {len(c)} colors, {top:.0%} the same' + (' BLANK' if len(c) < 12 or top > .97 else '') + (' NOT FILLED' if plain((int(w * .9), 0, w, h)) or plain((0, int(h * .9), w, int(h * .97))) else ''))
P
}
check() { local now; now=$(pid); if [ -z "$now" ]; then echo "FAIL $1: the app is gone"; sh logcat -d -t 400 | grep -E "Fatal signal|FATAL|lowmemorykiller.*$A|am_anr|ANR in" | tail -3; start; sleep ${BOOT:-15}; P=$(pid)
  elif [ "$now" != "$P" ]; then echo "FAIL $1: another process ($P, now $now)"; P=$now
  elif sh dumpsys window | grep -m1 mCurrentFocus | grep -q "Application Not Responding"; then echo "FAIL $1: does not respond"
  else local s; s=$(shot "$1"); [ "$CHECKFILL" = 0 ] && s=${s/NOT FILLED/}; case $s in *BLANK*|*"NOT FILLED"*) echo "FAIL $1: $s";; *) echo "ok   $1: $s";; esac; fi; }
part() { case $1 in
  rotate) sh settings put system accelerometer_rotation 0; for r in 1 0 3 0 1 0; do sh settings put system user_rotation $r; sleep 2; done; check rotate;;
  home) for i in 1 2 3 4 5 6; do sh input keyevent HOME; sleep .7; start; sleep 1.3; done; check home;;
  recents) for i in 1 2 3; do sh input keyevent APP_SWITCH; sleep 1; sh input keyevent APP_SWITCH; sleep 1.5; done; front || start; sleep 2; check recents;;
  screenoff) for i in 1 2 3; do sh input keyevent SLEEP; sleep 1; sh input keyevent WAKEUP; sh wm dismiss-keyguard; sleep 1.5; done; check screenoff;;
  dark) sh cmd uimode night yes >/dev/null; sleep 2; check dark; sh cmd uimode night no >/dev/null; sleep 2; check light;;
  font) for f in 1.3 2.0 1.0; do sh settings put system font_scale $f; sleep 2.5; check "font-$f"; done;;
  size) for s in 1280x800@213 1920x1200@240 1080x2340@420 2000x1200@320; do sh wm size ${s%@*}; sh wm density ${s#*@}; sleep 4; front || start; sleep 1; check "size-$s"; done; sh wm size reset; sh wm density reset; sleep 3; check size-back;;
  memory) for l in RUNNING_MODERATE RUNNING_LOW RUNNING_CRITICAL; do sh am send-trim-memory "$A" $l; sleep .5; done; check memory;;
  offline) sh cmd connectivity airplane-mode enable; sleep 2; check offline; sh cmd connectivity airplane-mode disable; sleep 1; check online;;
  bold) for w in 300 0; do sh settings put secure font_weight_adjustment $w; sleep 3; check "bold-$w"; done;;
  language) for l in de-DE ar-EG en-US; do sh cmd locale set-app-locales "$A" --user 0 --locales $l; sleep 3; check "language-$l"; done;;
  window) task=$(sh dumpsys activity recents | grep -m1 -oE "Task\{[0-9a-f]+ #[0-9]+[^}]*$A" | grep -oE '#[0-9]+' | tr -d '#')      # a window among others, made smaller and larger
      sh am start --windowingMode 5 -n "$A/io.github.theonlyrealagentp.qtabgis.DesktopActivity" >/dev/null 2>&1; sleep 3; for b in "100 100 1500 1100" "300 200 1300 1500" "0 0 2560 1500"; do sh am task resize $task $b >/dev/null 2>&1; sleep 3; CHECKFILL=0 check "window-${b// /_}"; done; sh am start --windowingMode 1 -n "$A/io.github.theonlyrealagentp.qtabgis.DesktopActivity" >/dev/null 2>&1; sleep 3; check window-back;;
  start) for t in 0.4 1 1.5 2 2.5 3 3.5 4 5 6 8 10; do sh am force-stop "$A"; start; sleep $t; done; sh am force-stop "$A"; start; sleep ${BOOT:-15}; P=$(pid); check start;;   # stopped at every moment of the start
  back) for i in 1 2 3 4 5; do sh input keyevent BACK; sleep .3; done; check back;;
  monkey) for n in $(seq 1 ${ROUNDS:-8}); do      # in short rounds, with Back in between: else it sits in one window for ever
      sh monkey -p "$A" --throttle 25 --pct-syskeys 0 --pct-appswitch 0 --pct-anyevent 0 -s $((${SEED:-7} * 100 + n)) ${EVENTS:-400} 2>&1 | grep -E "CRASH|ANR|aborted"
      front || start; check "monkey-${SEED:-7}-$n"; for k in 1 2 3 4; do sh input keyevent BACK; sleep .3; done; done;;
  esac; }
P=$(pid); [ -n "$P" ] && front || { start; sleep ${BOOT:-15}; P=$(pid); }
sh logcat -c; for p in "${@:-rotate home recents screenoff dark font bold language size memory offline back start}"; do for q in $p; do part $q; done; done
sh logcat -d | grep -E "Fatal signal|FATAL EXCEPTION|ANR in $A" | head -5
