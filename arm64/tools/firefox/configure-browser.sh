#!/bin/sh
# Configures the whole of Firefox for Ulix, with a window system of its own ("ulix"), from the patched copy of the source in arm64/host-tools/firefox-src
# (prepare-source.sh makes it; the submodule stays clean). ARM64-PORT.md, section 97.9. usage: configure-browser.sh [arguments of mach]
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
TOOLS=$(cd "$HERE/../../host-tools" && pwd)
OUT=$TOOLS/firefox-js                                          # (the C++ library is shared with the build of the JavaScript engine)
mkdir -p "$OUT/obj-browser"
make -s -j8 -f "$HERE/libcxx.mk" OUT="$OUT/cxx"
{ cat <<END
ac_add_options --enable-project=browser
ac_add_options --enable-default-toolkit=cairo-ulix
ac_add_options --target=aarch64-unknown-linux-musl
ac_add_options --disable-release
ac_add_options --disable-jemalloc
ac_add_options --disable-tests
ac_add_options --disable-crashreporter
ac_add_options --disable-sandbox
ac_add_options --disable-updater
ac_add_options --disable-webrtc
ac_add_options --disable-accessibility
ac_add_options --disable-necko-wifi
ac_add_options --disable-audio-backends
ac_add_options --disable-bootstrap
ac_add_options --without-wasm-sandboxed-libraries
mk_add_options MOZ_OBJDIR=$OUT/obj-browser
export CC=$HERE/ulix-clang
export CXX=$HERE/ulix-clang++
export HOST_CC=$HERE/host-clang
export HOST_CXX=$HERE/host-clang++
export PKG_CONFIG=$HERE/pkg-config
export LLVM_OBJDUMP=$HERE/objdump
END
for t in READELF OBJCOPY OBJDUMP AR NM STRIP RANLIB; do echo "export $t=$(command -v aarch64-elf-$(echo $t | tr A-Z a-z))"; done; } > "$OUT/mozconfig-browser"
export PATH="$TOOLS/rust/bin:$TOOLS/cbindgen/bin:$PATH" CARGO_HOME="$TOOLS/cargo"
export ULIX_DYNAMIC=1                                          # ulix-clang links programs with shared libraries
export MOZCONFIG="$OUT/mozconfig-browser" MOZBUILD_STATE_PATH="$OUT/state" MACH_BUILD_PYTHON_NATIVE_PACKAGE_SOURCE=none PYTHONDONTWRITEBYTECODE=1
cd "$TOOLS/firefox-src"
exec python3.12 ./mach --no-interactive "${@:-configure}"
