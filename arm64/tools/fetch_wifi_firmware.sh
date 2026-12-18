#!/bin/sh
# Fetches the firmware files of the Raspberry Pi 4B's Wi-Fi chip (Cypress/Broadcom CYW43455) into the directory firmware-wifi/.
#
# The files are NOT part of this repository (their licence, LICENCE.cypress of the linux-firmware repository, is not a free software licence; see
# third_party/LICENCE-CHECK-wifi.md). Whoever fetches them accepts that licence for himself. The image build (make sd-pi.img) copies firmware-wifi/*
# to /lib/firmware/brcm/ of the root file system if the directory exists; without it the image builds and runs, only without Wi-Fi.
#
# usage: sh tools/fetch_wifi_firmware.sh [--yes] [--dry-run] [--dir DIR] [--base URL]
#   --yes       do not ask for the licence ("yes" is typed)
#   --dry-run   print what would be fetched and checked, fetch nothing, write nothing
#   --dir DIR   target directory (default: firmware-wifi, next to the Makefile)
#   --base URL  where the repository's raw files are (default: the GitLab of linux-firmware); the files are looked for at BASE/COMMIT/PATH.
#               A directory of the host works too: --base file:///some/directory (used by the test of this script)
#
# Every file is checked against a SHA-256 sum that is written down here, for the one commit that is pinned below. A file that does not match is not
# kept, and nothing is installed unless all three match. Newer firmware: look at the repository, change COMMIT and the sums, review the diff.
set -eu
cd "$(dirname "$0")/.."

COMMIT=af1629cc577b2c04e16fffe5b930ae9a6a0b0a83          # linux-firmware, main, 2026-12-18
BASE=https://gitlab.com/kernel-firmware/linux-firmware/-/raw

# path in the repository | name in firmware-wifi/ (the names the kernel looks for) | bytes | SHA-256
FILES='cypress/cyfmac43455-sdio.bin|brcmfmac43455-sdio.bin|616233|eaff8d2b6d2501bb5c477ba343900c7487af915898eac13bc91b33b1285dadce
cypress/cyfmac43455-sdio.clm_blob|brcmfmac43455-sdio.clm_blob|4733|8fbe9fc2952e2fbab062a142c1ea3e261cd74604761e12f304781b911df4a328
brcm/brcmfmac43455-sdio.raspberrypi,4-model-b.txt|brcmfmac43455-sdio.raspberrypi,4-model-b.txt|1883|edb6f4e4fb19e18940004124feb4ffe160d72fc607243a07a4480338a28b2748'

yes=0; dry=0; dir=firmware-wifi
while [ $# -gt 0 ]; do
  case $1 in
    --yes) yes=1;;
    --dry-run) dry=1;;
    --dir) dir=$2; shift;;
    --base) BASE=$2; shift;;
    -h|--help) sed -n '2,17p' "$0"; exit 0;;
    *) echo "unknown option: $1 (try --help)" >&2; exit 2;;
  esac
  shift
done

sha256 () {
  if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d' ' -f1; else shasum -a 256 "$1" | cut -d' ' -f1; fi
}
size () { wc -c < "$1" | tr -d ' '; }

echo "Wi-Fi firmware for the CYW43455 (linux-firmware commit $COMMIT):"
echo "$FILES" | while IFS='|' read -r src name bytes sum; do
  echo "  $BASE/$COMMIT/$src"
  echo "      -> $dir/$name  ($bytes bytes, sha256 $sum)"
done
echo "Licence of the two firmware files: Cypress LICENCE.cypress (redistributable in object code only, for use with Cypress chips, non-transferable)."
echo "Licence of the NVRAM text file: GPL-2.0-or-later, (c) Raspberry Pi (Trading) Ltd (the file header; WHENCE of linux-firmware says GPL-2.0-only)."
echo "Full texts: https://gitlab.com/kernel-firmware/linux-firmware/-/raw/$COMMIT/LICENCE.cypress"

if [ $dry = 1 ]; then echo "dry run: nothing fetched, nothing written"; exit 0; fi

if [ $yes = 0 ]; then
  printf 'Do you accept these licences for your own use and want to fetch the files? Type yes: '
  read -r answer || answer=
  [ "$answer" = yes ] || { echo "not accepted, nothing fetched"; exit 1; }
fi

tmp=$(mktemp -d "${TMPDIR:-/tmp}/wififw.XXXXXX")
trap 'rm -rf "$tmp"' EXIT
echo "$FILES" | while IFS='|' read -r src name bytes sum; do
  if [ -f "$dir/$name" ] && [ "$(sha256 "$dir/$name")" = "$sum" ]; then echo "  have $name (sum ok)"; cp "$dir/$name" "$tmp/$name"; continue; fi
  echo "  fetching $src"
  curl -fsSL -o "$tmp/$name" "$BASE/$COMMIT/$src" || { echo "download failed: $BASE/$COMMIT/$src" >&2; exit 1; }
  if [ "$(size "$tmp/$name")" != "$bytes" ] || [ "$(sha256 "$tmp/$name")" != "$sum" ]; then
    echo "WRONG CONTENT: $src (expected $bytes bytes, sha256 $sum). Nothing is installed." >&2
    exit 1
  fi
done

mkdir -p "$dir"
echo "$FILES" | while IFS='|' read -r src name bytes sum; do
  cp "$tmp/$name" "$dir/$name"
done
echo "done: the files are in $dir/ ; make sd-pi.img puts them into /lib/firmware/brcm/ of the root file system"
