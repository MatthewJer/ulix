# Third-party code in this repository

One line per package: what it is, where it comes from, which version, under which licence, where Ulix uses it. The rules (unmodified
submodule pinned to a tag, own changes next to it, licence check before the import) are in [`third_party/README.md`](third_party/README.md);
the checks themselves are the files `third_party/LICENCE-CHECK-*.md`. Ulix itself is GPLv3 ([`LICENSE`](LICENSE)); every licence below is
compatible with it. Never copy Linux code (GPL-2.0-only).

## Git submodules (`third_party/`, all unmodified)

| package | upstream | tag | licence | where Ulix uses it |
|---|---|---|---|---|
| musl libc | <https://git.musl-libc.org/git/musl> | `v1.2.6` | MIT (`COPYRIGHT`; some BSD/ISC-style parts) | the C library of the user space, `arm64/libc/Makefile`, system-call layer `linux_abi.c` (chapter "The C library") |
| BearSSL | <https://bearssl.org/git/BearSSL> | `v0.6` | MIT | TLS client `https` (`userland/https.c`), crypto of `sshd` (`userland/sshcrypto.c`); not with `make TLS=0` |
| CPython | <https://github.com/python/cpython> | `v3.12.7` | PSF-2.0 | `/musl/python` (`make PYTHON=1`), modules in `libc/python-setup.local` |
| zlib | <https://github.com/madler/zlib> | `v1.3.1` | zlib | Python `zlib`, `gzip`, `zipfile`, `tarfile`; libarchive |
| libffi | <https://github.com/libffi/libffi> | `v3.4.6` | MIT | Python `ctypes` |
| libarchive | <https://github.com/libarchive/libarchive> | `v3.7.7` | New BSD (a few files public domain, BSD-2) | `/bin/tar` (bsdtar), `/bin/unzip` (bsdunzip); not with `make ARCHIVE=0` |
| SQLite | <https://github.com/sqlite/sqlite> | `version-3.46.1` | public domain | Python `sqlite3` |
| LLVM libc++, libc++abi, libunwind | <https://github.com/llvm/llvm-project> | `llvmorg-21.1.8` | Apache-2.0 with LLVM exception (`libcxx/LICENSE.TXT`) | the C++ standard library (issue #43), sparse checkout, see `third_party/LICENCE-CHECK-llvm.md` |
| Terminus Font (bitmap fonts) | <https://sourceforge.net/projects/terminus-font/> | `4.49.1` | SIL OFL 1.1 (`third_party/terminus/OFL.TXT`) | the text of the HDMI console, three sizes converted at build time, copied files not a submodule, see `third_party/LICENCE-CHECK-terminus.md` |
| Open Sans Regular and Bold (TrueType files, not a submodule) | <https://github.com/googlefonts/opensans> (commit `6cbc400d4855abee59d85c4ed871d510399bce7b`, `fonts/ttf/`) | v3.000 static files, fetched 2026-12-18 | SIL OFL 1.1 (`third_party/opensans/OFL.txt`), Copyright 2020 The Open Sans Project Authors | the proportional UI font, rendered by LVGL's `tiny_ttf`; `/usr/share/fonts` on the disk; Latin-1, so German umlauts; see `third_party/LICENCE-CHECK-lvgl-icons.md` |
| BCM2711 PCIe bring-up (FreeBSD `bcm2838_pci.c`) | <https://github.com/freebsd/freebsd-src> | `main`, 2026-11-23 | ISC, Copyright (c) 2020 Dr Robert Harvey Crowston | register values and order of steps, rewritten in `arm64/lit/usb.nw`; see `third_party/LICENCE-CHECK-freebsd-bcm2838-pci.md` |
| ncurses | <https://github.com/ThomasDickey/ncurses-snapshots> | `v6_5` | MIT-style | Python `curses` |
| bzip2 | <https://sourceware.org/git/bzip2.git> | `bzip2-1.0.8` | BSD-style | Python `bz2`; libarchive (`tar -j`) |
| xz (liblzma only) | <https://github.com/tukaani-project/xz> | `v5.4.7` (never 5.6.0 or 5.6.1) | 0BSD (liblzma) | Python `lzma`; libarchive (`tar -J`) |
| GNU readline | <https://git.savannah.gnu.org/git/readline.git> | `readline-8.2` | GPL-3.0-or-later | Python `readline` |
| LVGL | <https://github.com/lvgl/lvgl> | `v9.6.1` | MIT (`LICENCE.txt`; `src/misc/lv_math.c` also carries an MIT notice of Gaetan Renaudeau; the bundled stb_truetype of `tiny_ttf` is public domain or MIT) | `liblvgl.a` and `/musl/lvtest` (chapter "The GUI Toolkit", `lit/gui.nw`); only the core, the software renderer, a few widgets and `tiny_ttf` are compiled, never `src/libs` or `src/drivers`; not with `make GUI=0` |
| Mesa | <https://gitlab.freedesktop.org/mesa/mesa> | `mesa-25.0.7` | MIT (parts Apache-2.0, BSL-1.0, SGI-B-2.0; `docs/license.rst`) | OpenGL (softpipe, v3d) and Vulkan (v3dv) for `/musl/gltest`, `vktest` and `cube` (chapter "3D Graphics: Mesa", `lit/mesa.nw`); not with `make MESA=0`; see `third_party/LICENCE-CHECK-mesa.md` |
| FFmpeg | <https://github.com/FFmpeg/FFmpeg> | `n8.1.4` | LGPL-3.0-or-later as built here (LGPL-2.1-or-later plus OpenSSL 3; no GPL parts) | `/musl/video`, the film player (chapter "Playing Video", `lit/film.nw`); licence check in `third_party/LICENCE-CHECK-ffmpeg.md` |
| Firefox | <https://github.com/mozilla-firefox/firefox> | `FIREFOX_140_17_0esr_RELEASE` | MPL-2.0 (parts under other licences, see `third_party/LICENCE-CHECK-firefox.md`) | nothing yet: the source for milestone M9, not built |
| cbindgen | <https://github.com/mozilla/cbindgen> | `v0.29.4` | MPL-2.0 | a tool of the host for the Firefox build |
| Links (release archive, unmodified in `third_party/links`; there is no official git repository) | <http://links.twibright.com/download/links-2.30.tar.bz2> | `2.30` | GPL-2.0-or-later with a permission to link OpenSSL | `/bin/links`, a browser for text (`make LINKS=0` leaves it out); licence check in `third_party/LICENCE-CHECK-links.md` |
| Bootstrap Icons | <https://github.com/twbs/icons> | `v1.13.2` | MIT (`LICENSE`, `package.json`) | the icon font is rendered at build time to alpha bitmaps by `arm64/tools/mkicons.py` (the list is `arm64/libc/gui/icons.list`); the licence text goes to `/usr/share/licenses` on the disk |
| OpenSSL | <https://github.com/openssl/openssl> | `openssl-3.0.22` | Apache-2.0 | Python `ssl` and `_hashlib` |

