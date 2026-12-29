#!/bin/sh
# Makes (or brings up to date) the copy of the Firefox source from which the browser is built: arm64/host-tools/firefox-src, about 5 GByte. The submodule is
# only read. usage: prepare-source.sh
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
FROM=$(cd "$HERE/../../../third_party/firefox" && pwd)
COPY=$HERE/../../host-tools/firefox-src
WANT=$(git -C "$FROM" rev-parse HEAD)
if [ "$(cat "$COPY/.ulix-copy-of" 2>/dev/null)" != "$WANT" ]; then
  mkdir -p "$COPY"
  git -C "$FROM" archive HEAD | tar -x -C "$COPY"
  echo "$WANT" > "$COPY/.ulix-copy-of"                         # (written last: a copy that was interrupted is made again)
fi
exec python3 "$HERE/patch-source.py" "$FROM" "$COPY"
