#!/bin/sh
# Build WaveX in a clang-18 container (the release compiler) and keep the image in builds/ with a .json note.
# The gateway's flasher page (/flasher) lists builds/ and firmware/ as selectable versions.
#   tools/build-local.sh                       the working tree as it is
#   tools/build-local.sh -n "note"             with a note shown in the picker
#   tools/build-local.sh -c my.csv             with a CHIRP export as the built-in channel list
#   WX_PAGER=1 tools/build-local.sh            build variants pass through (WX_PAGER, WX_AU_CB)
set -e
cd "$(dirname "$0")/.."
NOTE=""; CSV=""
while getopts "n:c:" o; do case $o in n) NOTE=$OPTARG;; c) CSV=$OPTARG;; *) exit 2;; esac; done
IMG=localhost/wavex-build:clang18
podman image exists $IMG || podman build -q -t $IMG -f tools/Containerfile tools >/dev/null
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
cp -r src "$TMP/"
if [ -n "$CSV" ]; then cp "$CSV" "$TMP/src/channels.csv"; (cd "$TMP/src" && python3 -I gen_chans.py >/dev/null); fi
podman run --rm -e WX_PAGER="${WX_PAGER:-0}" -e WX_AU_CB="${WX_AU_CB:-0}" -v "$TMP:/w:Z" -w /w $IMG sh src/build.sh
VER=$(sed -n 's/^#define FW_VER "\(.*\)"/\1/p' src/main.c)
BR=$(git rev-parse --abbrev-ref HEAD); SHA=$(git rev-parse --short HEAD)
DIRTY=$(git diff --quiet HEAD -- src && echo "" || echo "-dirty")
STAMP=$(date +%Y%m%d-%H%M%S)
TAG=""; [ -n "$CSV" ] && TAG="-$(basename "$CSV" .csv | tr -c 'A-Za-z0-9_\n-' '_')"
[ "${WX_PAGER:-0}" = 1 ] && TAG="$TAG-pager"
NAME="wavex-uv32-$VER-$BR-$SHA$DIRTY$TAG-$STAMP"
NAME=$(printf '%s' "$NAME" | tr -c 'A-Za-z0-9._-' '_')
mkdir -p builds
cp "$TMP/src/wavex-uv32.bin" "builds/$NAME.bin"
VER="$VER" BR="$BR" SHA="$SHA" DIRTY="$DIRTY" CSVN="${CSV:+$(basename "$CSV")}" PAGER="${WX_PAGER:-0}" NOTE="$NOTE" \
python3 -I -c 'import json, os, sys, datetime; e = os.environ
json.dump({"version": e["VER"], "branch": e["BR"], "commit": e["SHA"], "dirty": bool(e["DIRTY"]), "channels": e["CSVN"] or "built-in",
           "pager": e["PAGER"] == "1", "note": e["NOTE"], "built": datetime.datetime.now().astimezone().isoformat(timespec="seconds")},
          open(sys.argv[1], "w"), indent=1)' "builds/$NAME.json"
echo "builds/$NAME.bin"
