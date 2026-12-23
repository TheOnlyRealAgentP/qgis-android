#!/usr/bin/env bash
# fetch.sh URL OUTPUT: download with resume, surviving dropped connections.
set -u
url=$1 out=$2
for try in $(seq 1 60); do
  curl -fL -sS --connect-timeout 20 --speed-limit 2000 --speed-time 40 -C - -o "$out" "$url" && exit 0
  rc=$?
  # 33/416: the file is already complete
  if [ $rc -eq 33 ]; then exit 0; fi
  echo "try $try: curl exit $rc, have $(stat -c%s "$out" 2>/dev/null || echo 0) bytes" >&2
  sleep $(( try < 6 ? try * 3 : 20 ))
done
exit 1
