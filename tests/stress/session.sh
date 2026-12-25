#!/bin/bash
# session.sh SERIAL APPID HOME [stop|swipe|leave] : unsaved work, app to the background, stopped by Android, started again. auto.py has to be set up (run.sh ... setup).
D="adb -s $1"; A=$2; H=$3; O=${OUT:-.}; mkdir -p "$O"
sh() { $D shell "$@" </dev/null; }
start() { sh monkey -p $A -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1; }
part() { printf "$2HOME, PART = '%s', '%s'\nexec(compile(open(HOME + '/stress/session.py', encoding='utf-8').read(), 'session.py', 'exec'))\n" "$H" $1 > /tmp/ses-$$.py; sh rm -f "'$H/log-session-$1.txt'"; $D push -q /tmp/ses-$$.py "$H/go.py"; rm /tmp/ses-$$.py; }
until_end() { for i in $(seq 1 45); do sleep 2; t=$(sh cat "'$H/log-session-$1.txt'" 2>/dev/null); case $t in *READY*) [ -z "$seen" ] && { seen=1; $D exec-out screencap -p </dev/null > "$O/session-question.png"; };; esac; case $t in *END*) break;; esac; done; echo "$t"; }
part make; sh am force-stop $A; start; until_end make; P=$(sh pidof $A)
[ "$4" = leave ] && sh settings put global always_finish_activities 1
part check '# at once\n'; sh input keyevent HOME; sleep 4; case ${4:-stop} in
  stop) sh am kill $A;;                                              # Android needs the memory
  swipe) for t in $(sh dumpsys activity recents | grep -oE "Task\{[0-9a-f]+ #[0-9]+[^}]*$A" | grep -oE '#[0-9]+' | tr -d '#' | sort -u); do sh am stack remove $t; done;;      # thrown out of the recent apps
  leave) ;;                                                          # "Don't keep activities", set below
esac; sleep 2
[ "$(sh pidof $A)" = "$P" ] && { echo "Android did not stop it, using force-stop"; sh am force-stop $A; }
sh settings put global always_finish_activities 0; start; until_end check; $D exec-out screencap -p </dev/null > "$O/session-after.png"; sh rm -f "'$H/go.py'"
