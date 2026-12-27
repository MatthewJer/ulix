#!/bin/sh
# The programs of the host that build Mesa (chapter "3D Graphics: Mesa" of lit/mesa.nw), into arm64/host-tools (not in the repository, "make clean" leaves it alone):
#   Meson, Ninja and the Python modules that generate parts of Mesa (Mako, PyYAML, packaging) in a virtual environment of their own,
#   and GNU Bison 3 (macOS comes with 2.3 of 2006, which is too old), compiled from its source.
# Nothing is installed in the system. Needs a Python 3.12, a C compiler and the network, once.
set -e
cd "$(dirname "$0")/.."
PY=${BUILD_PYTHON:-$(command -v python3.12)}
mkdir -p host-tools && cd host-tools
here=$(pwd)
test -x venv/bin/meson || { "$PY" -m venv venv && venv/bin/pip -q install meson==1.7.2 ninja==1.11.1.4 mako==1.3.10 pyyaml==6.0.2 packaging==25.0; }
if [ ! -x bison/bin/bison ]; then
  curl -fsSO https://ftp.gnu.org/gnu/bison/bison-3.8.2.tar.xz
  echo "9bba0214ccf7f1079c5d59210045227bcf619519840ebfa80cd3849cff5a5bf2  bison-3.8.2.tar.xz" | shasum -a 256 -c -
  tar xf bison-3.8.2.tar.xz
  (cd bison-3.8.2 && ./configure --prefix="$here/bison" --disable-nls > ../bison.log 2>&1 && make -j4 >> ../bison.log 2>&1 && make install >> ../bison.log 2>&1)
fi
venv/bin/meson --version && venv/bin/ninja --version && bison/bin/bison --version | head -1
