#!/bin/sh
# Fetches the Bluetooth firmware of the Raspberry Pi 4B's radio chip (Cypress/Broadcom CYW43455 = BCM4345C0) into the directory firmware-bt/.
#
# The file is NOT part of this repository (its licence, the Cypress driver end user licence, is not a free software licence; see
# third_party/LICENCE-CHECK-bluetooth.md). Whoever fetches it accepts that licence for himself. The image build copies firmware-bt/* to
# /lib/firmware/brcm/ of the root file system if the directory exists.
#
# usage: sh tools/fetch_bt_firmware.sh [--yes] [--dry-run] [--dir DIR] [--base URL]      (as tools/fetch_wifi_firmware.sh)
set -eu
cd "$(dirname "$0")/.."

COMMIT=924fde7d1f0613d796e4512ac44ac33e4b91c4e3          # RPi-Distro/bluez-firmware, pios/trixie, 2026-11-23
BASE=https://raw.githubusercontent.com/RPi-Distro/bluez-firmware
SRC=debian/firmware/broadcom/BCM4345C0.hcd
NAME=BCM4345C0.hcd
BYTES=63806
SUM=51c45e77ddad91a19e96dc8fb75295b2087c279940df2634b23baf71b6dea42c

yes=0; dry=0; dir=firmware-bt
while [ $# -gt 0 ]; do
  case $1 in
    --yes) yes=1;;
    --dry-run) dry=1;;
    --dir) dir=$2; shift;;
    --base) BASE=$2; shift;;
    -h|--help) sed -n '2,9p' "$0"; exit 0;;
    *) echo "unknown option: $1 (try --help)" >&2; exit 2;;
  esac
  shift
done

sha256 () { if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d' ' -f1; else shasum -a 256 "$1" | cut -d' ' -f1; fi; }

echo "Bluetooth firmware for the CYW43455 (bluez-firmware commit $COMMIT):"
echo "  $BASE/$COMMIT/$SRC"
echo "      -> $dir/$NAME  ($BYTES bytes, sha256 $SUM)"
echo "Licence: Cypress Wireless Connectivity Devices Driver End User License Agreement (redistributable in object code only, for use with Cypress chips, non-transferable)."
echo "Full text: $BASE/$COMMIT/debian/copyright"

if [ $dry = 1 ]; then echo "dry run: nothing fetched, nothing written"; exit 0; fi
if [ -f "$dir/$NAME" ] && [ "$(sha256 "$dir/$NAME")" = "$SUM" ]; then echo "have $dir/$NAME (sum ok)"; exit 0; fi

if [ $yes = 0 ]; then
  printf 'Do you accept this licence for your own use and want to fetch the file? Type yes: '
  read -r answer || answer=
  [ "$answer" = yes ] || { echo "not accepted, nothing fetched"; exit 1; }
fi

tmp=$(mktemp "${TMPDIR:-/tmp}/btfw.XXXXXX")
trap 'rm -f "$tmp"' EXIT
curl -fsSL -o "$tmp" "$BASE/$COMMIT/$SRC" || { echo "download failed: $BASE/$COMMIT/$SRC" >&2; exit 1; }
if [ "$(sha256 "$tmp")" != "$SUM" ]; then echo "WRONG CONTENT: $SRC (expected sha256 $SUM). Nothing is installed." >&2; exit 1; fi
mkdir -p "$dir"
cp "$tmp" "$dir/$NAME"
echo "done: the file is in $dir/ ; make sd-pi.img puts it into /lib/firmware/brcm/ of the root file system"
