#!/bin/sh
# The programs of the host that build Firefox (ARM64-PORT.md, section 97.8), into arm64/host-tools (not in the repository, "make clean" leaves it alone):
#   Rust for this Mac with the standard library for Ulix (the one for Linux with musl), 214 MByte, and
#   cbindgen, compiled from the submodule third_party/cbindgen; its packages come from crates.io, in the versions and with the checksums of its Cargo.lock.
# Nothing is installed in the system. Needs the network, once.
set -e
cd "$(dirname "$0")/.."
VERSION=1.86.0
mkdir -p host-tools/rust-download && cd host-tools
here=$(pwd)
get () {                                               # get NAME SHA256: download, check, unpack, install into host-tools/rust
  (cd rust-download
   test -f "$1.tar.xz" || curl -fsSO "https://static.rust-lang.org/dist/$1.tar.xz"
   echo "$2  $1.tar.xz" | shasum -a 256 -c -
   tar xf "$1.tar.xz"
   "$1/install.sh" --prefix="$here/rust" --disable-ldconfig $3 > "$1.log"
   rm -r "$1")
}
test -x rust/bin/rustc || get rust-$VERSION-aarch64-apple-darwin b176bf7381e2fd22b5815e68780440f618780ed3f7a34b87bb58585afa923755 --components=rustc,cargo,rust-std-aarch64-apple-darwin
test -d rust/lib/rustlib/aarch64-unknown-linux-musl || get rust-std-$VERSION-aarch64-unknown-linux-musl 4ce6d1e5ec3678311e08d3104e61266ac4a129bbef8d3083fe6cda7d92934e58
export PATH="$here/rust/bin:$PATH" CARGO_HOME="$here/cargo" CARGO_TARGET_DIR="$here/cbindgen-build"
test -x cbindgen/bin/cbindgen || cargo install --quiet --locked --path ../../third_party/cbindgen --root "$here/cbindgen"
rustc --version && cargo --version && cbindgen/bin/cbindgen --version
