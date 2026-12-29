#!/bin/sh
# Configures SpiderMonkey, the JavaScript engine of Firefox, for Ulix (ARM64-PORT.md, section 97.8). The results go to arm64/host-tools/firefox-js (not in the repository);
# the submodule stays clean. Needs Python 3.12 (3.14 and later are not tried), clang, the tool chain of the kernel, and tools/fetch-firefox-tools.sh.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
OUT=$HERE/../../host-tools/firefox-js
mkdir -p "$OUT/obj"
OUT=$(cd "$OUT" && pwd)
make -s -j8 -f "$HERE/libcxx.mk" OUT="$OUT/cxx"
{ cat <<END
ac_add_options --enable-project=js
ac_add_options --disable-jemalloc
ac_add_options --without-system-zlib
ac_add_options --disable-shared-js
ac_add_options --disable-tests
ac_add_options --disable-release
ac_add_options --enable-gczeal
ac_add_options --target=aarch64-unknown-linux-musl
mk_add_options MOZ_OBJDIR=$OUT/obj
export CC=$HERE/ulix-clang
export CXX=$HERE/ulix-clang++
export HOST_CC=$HERE/host-clang
export HOST_CXX=$HERE/host-clang++
export PKG_CONFIG=$HERE/pkg-config
END
echo "export LLVM_OBJDUMP=$HERE/objdump"
for t in READELF OBJCOPY OBJDUMP AR NM STRIP RANLIB; do echo "export $t=$(command -v aarch64-elf-$(echo $t | tr A-Z a-z))"; done; } > "$OUT/mozconfig"
TOOLS=$HERE/../../host-tools                                  # (tools/fetch-firefox-tools.sh)
export PATH="$(cd "$TOOLS" && pwd)/rust/bin:$(cd "$TOOLS" && pwd)/cbindgen/bin:$PATH" CARGO_HOME="$(cd "$TOOLS" && pwd)/cargo"
export MOZCONFIG="$OUT/mozconfig" MOZBUILD_STATE_PATH="$OUT/state" MACH_BUILD_PYTHON_NATIVE_PACKAGE_SOURCE=none PYTHONDONTWRITEBYTECODE=1
cd "$HERE/../../../third_party/firefox"
exec python3.12 ./mach --no-interactive "${@:-configure}"
