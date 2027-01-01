#!/usr/bin/env bash
# android_ready.sh ABI: the app's files for one processor, in ready/ABI (android-rig.yml, job "prepare").
set -euo pipefail
work="$(mktemp -d)"
apk="$(python3 -B scripts/android_rig.py fetch "$1" | tail -1)"
python3 -B scripts/android_payload.py --apk "$apk" --output "$work/payload"
mkdir -p ready
mv "$work/payload" "ready/$1"
rm -rf "$work"
cat "ready/$1/android-payload.json"
