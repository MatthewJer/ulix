# Licence check: Mesa (issues #92 to #96; checked 2026-12-27 in the tree of the tag)

- Name:         Mesa (the Mesa 3D graphics library)
- Upstream URL: <https://gitlab.freedesktop.org/mesa/mesa> (mirror: <https://github.com/mesa3d/mesa>)
- Tag:          `mesa-25.0.7` (commit `742a20f48c59e8649533c84c4d49dd95b403f5da`), shallow submodule. Release 25.0 is the last line with OSMesa (drawing into memory), which our OpenGL needs.
- Licence:      MIT for Mesa itself (`docs/license.rst`, which also lists the parts with other licences); the text goes to `/usr/share/licenses/mesa-license.rst` on the disk.
- Why it is compatible with GPLv3: MIT is permissive; the notices stay with the files. Parts with other licences that we compile: BLAKE3 (`src/util/blake3`, Apache-2.0 or CC0) and
  some small files under BSL-1.0 and SGI-B-2.0. All of them may be combined with GPLv3 code.
- Linux code in it? **No code of the kernel. One interface header**, see below.
- Patches:      none. Our side is in `arm64/lit/mesa.nw` and `arm64/libc/mesa/`.

## What was looked at

All 1590 files of the Mesa tree that the compiler really reads for our build (the dependency list of Ninja: sources and headers) were searched for the names of the GPL and the LGPL
and for SPDX tags. Many files have no SPDX tag but the MIT text in their head; the search looks for GPL texts in these, too. It is a search, not a reading of every file.

| tag | files | what |
|---|---|---|
| `MIT` | 86 | (plus the many files with the MIT text and no tag) |
| `Apache-2.0` | 19 | |
| `BSL-1.0` | 1 | |
| `GPL-2.0 WITH Linux-syscall-note` | 1 | `include/drm-uapi/dma-buf.h` |

## `include/drm-uapi/dma-buf.h`

This header describes the ioctls of Linux for buffers that several devices share. It is read by one file that we compile (`src/vulkan/wsi/wsi_common_drm.c`). It contains
structures and numbers, no functions. The *Linux-syscall-note* says that programs which only use the kernel through its system calls are not derived works of the kernel; that is what this header is for, and
Mesa is distributed with it everywhere. **We did not copy it**: it stays in the submodule, and Ulix has none of these ioctls. Whoever does not want even that would have to
replace `wsi_common_drm.c`, which only does work on Linux.

The interface of the V3D driver itself (`include/drm-uapi/v3d_drm.h`, `drm.h`, `drm_mode.h`) is under the MIT licence.

## The kernel driver (`arm64/lit/v3d.nw`)

Written new. Broadcom has not published a manual of the V3D 4.2. The packets of the control lists are described in Mesa (`src/broadcom/cle/v3d_packet.xml`, MIT). The names, offsets and bits of the registers, and the
order in which the block is switched on, are facts that were read in the Linux driver (`drivers/gpu/drm/v3d`, `drivers/pmdomain/bcm/bcm2835-power.c`); no code was taken over.

## Programs of the host

Meson (Apache-2.0), Ninja (Apache-2.0), Mako (MIT), PyYAML (MIT), packaging (Apache-2.0 or BSD) and GNU Bison (GPL-3.0-or-later, with the exception for the parsers it writes) only build Mesa. `arm64/tools/fetch-mesa-tools.sh` fetches
them into `arm64/host-tools`, which is not in the repository.