| GNU nano (release tarball, unpacked unmodified in `third_party/nano`, not a submodule: its git tree needs gnulib to make `configure`) | <https://ftp.gnu.org/gnu/nano/nano-8.7.1.tar.xz> | `8.7.1` | GPL-3.0-or-later | `/bin/nano` (`make NANO=0` leaves it out), syntax files in `/usr/share/nano`; see `third_party/LICENCE-CHECK-nano.md` |

Source of the tags: `third_party/LICENCE-CHECK-musl.md`, `LICENCE-CHECK-cpython.md`, `LICENCE-CHECK-libs-for-python.md` and the table in
`third_party/README.md`; `git submodule status` shows the commits. A tag that disagrees with the commit is a bug in this list.

## Imported data and adapted code (in the tree)

| item | upstream | version | licence | where Ulix uses it |
|---|---|---|---|---|
| `arm64/etc/ssl/cacert.pem` | <https://curl.se/ca/cacert.pem> (extract of Mozilla's root store) | dated `Thu Nov  5 04:12:01 2026 GMT`, updated with `arm64/tools/update_cacert.sh` | MPL-2.0 (data; unmodified, header kept) | root certificates for `https` (`/etc/ssl/cacert.pem` on the disk) |
| `arm64/genet.c` (chapter `lit/network.nw`) | FreeBSD `sys/arm64/broadcom/genet/if_genet.c`, `if_genetreg.h` (derived from NetBSD `bcmgenet.c`) | register names, layout and order of the set-up steps only; the code is written new | BSD-2-Clause, (c) 2020 Michael J Karels, (c) 2016, 2020 Jared McNeill; text kept in the file header | Ethernet of the Raspberry Pi 4B |
| `arm64/sdhci.c`, `arm64/sdcard.c` (chapter `lit/disks.nw`) | FreeBSD `sys/dev/sdhci/sdhci.h`; the Arasan facts also from FreeBSD `sdhci_bcm.c` | register names and the controller's access rules only, nothing copied | BSD-2-Clause | SD host controller code of the card slot (EMMC2) and of the Wi-Fi chip (EMMC) |
| `arm64/sdio.c` (chapter `lit/wifi.nw`) | OpenBSD `sys/dev/sdmmc/sdmmc_io.c`, `sdmmcreg.h` (SDIO Simplified Specification) | order of the start steps and register names only, nothing copied | ISC | SDIO bus of the Wi-Fi chip, see `third_party/LICENCE-CHECK-wifi.md` |
| `arm64/bwfm.c`, `bwfmproto.h`, `bwfmbus.h` (chapter `lit/wifi.nw`) | OpenBSD `sys/dev/ic/bwfm.c`, `bwfmreg.h`, `bwfmvar.h`, `sys/dev/sdmmc/if_bwfm_sdio.c`, `if_bwfm_sdio.h` | register names and numbers, record layouts, order of the start steps, NVRAM conversion; the code is written new (no net80211, no mbufs); see `third_party/LICENCE-CHECK-wifi.md` | ISC, Copyright (c) 2010-2016 Broadcom Corporation, (c) 2016, 2017 Patrick Wildt; text kept in the file headers | Wi-Fi of the Raspberry Pi 4B (CYW43455) |
| `arm64/sdcard.c` (chapter `lit/disks.nw`) | FreeBSD `sys/dev/sdhci/sdhci.h` | register names only, nothing copied | BSD-2-Clause | SD card controller (EMMC2) |
| original Ulix, `ulix-book.nw` and `lib-build/`, `bin-build/` | <https://github.com/hgesser/ulix> | release `v0.13` and later upstream commits | GPLv3 | the kernel logic that the ARM64 port reuses (`arm64/port.manifest`) |

Sound on the Raspberry Pi (`arm64/lit/sound.nw`): no code imported or adapted, see `third_party/LICENCE-CHECK-bsd-pi-audio.md`.

Not imported: Linux code (none anywhere); the Raspberry Pi firmware files (`start4.elf`, `fixup4.dat`, `bcm2711-rpi-4-b.dtb`) are downloaded by
the person who builds the SD card and are not part of the repository (licence: Broadcom, redistributable but not free; see section 46 of
[`ARM64-PORT.md`](ARM64-PORT.md)).

## Adding a package

1. Write `third_party/LICENCE-CHECK-<name>.md` (template in `third_party/README.md`) and a row in `third_party/README.md`.
2. `git submodule add` it, pinned to a tag, shallow if big.
3. Add one line to the table above and add its directory to `SUBMODULES_NEEDED` in `arm64/Makefile` (so that a clone without the submodule gets a clear message).
