#!/bin/bash
# run.sh SERIAL APPID STAGE HOME : runs one stage in the app that is in front, starts the app again after a crash, prints a summary.
# HOME is a folder on the device's shared storage that holds stress/ (these files), src/ and testdata/ (from QGIS's own source).
D="adb -s $1"; A=$2; STAGE=$3; H=$4; O=${OUT:-.}; mkdir -p "$O"; N=$STAGE${RETRY:+-retry}; L="$H/log-$N-${A##*.}.txt"; MAX=${MAX:-55}
front() { $D shell dumpsys activity activities 2>/dev/null | grep -m1 topResumedActivity | grep -q " $A/"; }
type_line() { python3 - "$1" <<'P' | $D shell
import sys
for c in sys.argv[1]: print("input text '%s' </dev/null; sleep 0.05" % {' ': '%s', "'": "'\\''"}.get(c, c))
print('sleep 0.4; input keyevent 111 </dev/null; sleep 0.3; input keyevent 66 </dev/null')
P
}
begin() {   # write what to run, then start the app fresh: auto.py's startup file picks it up
  printf "STAGE, HOME, LOG, RETRY = '%s', '%s', '%s', '%s'\nexec(compile(open(HOME + '/stress/runner.py', encoding='utf-8').read(), 'runner.py', 'exec'))\n" "$STAGE" "$H" "$L" "${RETRY:+$H/log-$STAGE-${A##*.}.txt}" > /tmp/go-$$.py
  $D push -q /tmp/go-$$.py "$H/go.py" >/dev/null 2>&1; rm -f /tmp/go-$$.py
  $D shell am force-stop $A; [ -n "$KEEP" ] || $D shell "rm -f '$L'" </dev/null   # KEEP=1: go on where an earlier run stopped
  $D shell monkey -p $A -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1; sleep ${BOOT:-6}
}
setup() { # once per app: TAP is the console's input line in pixels
  printf "HOME = '%s'\nexec(open(HOME + '/stress/auto.py').read())\n" "$H" > /tmp/go-$$.py; $D push -q /tmp/go-$$.py "$H/go.py" >/dev/null 2>&1; rm -f /tmp/go-$$.py
  front || { echo "the app is not in front"; exit 1; }
  $D shell input keyevent 111; sleep 1; $D shell input tap $TAP; sleep 1; $D shell "input keycombination 113 29; input keyevent 67"; sleep .5
  type_line "exec(open('$H/go.py').read())"; sleep 2; $D shell rm -f "'$H/go.py'"
}
pid() { $D shell pidof $A | tr -d '\r'; }
[ "$STAGE" = setup ] && { setup; exit; }
[ -n "$WATCH" ] || begin   # WATCH=1: only follow a stage that already runs
P0=$(pid); P0=${P0:-gone}; T0=$SECONDS
while [ $((SECONDS - T0)) -lt $MAX ]; do
  sleep 3; [ "$($D get-state 2>/dev/null)" = device ] || { sleep 5; [ "$($D get-state 2>/dev/null)" = device ] || { echo "LOST the device $1"; exit 2; }; }
  last=$($D shell "tail -n 1 '$L' 2>/dev/null"); case $last in *'"END"'*) $D shell rm -f "'$H/go.py'"; break;; esac
  [ "$(pid)" = "$P0" ] || { echo "the app went away: $last"; $D shell monkey -p $A -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1; sleep ${BOOT:-6}; P0=$(pid); P0=${P0:-gone}; }
done
$D shell "cat '$L'" > "$O/$N-${A##*.}.jsonl"
python3 - "$O/$N-${A##*.}.jsonl" <<'P'
import collections, json, sys
r = [json.loads(l) for l in open(sys.argv[1], encoding='utf-8', errors='replace') if l.strip()]; c = collections.Counter(x['s'] for x in r)
print({k: c[k] for k in ('ok', 'FAIL', 'skip', 'CRASH', 'END')}, 'last:', r[-1]['s'], r[-1]['n'][:90])
P
