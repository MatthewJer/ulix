GENDIR = gen

# The sources of the port are written as literate programs in lit/*.nw (see lit/Makefile for the book).
# Tangle them first, before make looks at any dependency; only files whose content changed are touched.
TANGLED := $(shell sh tools/tangle.sh)
# Ulix ARM64 port, stage 2: bare-metal skeleton for qemu-system-aarch64 -M virt
# Toolchain: brew install aarch64-elf-gcc aarch64-elf-binutils qemu
CROSS ?= aarch64-elf-
CC    = $(CROSS)gcc
LD    = $(CROSS)ld
OBJCOPY = $(CROSS)objcopy
# The kernel is optimised: without it every copy and every system call takes several times as long. The options after -O2 keep promises that the code of the
# kernel relies on: pointers of different types may name the same bytes, numbers wrap around, address 0 is an address, loops are not turned into calls of
# memcpy (which would call itself), and every function has a frame for the backtraces. No auto-inc-dec: a register of a device must not be accessed with "and add 4 to the
# address", which a virtual machine on a Mac cannot emulate. make OPT=-O0 builds a kernel that is easy to follow in a debugger.
OPT = -O2 -fno-strict-aliasing -fwrapv -fno-delete-null-pointer-checks -fno-tree-loop-distribute-patterns -fno-omit-frame-pointer -fno-optimize-sibling-calls -fno-auto-inc-dec
CFLAGS = -I$(GENDIR) -mno-outline-atomics $(OPT) -g -ffreestanding -nostdlib -fno-builtin -fno-stack-protector -mgeneral-regs-only -std=c99 -Wall

# the programs linked with musl besides /muslhello64: they live in the directory /musl of the disk (see lit/libc.nw)
MUSL_NAMES = ipctest bigtest sharetest cat ls filetest readtest fdtest threadtest sockettest localetest sockext chantest cxxtest cxxtest2 libctest resolvtest stress winsize evtest fbdemo fbbench play unixtest mixd mixctl mixtest wifisetup wifid btsetup btd shmtest gktest ptypool winsrv startx winterm ffneeds

# the Python interpreter (third_party/cpython, chapter "Python" of lit/libc.nw, issue #59): make PYTHON=0 leaves it out. It is part of the
# system when the submodule is checked out (git submodule update --init third_party/cpython) and a Python 3.12 is on the host.
PYTHON ?= $(if $(and $(wildcard ../third_party/cpython/configure),$(shell command -v python3.12)),1,0)
PYLIB = /usr/local/lib/python3.12
# the standard library (Lib/ of the submodule) is copied to the root disk by tools/minix_add.py --tree: every *.py file below PYLIB, except
# what is listed in PYLIB_EXCLUDE (names of directories or files, at any depth): the tests, the programs that need a module that the
# interpreter does not have (tkinter), development tools and data that nobody needs on the target. There is no copy
# of the library in the repository: the disk is made from the submodule (see section 33 of ../ARM64-PORT.md)
PYLIB_EXCLUDE = test,tests,idlelib,tkinter,turtledemo,turtle.py,ensurepip,lib2to3,venv,pydoc_data,__pycache__,__phello__
ifeq ($(PYTHON),1)
MUSL_NAMES += python
PYTHON_LINKS = --link=/bin/python=/musl/python --link=/bin/python3=/musl/python    # (second names, no second copy of the 7 MByte)
PYTHON_DISK_FILES = /musl/hello.py=libc/hello.py /musl/hello_http.py=libc/hello_http.py /musl/zirkus.py=libc/zirkus.py /musl/modtest.py=libc/modtest.py --mkdir=/usr/local --mkdir=/usr/local/lib --mkdir=$(PYLIB) --mkdir=$(PYLIB)/lib-dynload --exclude=$(PYLIB_EXCLUDE) \
                    --tree=$(PYLIB)=../third_party/cpython/Lib $(PYLIB)/_sysconfigdata__linux_.py=libc/_sysconfigdata__linux_.py
endif
# tar and unzip (bsdtar and bsdunzip of libarchive, third_party/libarchive, chapter "Python" of lit/libc.nw): make ARCHIVE=0 leaves them out
ARCHIVE ?= 1
ifeq ($(ARCHIVE),1)
ARCHIVE_PROGS = libc/build/bsdtar.elf libc/build/bsdunzip.elf
ARCHIVE_DISK_FILES = /bin/tar=libc/build/bsdtar.elf /bin/unzip=libc/build/bsdunzip.elf
endif
# nano (third_party/nano, chapter "nano" of lit/nano.nw): /bin/nano, /etc/nanorc and the syntax files in /usr/share/nano. make NANO=0 leaves it out
NANO ?= 1
ifeq ($(NANO),1)
NANO_PROGS = libc/build/nano.elf
NANO_SYNTAX = python c sh makefile
NANO_DISK_FILES = /bin/nano=libc/build/nano.elf /etc/nanorc=etc/nanorc --mkdir=/usr --mkdir=/usr/share --mkdir=/usr/share/nano \
                  $(foreach n,$(NANO_SYNTAX),/usr/share/nano/$(n).nanorc=../third_party/nano/syntax/$(n).nanorc)
endif
# the GUI toolkit (third_party/lvgl, third_party/bootstrap-icons, third_party/opensans; chapter "The GUI Toolkit" of lit/gui.nw): /musl/lvtest and the fonts and licence texts
# under /usr/share. make GUI=0 leaves it out; the default is GUI=1 when the submodule lvgl is checked out, GUI=0 when it is not (so a clone without it still builds)
GUI ?= $(if $(wildcard ../third_party/lvgl/lvgl.h),1,0)
ifeq ($(GUI),1)
MUSL_NAMES += lvtest wintest desktop panel files
GUI_LINKS = --link=/bin/startx=/musl/startx
GUI_DISK_FILES = --mkdir=/usr --mkdir=/usr/share --mkdir=/usr/share/fonts --mkdir=/usr/share/licenses /etc/openwith.conf=etc/openwith.conf \
                 /usr/share/fonts/OpenSans-Regular.ttf=../third_party/opensans/OpenSans-Regular.ttf /usr/share/fonts/OpenSans-Bold.ttf=../third_party/opensans/OpenSans-Bold.ttf \
                 /usr/share/licenses/OpenSans-OFL.txt=../third_party/opensans/OFL.txt /usr/share/licenses/lvgl-LICENCE.txt=../third_party/lvgl/LICENCE.txt \
                 $(if $(wildcard ../third_party/bootstrap-icons/LICENSE),/usr/share/licenses/bootstrap-icons-LICENSE=../third_party/bootstrap-icons/LICENSE)
endif
# Mesa (third_party/mesa, chapter "3D Graphics: Mesa" of lit/mesa.nw): OpenGL and Vulkan programs in /musl. MESA=1 is the default when the submodule and the programs
# that build it are there (tools/fetch-mesa-tools.sh). A program with an OpenGL library inside is about 10 MByte: the root disk grows from 64 to 128 MByte
MESA ?= $(if $(and $(wildcard ../third_party/mesa/meson.build),$(wildcard host-tools/venv/bin/meson),$(wildcard host-tools/bison/bin/bison)),1,0)
ifeq ($(MESA),1)
MUSL_NAMES += gltest vktest cube v3dtest
ROOT_ZONES ?= 131072
MESA_DISK_FILES = $(if $(filter 1,$(GUI)),,--mkdir=/usr --mkdir=/usr/share --mkdir=/usr/share/licenses) /usr/share/licenses/mesa-license.rst=../third_party/mesa/docs/license.rst
endif
# FFmpeg (third_party/ffmpeg, chapter "Playing Video" of lit/film.nw): the player /musl/video. VIDEO=1 is the default when the submodule is checked out
VIDEO ?= $(if $(wildcard ../third_party/ffmpeg/configure),1,0)
ifeq ($(VIDEO),1)
MUSL_NAMES += video
VIDEO_DISK_FILES = /musl/testclip.mp4=tools/testclip.mp4 /musl/ffmpeg-licence.txt=../third_party/ffmpeg/COPYING.LGPLv3
endif
# Links (third_party/links, chapter "A Text Browser: Links" of lit/links.nw): /bin/links. make LINKS=0 leaves it out
LINKS ?= $(if $(wildcard ../third_party/openssl/Configure),1,0)
ifeq ($(LINKS),1)
LINKS_PROGS = libc/build/links.elf
LINKS_DISK_FILES = /bin/links=libc/build/links.elf
endif
MUSL_PROGS = $(foreach p,$(MUSL_NAMES),libc/build/$(p).elf) $(ARCHIVE_PROGS) $(NANO_PROGS) $(LINKS_PROGS)

# Disk image: the Minix image of the x86 version plus the AArch64 user programs.
# "-snapshot" keeps the file unmodified when running.
DISK ?= disk.img
ROOT_ZONES ?= 65536
# 70000 inodes: more than a 16-bit inode number can count, so that the kernel tests meet a file with inode number > 65535 (section 45 of ../ARM64-PORT.md)
ROOT_INODES ?= 70000
ROOT_MKFS_FLAGS ?=      # make disk.img ROOT_MKFS_FLAGS=--v2 ROOT_INODES=464 builds the root disk in the old format (to test that it stays readable)


# make TLS=0 builds a system without TLS: no BearSSL, no CA list on the disk, https only says so, and no SSH server (see lit/tls.nw, lit/ssh.nw)
TLS ?= 1

# Foreign code lives in git submodules (third_party/, issue #18). A clone without --recursive leaves their directories empty, and the build would
# stop much later with a message about a missing header. This check runs first and names what to fetch. Each entry is directory:file-that-must-exist.
SUBMODULES_NEEDED = musl:COPYRIGHT llvm-project:libcxx/include/vector $(if $(filter 1,$(TLS)),bearssl:LICENSE.txt) \
  $(if $(filter 1,$(PYTHON)),cpython:configure zlib:zlib.h libffi:configure.ac sqlite:configure ncurses:configure openssl:Configure bzip2:bzlib.h xz:configure.ac readline:readline.h) \
  $(if $(filter 1,$(NANO)),nano:configure ncurses:configure) \
  $(if $(filter 1,$(GUI)),lvgl:lvgl.h) \
  $(if $(filter 1,$(MESA)),mesa:meson.build) \
  $(if $(filter 1,$(LINKS)),openssl:Configure zlib:zlib.h bzip2:bzlib.h xz:configure.ac) \
  $(if $(filter 1,$(VIDEO)),ffmpeg:configure openssl:Configure) \
  $(if $(filter 1,$(ARCHIVE)),libarchive:CMakeLists.txt $(if $(filter 1,$(PYTHON)),,zlib:zlib.h bzip2:bzlib.h xz:configure.ac))
check-submodules:
	@missing=""; for e in $(sort $(SUBMODULES_NEEDED)); do d=$${e%%:*}; f=$${e#*:}; \
	  test -e ../third_party/$$d/$$f || missing="$$missing third_party/$$d"; done; \
	if test -n "$$missing"; then \
	  echo "error: these submodules are not checked out:$$missing"; \
	  case "$$missing" in *llvm-project*) echo "  llvm-project (C++ library, sparse checkout):  arm64/tools/fetch-llvm.sh"; missing=`echo "$$missing" | sed 's, third_party/llvm-project,,'`;; esac; \
	  case "$$missing" in *bearssl*) echo "  bearssl (its server does not serve single commits):  git submodule update --init third_party/bearssl"; missing=`echo "$$missing" | sed 's, third_party/bearssl,,'`;; esac; \
	  test -z "$$missing" || echo "  fetch them with:  git submodule update --init --depth 1$$missing   (from the top of the repository)"; \
	  echo "  or leave a feature out: make TLS=0 (no BearSSL), make ARCHIVE=0 (no tar/unzip), make PYTHON=0 (no Python), make GUI=0 (no LVGL)"; \
	  exit 1; fi
all: check-submodules
.PHONY: check-submodules

OBJS = start.o vectors.o linux_abi.o events.o pipes.o fastfs.o sockets.o pty.o irq.o mmu.o virtio.o sdhci.o sdcard.o sdio.o virtionet.o genet.o netdev.o net.o ip6.o tcp.o dhcp.o dns.o netconf.o echo.o net_test.o net_syscalls.o random.o mbox.o ramfb.o fb.o fbcon.o fbfont.o pci.o xhci.o usbhid.o usbaudio.o usbd.o input.o fat.o fatvfs.o audio.o pwmaudio.o hdmiaudio.o wifi.o sntp.o netd.o rcconf.o stats.o dbg_http.o minixfs.o elf.o ulix-port.o glue.o arch_thread.o arch_console.o arch_clock.o arch_swap.o arch_vt.o dt.o gic.o smp.o bwfm.o fakechip.o wifi_selftest.o wifinet.o wififake.o wifisys.o bt.o ushm.o v3d.o v3dsys.o v3dmodel.o \
       bookfs_test.o thread_test.o proc_test.o kmain.o

all: ulix.elf ulix-console.elf ulix-shell.elf ulix.bin ulix-console.bin ulix-shell.bin $(DISK) $(GENDIR)/disk_expected.h

# the programs of lib-build/tools and init, compiled for AArch64 (see userland/Makefile)
USERLAND_BIN = userland/build/bin

userland/build/bin/init.elf: FORCE
	$(MAKE) -C userland all          # (without "all" the default goal of userland/Makefile is its first rule, swapper.c: the programs were never rebuilt)

# The Wi-Fi firmware (tools/fetch_wifi_firmware.sh puts it into firmware-wifi/, untracked): copied to /lib/firmware/brcm/ of the root file system if it is there
# (and the Bluetooth firmware, from tools/fetch_bt_firmware.sh, to the same place)
RADIO_FW_FILES = $(wildcard firmware-wifi/*) $(wildcard firmware-bt/*)
WIFI_FW_DISK_FILES = $(if $(strip $(RADIO_FW_FILES)),--mkdir=/lib --mkdir=/lib/firmware --mkdir=/lib/firmware/brcm) $(foreach f,$(RADIO_FW_FILES),/lib/firmware/brcm/$(notdir $(f))=$(f))

disk.img: etc/rc.d/wifid etc/rc.d/btd $(wildcard userland/build/bin/*.elf) $(RADIO_FW_FILES) $(if $(filter 1,$(PYTHON)),libc/hello.py libc/hello_http.py libc/zirkus.py libc/modtest.py libc/_sysconfigdata__linux_.py) ../bin-build/minixdata.img etc/rc.conf etc/hosts etc/resolv.conf etc/services etc/startx.conf user/hello.elf user/cat.elf user/crash.elf user/forktest.elf user/sigtest.elf user/contest.elf user/cowtest.elf user/thtest.elf user/badptr.elf user/swaptest.elf user/screentest.elf user/stacktest.elf user/memtest.elf user/pipetest.elf libc/build/hello.elf $(MUSL_PROGS) userland/build/bin/init.elf tools/minix_add.py tools/minix_copy.py tools/minix_mkfs.py etc/ssl/cacert.pem etc/rc.d/heartbeat etc/rc.d/echod etc/rc.d/telnetd etc/rc.d/mixd $(if $(filter 1,$(TLS)),etc/ssh/ssh_host_ecdsa_key etc/rc.d/sshd)
	# a root file system of ROOT_ZONES KByte: the image of the book is too small for big programs (tools/minix_copy.py)
	python3 tools/minix_mkfs.py $@ $(ROOT_ZONES) --inodes=$(ROOT_INODES) $(ROOT_MKFS_FLAGS) > /dev/null
	python3 tools/minix_copy.py ../bin-build/minixdata.img $@ > /dev/null
	# two deliberately broken variants of hello.elf for the loader tests:
	# e_machine = EM_386, and a code segment with flags RWX
	python3 -c "d=bytearray(open('user/hello.elf','rb').read()); d[18]=3; d[19]=0; open('bad-arch.elf','wb').write(d)"
	python3 -c "d=bytearray(open('user/hello.elf','rb').read()); d[68]=7; open('bad-wx.elf','wb').write(d)"
	python3 tools/minix_add.py $@ --mkdir=/var --mkdir=/var/run --mkdir=/var/log --chmod=/tmp:1777 --chmod=/var:1777 --chmod=/var/run:1777 --chmod=/var/log:1777 hello64=user/hello.elf cat64=user/cat.elf crash64=user/crash.elf forktest64=user/forktest.elf sigtest64=user/sigtest.elf contest64=user/contest.elf cowtest64=user/cowtest.elf thtest64=user/thtest.elf badptr64=user/badptr.elf swaptest64=user/swaptest.elf screentest64=user/screentest.elf stacktest64=user/stacktest.elf memtest64=user/memtest.elf pipetest64=user/pipetest.elf muslhello64=libc/build/hello.elf \
		badarch64=bad-arch.elf badwx64=bad-wx.elf \
		$(WIFI_FW_DISK_FILES) \
		$(if $(strip $(RADIO_FW_FILES)),,--mkdir=/lib) /lib/ld-musl-aarch64.so.1=libc/build/musl-shared/lib/libc.so --link=/lib/libc.so=/lib/ld-musl-aarch64.so.1 /lib/libneeds.so=libc/build/libneeds.so \
		--mkdir=/musl $(foreach p,$(MUSL_NAMES),/musl/$(p)=libc/build/$(p).elf) $(PYTHON_DISK_FILES) $(PYTHON_LINKS) $(ARCHIVE_DISK_FILES) $(NANO_DISK_FILES) $(GUI_DISK_FILES) $(MESA_DISK_FILES) $(LINKS_DISK_FILES) $(VIDEO_DISK_FILES) $(GUI_LINKS) /init=$(USERLAND_BIN)/init.elf /etc/rc.conf=etc/rc.conf /etc/hosts=etc/hosts /etc/resolv.conf=etc/resolv.conf /etc/services=etc/services /etc/startx.conf=etc/startx.conf $(if $(filter --v2,$(ROOT_MKFS_FLAGS)),,--hi-inode=/etc/hi-inode.txt=etc/hosts) --mkdir=/etc/rc.d /etc/rc.d/heartbeat=etc/rc.d/heartbeat /etc/rc.d/echod=etc/rc.d/echod /etc/rc.d/telnetd=etc/rc.d/telnetd /etc/rc.d/mixd=etc/rc.d/mixd /etc/rc.d/wifid=etc/rc.d/wifid /etc/rc.d/btd=etc/rc.d/btd \
		$(if $(filter 1,$(TLS)),--mkdir=/etc/ssl /etc/ssl/cacert.pem=etc/ssl/cacert.pem --link=/etc/ssl/cert.pem=/etc/ssl/cacert.pem --mkdir=/etc/ssh /etc/ssh/ssh_host_ecdsa_key=etc/ssh/ssh_host_ecdsa_key --chmod=/etc/ssh/ssh_host_ecdsa_key:600 /etc/rc.d/sshd=etc/rc.d/sshd) \
		$$(for f in $(USERLAND_BIN)/*.elf; do n=$$(basename $$f .elf); [ $$n != init ] && echo /bin/$$n=$$f; done)

# the host key of the SSH server (sshd.c): 32 random bytes as 64 hexadecimal digits, made once per checkout and never part of the repository
etc/ssh/ssh_host_ecdsa_key:
	mkdir -p etc/ssh
	python3 -c "import os; print(os.urandom(32).hex())" > $@
	chmod 600 $@

# host test of the extended format and the host tools (no qemu)
fs-host-test:
	python3 tools/minix_v3_test.py
.PHONY: fs-host-test

# the user programs are rebuilt by their own Makefile whenever a source changed
# size and checksum of files on the disk, computed by the independent Python parser
# the second disk (/dev/hdb, mounted on /tmp like on the x86): an empty Minix (v3) file system of 32 MByte
DISK2 ?= disk2.img
$(DISK2): tools/minix_mkfs.py
	python3 tools/minix_mkfs.py $@ 32768

# the third disk (stands in for the floppy /dev/fd1, mounted on /mnt): 1440 KByte like a floppy, with a.txt for testcp. It keeps the old format
# (Minix v2), so that the tests (serial disk, mx_* functions on a second device) cover both formats
DISK3 ?= disk3.img
$(DISK3): tools/minix_mkfs.py tools/minix_add.py README.md
	python3 tools/minix_mkfs.py $@ 1440 --v2
	python3 tools/minix_add.py $@ /a.txt=README.md

$(GENDIR)/disk_expected.h: $(DISK) tools/disk_expected.py tools/minix_check.py
	mkdir -p $(GENDIR)
	python3 tools/disk_expected.py $(DISK) /init /bin/vi /hello.c /test.txt /muslhello64 $(if $(filter 1,$(PYTHON)),/musl/python) > $@

user/%.elf: FORCE
	$(MAKE) -C user

# the programs linked with musl (libc/Makefile builds musl first, from the unmodified submodule third_party/musl)
libc/build/%.elf: FORCE
	$(MAKE) -C libc PYTHON=$(PYTHON) ARCHIVE=$(ARCHIVE) NANO=$(NANO) GUI=$(GUI) MESA=$(MESA) VIDEO=$(VIDEO) LINKS=$(LINKS)

# the book of the ARM64 part (lit/build/ulix-arm64.pdf)
book:
	$(MAKE) -C lit

.PHONY: book

FORCE:

ulix-console.elf: $(filter-out kmain.o,$(OBJS)) kmain-console.o ulix.ld
	$(LD) -T ulix.ld -o $@ $(filter-out kmain.o,$(OBJS)) kmain-console.o

kmain.o kmain-console.o kmain-shell.o: $(GENDIR)/disk_expected.h

kmain-console.o: kmain.c ulix.h
	$(CC) $(CFLAGS) -DCONSOLE_MODE -c -o $@ $<

# ulix-shell.elf boots like the x86 kernel: it starts /init, which starts /bin/login and the shell
ulix-shell.elf: $(filter-out kmain.o,$(OBJS)) kmain-shell.o ulix.ld
	$(LD) -T ulix.ld -o $@ $(filter-out kmain.o,$(OBJS)) kmain-shell.o

kmain-shell.o: kmain.c ulix.h
	$(CC) $(CFLAGS) -DCONSOLE_MODE -DRC_AT_BOOT -DCONSOLE_PROGRAM='"/init"' -c -o $@ $<

# ulix-net.elf: the kernel for the network test (no disk, no processes, see net_test.c); "make net-test" runs it
kmain-net.o: kmain.c ulix.h
	$(CC) $(CFLAGS) -DNET_MODE -c -o $@ $<

ulix-net.elf: $(filter-out kmain.o,$(OBJS)) kmain-net.o ulix.ld
	$(LD) -T ulix.ld -o $@ $(filter-out kmain.o,$(OBJS)) kmain-net.o

# ulix-wifi.elf: the kernel for the Wi-Fi driver test (no disk, no processes, the fake chip; see wifi_selftest.c); "make wifi-test" runs it
kmain-wifi.o: kmain.c ulix.h
	$(CC) $(CFLAGS) -DWIFI_MODE -c -o $@ $<

ulix-wifi.elf: $(filter-out kmain.o,$(OBJS)) kmain-wifi.o ulix.ld
	$(LD) -T ulix.ld -o $@ $(filter-out kmain.o,$(OBJS)) kmain-wifi.o

# qemu boots flat images in the format of the Linux arm64 boot protocol (and then passes the device tree in x0), not ELF files
%.bin: %.elf
	$(OBJCOPY) -O binary $< $@

ulix.elf: $(OBJS) ulix.ld
	$(LD) -T ulix.ld -o $@ $(OBJS)

# ---- kernel code taken from the book (ulix-book.nw) ----
# notangle assembles declarations / globals / functions from the book's chunks; port.py
# picks the functions listed in port.manifest.  The result is compiled unchanged.
# descriptors per process (ARM64-PORT.md section 60); no comment behind the value: it would become part of it
PORT_PFD ?= 1024
GENFILES = $(GENDIR)/ulix-decl.h $(GENDIR)/ulix-globals.c $(GENDIR)/ulix-functions.c $(GENDIR)/ulix-init.c

# The objects depend on the generated headers (struct TCB has MAX_PFD descriptors: an object compiled with another MAX_PFD reads the
# fields behind files[] at the wrong offset, ARM64-PORT.md section 64). A stamp per value of PORT_PFD makes a change of it count.
$(GENDIR)/pfd-$(PORT_PFD).stamp:
	mkdir -p $(GENDIR)
	rm -f $(GENDIR)/pfd-*.stamp
	touch $@

$(GENFILES): ../ulix-book.nw ulix-arm64.nw Makefile $(GENDIR)/pfd-$(PORT_PFD).stamp
	mkdir -p $(GENDIR)
	for r in ulix-decl.h ulix-globals.c ulix-functions.c ulix-init.c; do \
	  notangle -L -R$$r ../ulix-book.nw ulix-arm64.nw 2>/dev/null | sed 's/^#line .*//' > $(GENDIR)/$$r; \
	done
	# the book's table of descriptors has 16 entries per process (MAX_PFD, x86 untouched): the port has $(PORT_PFD) (ARM64-PORT.md, descriptors)
	sed -i.bak 's|^#define MAX_PFD 16 .*|#define MAX_PFD $(PORT_PFD)   // (the book has 16; changed for the ARM64 port by the Makefile)|' $(GENDIR)/ulix-decl.h && rm $(GENDIR)/ulix-decl.h.bak
	grep -q '^#define MAX_PFD $(PORT_PFD)' $(GENDIR)/ulix-decl.h
	# they are not in the TCB, which has a pointer to them (own_files, chapter "Processes, Threads and System Calls"): the TCBs stay small
	sed -i.bak 's|^int files\[MAX_PFD\];|int *files;   // (the book has the array here; changed for the ARM64 port by the Makefile)|' $(GENDIR)/ulix-decl.h && rm $(GENDIR)/ulix-decl.h.bak
	grep -q '^int \*files;' $(GENDIR)/ulix-decl.h
	# the book has ten virtual terminals; the port adds eight for the pool of pseudo terminals (pty.c, terminals 10 to 17; x86 untouched)
	sed -i.bak -e 's|^#define TERMINALS 10$$|#define TERMINALS 18   // (the book has 10; the pseudo terminals of the port are 10 to 17)|' -e 's|^#define MAX_VT 9$$|#define MAX_VT 17   // (the book has 9)|' $(GENDIR)/ulix-decl.h && rm $(GENDIR)/ulix-decl.h.bak
	# an entry of the book's table of swapped pages has 20 bits for the page number (2 GByte of addresses): the port has a whole int (chapter "Memory")
	sed -i.bak -e 's|^  int as         : 10; .*|  int as;                // (the book has bit fields: changed for the ARM64 port by the Makefile)|' -e 's|^  int pageno     : 20; .*|  int pageno;|' $(GENDIR)/ulix-decl.h && rm $(GENDIR)/ulix-decl.h.bak
	grep -q '^  int pageno;' $(GENDIR)/ulix-decl.h && grep -q '^  int as; ' $(GENDIR)/ulix-decl.h
	grep -q '^#define TERMINALS 18' $(GENDIR)/ulix-decl.h && grep -q '^#define MAX_VT 17' $(GENDIR)/ulix-decl.h

$(GENDIR)/ulix-port.c $(GENDIR)/ulix-api.h: $(GENFILES) port.manifest tools/port.py Makefile
	python3 tools/port.py $(GENDIR) port.manifest $(GENDIR)/ulix-port.c
	# several CPUs (smp.c): the book's scheduler () and u_kill () are wrapped; the wrappers have the book's names
	sed -i.bak -e 's/^void scheduler (context_t \*r, int source) {/void book_scheduler (context_t *r, int source) {/' -e 's/^void deblock (thread_id t, blocked_queue \*q) {/void book_deblock (thread_id t, blocked_queue *q) {/' \
	           -e 's/^int u_kill (int pid, int signo) {/int book_u_kill (int pid, int signo) {/' -e 's/^void mutex_lock (lock lockvar) {/void book_mutex_lock (lock lockvar) {/' \
	           -e 's/^int u_read (int fd, void \*buf, int nbyte) {/int book_u_read (int fd, void *buf, int nbyte) {/' -e 's/^int u_write (int fd, void \*buf, int nbyte) {/int book_u_write (int fd, void *buf, int nbyte) {/' \
	           -e 's/^int u_close (int fd) {/int book_u_close (int fd) {/' -e 's/^int u_reopen (int fd) {/int book_u_reopen (int fd) {/' -e 's/^int u_open (char \*path, int oflag, int open_link) {/int book_u_open (char *path, int oflag, int open_link) {/' \
	           -e 's/^void readblock (int device, int blockno, char \*buffer) {/void book_readblock (int device, int blockno, char *buffer) {/' \
	           -e 's/^int u_stat (const char \*path, struct stat \*buf) {/int book_u_stat (const char *path, struct stat *buf) {/' -e 's/^int u_unlink (const char \*path) {/int book_u_unlink (const char *path) {/' -e 's/^int u_rmdir (const char \*path) {/int book_u_rmdir (const char *path) {/' -e 's/^int u_chdir (const char \*path) {/int book_u_chdir (const char *path) {/' \
	           -e 's/^int u_link (const char \*path, const char \*path2) {/int book_u_link (const char *path, const char *path2) {/' -e 's/^int u_symlink (const char \*path, const char \*path2) {/int book_u_symlink (const char *path, const char *path2) {/' -e 's/^int u_ftruncate (int fd, int length) {/int book_u_ftruncate (int fd, int length) {/' -e 's/^int u_mkdir (const char \*path, int mode) {/int book_u_mkdir (const char *path, int mode) {/' \
	           -e 's/^int u_getdent (const char \*path, int index, struct dir_entry \*buf) {/int book_u_getdent (const char *path, int index, struct dir_entry *buf) {/' -e 's/^int u_readlink (char \*path, char \*restrict buf, size_t bufsize) {/int book_u_readlink (char *path, char *restrict buf, size_t bufsize) {/' -e 's/^int u_chown (const char \*path, short owner, short group) {/int book_u_chown (const char *path, short owner, short group) {/' -e 's/^int u_chmod (const char \*path, word mode) {/int book_u_chmod (const char *path, word mode) {/' -e 's/^int mx_pathname_to_ino (int device, const char \*path) {/int book_mx_pathname_to_ino (int device, const char *path) {/' $(GENDIR)/ulix-port.c && rm $(GENDIR)/ulix-port.c.bak   # DBG-HTTP: readblock and mx_pathname_to_ino are timed in dbg_http.c (only with debug=http)
	grep -q 'book_scheduler (context_t' $(GENDIR)/ulix-port.c && grep -q 'book_deblock (thread_id' $(GENDIR)/ulix-port.c && grep -q 'book_u_kill (int' $(GENDIR)/ulix-port.c && grep -q 'book_mutex_lock (lock' $(GENDIR)/ulix-port.c && grep -q 'book_u_read (int' $(GENDIR)/ulix-port.c && grep -q 'book_u_write (int' $(GENDIR)/ulix-port.c && grep -q 'book_u_close (int' $(GENDIR)/ulix-port.c && grep -q 'book_u_reopen (int' $(GENDIR)/ulix-port.c && grep -q 'book_u_open (char' $(GENDIR)/ulix-port.c && grep -q 'book_u_mkdir (const' $(GENDIR)/ulix-port.c && grep -q 'book_u_stat (const' $(GENDIR)/ulix-port.c && grep -q 'book_u_chmod (const' $(GENDIR)/ulix-port.c
	python3 tools/fatpatch.py $(GENDIR)/ulix-port.c        # the FS_FAT cases of the book's file system layer (chapter "Mounting")

BOOKFLAGS = -mno-outline-atomics -std=gnu99 $(OPT) -g -ffreestanding -nostdlib -nostdinc -fno-builtin -fno-stack-protector \
            -mgeneral-regs-only -Wall -Wno-unused -Wno-pointer-sign -I$(GENDIR)

ulix-port.o: $(GENDIR)/ulix-port.c
	$(CC) $(BOOKFLAGS) -c -o $@ $<

bookfs_test.o: bookfs_test.c $(GENFILES) $(GENDIR)/ulix-api.h
	$(CC) $(BOOKFLAGS) -Dhash=bookfs_unused_hash -c -o $@ $<

arch_thread.o: arch_thread.c $(GENFILES) $(GENDIR)/ulix-api.h
	$(CC) $(BOOKFLAGS) -Dhash=arch_unused_hash -c -o $@ $<

stats.o: stats.c $(GENFILES) $(GENDIR)/ulix-api.h
dbg_http.o: dbg_http.c $(GENFILES) $(GENDIR)/ulix-api.h   # DBG-HTTP
netd.o: netd.c $(GENFILES) $(GENDIR)/ulix-api.h
	$(CC) $(BOOKFLAGS) -Dhash=netd_unused_hash -c -o $@ $<

linux_abi.o: linux_abi.c events.h $(GENFILES) $(GENDIR)/ulix-api.h
events.o: events.c events.h $(GENFILES) $(GENDIR)/ulix-api.h
fastfs.o: fastfs.c $(GENFILES) $(GENDIR)/ulix-api.h
	$(CC) $(BOOKFLAGS) -c -o $@ $<

pipes.o: pipes.c $(GENFILES) $(GENDIR)/ulix-api.h
	$(CC) $(BOOKFLAGS) -c -o $@ $<

pty.o: pty.c $(GENFILES) $(GENDIR)/ulix-api.h
	$(CC) $(BOOKFLAGS) -c -o $@ $<

sockets.o: sockets.c $(GENFILES) $(GENDIR)/ulix-api.h
	$(CC) $(BOOKFLAGS) -c -o $@ $<

net_syscalls.o: net_syscalls.c $(GENFILES) $(GENDIR)/ulix-api.h
	$(CC) $(BOOKFLAGS) -Dhash=netsys_unused_hash -c -o $@ $<

arch_clock.o: arch_clock.c $(GENFILES) $(GENDIR)/ulix-api.h
	$(CC) $(BOOKFLAGS) -Dhash=clock_unused_hash -c -o $@ $<

arch_console.o: arch_console.c $(GENFILES) $(GENDIR)/ulix-api.h
	$(CC) $(BOOKFLAGS) -Dhash=console_unused_hash -c -o $@ $<

thread_test.o: thread_test.c $(GENFILES) $(GENDIR)/ulix-api.h
	$(CC) $(BOOKFLAGS) -Dhash=thread_unused_hash -c -o $@ $<

proc_test.o: proc_test.c $(GENFILES) $(GENDIR)/ulix-api.h
	$(CC) $(BOOKFLAGS) -Dhash=proc_unused_hash -c -o $@ $<

# the book defines hash() inside its prototype chunk; rename it here so it is only linked once
glue.o: glue.c $(GENFILES) $(GENDIR)/ulix-api.h
	$(CC) $(BOOKFLAGS) -Dhash=glue_unused_hash -c -o $@ $<

irq.o mmu.o virtio.o sdcard.o dt.o gic.o smp.o kmain.o kmain-console.o kmain-shell.o kmain-net.o kmain-wifi.o: plat.h gic.h smp.h ulix.h arch_pte.h
arch_swap.o arch_thread.o linux_abi.o: arch_pte.h                              # (the borders of the address space: all files must agree)
virtionet.o genet.o netdev.o net.o ip6.o tcp.o dhcp.o dns.o netconf.o echo.o net_test.o rcconf.o sntp.o: net.h plat.h ulix.h cache.h delay.h
random.o: plat.h ulix.h cache.h
mbox.o ramfb.o fb.o fbcon.o: plat.h ulix.h cache.h fb.h
pci.o xhci.o usbhid.o usbaudio.o: plat.h ulix.h cache.h delay.h usb.h
xhci.o usbaudio.o: audio.h
usbd.o: usbd.c usb.h $(GENFILES) $(GENDIR)/ulix-api.h
	$(CC) $(BOOKFLAGS) -Dhash=usbd_unused_hash -c -o $@ $<
fat.o: fat.c fat.h
audio.o pwmaudio.o: audio.h audioring.h plat.h gic.h cache.h delay.h ulix.h
wifi.o: wifi.h ulix.h
sdhci.o sdcard.o sdio.o: sdhci.h delay.h ulix.h
sdio.o: sdiocalc.h wifibus.h plat.h fb.h
bwfm.o fakechip.o wifi_selftest.o: wifi.h bwfmbus.h bwfmproto.h fakechip.h net.h ulix.h
wifinet.o wififake.o: net.h wifi.h wifinet.h plat.h ulix.h
wifisys.o: wifisys.c wifi.h wifinet.h wifiabi.h $(GENFILES) $(GENDIR)/ulix-api.h
	$(CC) $(BOOKFLAGS) -Dhash=wifisys_unused_hash -c -o $@ $<
v3dsys.o: v3dsys.c $(GENFILES) $(GENDIR)/ulix-api.h
	$(CC) $(BOOKFLAGS) -Dhash=v3dsys_unused_hash -c -o $@ $<
bt.o: btabi.h plat.h gic.h ulix.h
v3d.o v3dmodel.o: v3d.h plat.h ulix.h cache.h delay.h
hdmiaudio.o: audio.h hdmicalc.h plat.h gic.h cache.h delay.h fb.h ulix.h
pipes.o linux_abi.o: audio.h
fatvfs.o: fatvfs.c fat.h usb.h $(GENFILES) $(GENDIR)/ulix-api.h
	$(CC) $(BOOKFLAGS) -I. -c -o $@ $<
# the screen code moves megabytes (a scroll): optimised, but without the "replace this loop by a call of memmove" (the kernel has none)
fbcon.o: fbcon.c libc/termcore.h
	$(CC) $(CFLAGS) -O2 -fno-tree-loop-distribute-patterns -c -o $@ $<
# the fonts of the HDMI console: C table made from the BDF files of Terminus (third_party/terminus, SIL OFL 1.1)
FONTS = ../third_party/terminus/ter-u16n.bdf ../third_party/terminus/ter-u24n.bdf ../third_party/terminus/ter-u28n.bdf ../third_party/terminus/ter-u32n.bdf
$(GENDIR)/font.c: tools/bdf2c.py $(FONTS)
	mkdir -p $(GENDIR)
	python3 tools/bdf2c.py $(FONTS) > $@
fbfont.o: $(GENDIR)/font.c fb.h
	$(CC) $(CFLAGS) -I. -c -o $@ $<
input.o usbhid.o pipes.o: input.h
usbhid.o: keymap.h

%.o: %.S $(GENDIR)/ulix-decl.h
	$(CC) $(CFLAGS) -c -o $@ $<

%.o: %.c $(GENDIR)/ulix-decl.h
	$(CC) $(CFLAGS) -c -o $@ $<

# ---- Raspberry Pi 4B (see PRINCIPLES.md) ----
# The same sources as for qemu; only the boot code (which GByte holds the console UART) and the load address differ: the
# firmware loads kernel8.img at 0x80000.  The kernel finds everything else in the device tree that the firmware hands over.
start-rpi4.o: start.S
	$(CC) $(CFLAGS) -DBOOT_DEV_GB=3 -c -o $@ $<

ulix-rpi4.elf: $(filter-out start.o,$(OBJS)) start-rpi4.o ulix.ld
	$(LD) -T ulix.ld --defsym=KERNEL_PA=0x80000 -o $@ $(filter-out start.o,$(OBJS)) start-rpi4.o

kernel8.img: ulix-rpi4.elf
	$(OBJCOPY) -O binary $< $@

# the same for the console test and for the system with login and shell (they differ from the test kernel in kmain only)
ulix-rpi4-console.elf: $(filter-out start.o kmain.o,$(OBJS)) start-rpi4.o kmain-console.o ulix.ld
	$(LD) -T ulix.ld --defsym=KERNEL_PA=0x80000 -o $@ $(filter-out start.o kmain.o,$(OBJS)) start-rpi4.o kmain-console.o

ulix-rpi4-shell.elf: $(filter-out start.o kmain.o,$(OBJS)) start-rpi4.o kmain-shell.o ulix.ld
	$(LD) -T ulix.ld --defsym=KERNEL_PA=0x80000 -o $@ $(filter-out start.o kmain.o,$(OBJS)) start-rpi4.o kmain-shell.o

kernel8-console.img: ulix-rpi4-console.elf
	$(OBJCOPY) -O binary $< $@

kernel8-shell.img: ulix-rpi4-shell.elf
	$(OBJCOPY) -O binary $< $@

# qemu's raspi4b machine gets no device tree from a firmware: this one describes what it has (rpi4-qemu.dts)
rpi4-qemu.dtb: rpi4-qemu.dts
	dtc -I dts -O dtb -o $@ $<

# the SD card: partition table, a boot partition (empty here) and the three disks as partitions of type 0x81
sd.img: tools/make_sdcard.py $(DISK) $(DISK2) $(DISK3)
	python3 tools/make_sdcard.py $@ $(DISK) $(DISK2) $(DISK3)

# The SD card for the real board: the same card image, but with the boot partition filled: the firmware files (not in the
# repository: put start4.elf, fixup4.dat and bcm2711-rpi-4-b.dtb from github.com/raspberrypi/firmware, directory boot/, into
# the directory firmware/), config.txt, cmdline.txt (maxcpus=1: the other cores wait in a spin table, see dt.c) and the kernel.
# Write it to a card with: sudo dd if=sd-pi.img of=/dev/rdiskN bs=4m   (N: see "diskutil list"; unmount the card first)
sd-pi.img: kernel8-shell.img rpi4-config.txt rpi4-cmdline.txt tools/make_sdcard.py $(DISK) $(DISK2) $(DISK3)
	rm -rf sd-boot && mkdir sd-boot
	if [ -d firmware ]; then cp -R firmware/. sd-boot/; else echo "note: no directory firmware/: the boot partition lacks the firmware files"; fi
	if [ ! -d firmware-bt ]; then echo "note: no directory firmware-bt/: the root file system has no Bluetooth firmware (make bt-firmware fetches it)"; fi
	if [ ! -d firmware-wifi ]; then echo "note: no directory firmware-wifi/: the root file system has no Wi-Fi firmware (make wifi-firmware fetches it)"; fi
	cp rpi4-config.txt sd-boot/config.txt
	cp rpi4-cmdline.txt sd-boot/cmdline.txt
	cp kernel8-shell.img sd-boot/kernel8.img
	python3 tools/make_sdcard.py --boot sd-boot $@ $(DISK) $(DISK2) $(DISK3)

# The Wi-Fi firmware of the Pi 4B (not part of the repository, its licence asks you to accept it yourself): into firmware-wifi/, then make disk.img sd-pi.img
wifi-firmware:
	sh tools/fetch_wifi_firmware.sh

# The Bluetooth firmware of the same chip, the same way: into firmware-bt/
bt-firmware:
	sh tools/fetch_bt_firmware.sh

# the system with login and shell on the emulated Pi (Ctrl-A X leaves qemu)
run-rpi4-shell: kernel8-shell.img rpi4-qemu.dtb sd.img
	qemu-system-aarch64 -M raspi4b -dtb rpi4-qemu.dtb -serial stdio -display none -kernel kernel8-shell.img -snapshot \
		-drive file=sd.img,if=sd,format=raw

run-rpi4: kernel8.img rpi4-qemu.dtb sd.img
	qemu-system-aarch64 -M raspi4b -dtb rpi4-qemu.dtb -serial stdio -display none -kernel kernel8.img -snapshot \
		-drive file=sd.img,if=sd,format=raw

run: ulix.bin
	qemu-system-aarch64 -M virt -cpu cortex-a72 -m 128 -nographic -kernel ulix.bin \
		-snapshot -drive file=$(DISK),format=raw,if=none,id=hd0 -device virtio-blk-device,drive=hd0

# Run the kernel tests on a copy of the disk WITHOUT -snapshot, then check the file system of the
# modified copy on the host with an independent program (tools/minix_check.py).
verify: ulix.bin $(DISK)
	cp $(DISK) disk-after.img
	( qemu-system-aarch64 -M virt -cpu cortex-a72 -m 128 -display none -serial file:verify.log -monitor none \
	    -kernel ulix.bin -drive file=disk-after.img,format=raw,if=none,id=hd0 -device virtio-blk-device,drive=hd0 & \
	  P=$$!; sleep 45; kill $$P ) 2>/dev/null; true
	grep -E "FAIL|RESULT" verify.log; true
	python3 tools/minix_check.py disk-after.img --files > verify-fs.log; grep -E "keep|d1/|inodes|leaked|PROBLEM" verify-fs.log; \
	  ! grep -q "PROBLEM:" verify-fs.log

# the same kernel tests on several machines; the kernel finds everything in the device tree that qemu passes
MACHINES = "virt,gic-version=2|-smp 1" "virt,gic-version=3|-smp 1" "virt,gic-version=2|-smp 2" "virt,gic-version=3|-smp 2" \
           "virt,gic-version=2|-smp 4" "virt,gic-version=3,virtualization=on|-smp 4" "virt,gic-version=3,virtualization=on|-smp 2"
machines: ulix.bin ulix-console.bin ulix-shell.bin $(DISK)
	@for cfg in $(MACHINES); do M=$${cfg%%|*}; X=$${cfg##*|}; printf "  %-48s " "$$M $$X"; \
	  tools/run_kernel_tests.sh ulix.bin $(DISK) machine.log -M $$M $$X | tr '\n' ' ' | sed 's/RESULT: //'; echo; \
	  grep -q "^RESULT: all checks passed" machine.log || exit 1; done
	@for mem in 64 512 1024 3072; do printf "  %-48s " "RAM $$mem MByte, 2 CPUs"; QEMU_MEM=$$mem \
	  tools/run_kernel_tests.sh ulix.bin $(DISK) machine.log -smp 2 | tr '\n' ' ' | sed 's/RESULT: //'; echo; \
	  grep -q "^RESULT: all checks passed" machine.log || exit 1; done
	@echo "  console test and shell test with 2 CPUs and GICv3"
	QEMU_M=virt,gic-version=3 QEMU_EXTRA="-smp 2" python3 tools/console_test.py ulix-console.bin $(DISK) | tail -1
	QEMU_M=virt,gic-version=3 QEMU_EXTRA="-smp 2" python3 tools/shell_test.py ulix-shell.bin $(DISK) | tail -1

# Use the system: boots /init -> login -> shell on this terminal. Ctrl-C ends the foreground program, Ctrl-T 2 switches
# to terminal 2, Ctrl-] opens the kernel shell, Ctrl-A X leaves qemu. Changes to the disk are discarded (-snapshot).
# The ports of the machine are passed on to this Mac, on 127.0.0.1 only:
#   http://localhost:8080/          the web server /musl/hello_http.py (start it in the shell first)
#   telnet localhost 2323           telnet (login on terminal 5)
#   ssh -p 2222 localhost           ssh (login on terminal 5)      scp -P 2223 FILE localhost:   (scp server)
run-shell: ulix-shell.bin $(DISK)
	qemu-system-aarch64 -M virt -cpu cortex-a72 -m 128 -nographic -kernel ulix-shell.bin -snapshot \
		-drive file=$(DISK),format=raw,if=none,id=hd0 -device virtio-blk-device,drive=hd0 \
		-device virtio-rng-device \
		-netdev user,id=n0,hostfwd=tcp:127.0.0.1:8080-10.0.2.15:8080,hostfwd=tcp:127.0.0.1:2323-10.0.2.15:23,hostfwd=tcp:127.0.0.1:2222-10.0.2.15:22,hostfwd=tcp:127.0.0.1:2223-10.0.2.15:2222 \
		-device virtio-net-device,netdev=n0

# Everything: kernel test suites (EL1 with the legacy and EL2 with the modern virtio transport), the file system
# check of the modified image, the console test and the complete shell session.
check: ulix.bin ulix-console.bin ulix-shell.bin $(DISK)
	@echo "== kernel tests, started at EL1, virtio legacy transport"
	tools/run_kernel_tests.sh ulix.bin $(DISK) check-el1.log
	@echo "== kernel tests, started at EL2, virtio modern transport"
	tools/run_kernel_tests.sh ulix.bin $(DISK) check-el2.log -M virt,virtualization=on -global virtio-mmio.force-legacy=false
	@echo "== kernel tests on other machines: GICv2 and GICv3, 1, 2 and 4 CPUs, EL1 and EL2, 64 MByte to 2 GByte of RAM"
	$(MAKE) --no-print-directory machines
	@echo "== write tests on a copy of the disk, then independent check of the file system"
	$(MAKE) --no-print-directory verify
	@echo "== console test"
	$(MAKE) --no-print-directory console-test
	@echo "== shell session"
	$(MAKE) --no-print-directory shell-test
	@echo "== ALL TESTS PASSED"

# The same tests as "check", all at once: one qemu per test, JOBS of them in parallel (make pcheck JOBS=8), logs in check-logs/
JOBS ?= 6
pcheck: ulix.bin ulix-console.bin ulix-shell.bin ulix-net.bin kernel8.img kernel8-console.img kernel8-shell.img rpi4-qemu.dtb sd.img $(DISK) $(DISK2) $(DISK3)
	DISK=$(DISK) DISK2=$(DISK2) DISK3=$(DISK3) tools/parallel_check.sh $(JOBS)

# The serial disk: the kernel tests with a second serial port, which tools/serial_disk.py serves from a copy of disk3.img
sdisk-test: ulix.bin $(DISK) $(DISK3)
	python3 tools/sdisk_test.py ulix.bin $(DISK) $(DISK3)

# /dev/input: keys and mouse of qemu's USB devices reach a program (chapter "Input Events")
input-test: ulix-shell.bin $(DISK)
	python3 tools/input_test.py ulix-shell.bin $(DISK)

# the network thread (netd): the console kernel with "netecho" answers on port 7 while it runs its program
netd-test: ulix-console.bin $(DISK)
	python3 tools/netd_test.py ulix-console.bin $(DISK)

# TLS: the https client against a test authority and a TLS 1.2 server of the host, random numbers, SNTP, the tls_enable switch (needs openssl on the host)
https-test: ulix-shell.bin $(DISK)
	python3 tools/https_test.py ulix-shell.bin $(DISK)

# the SSH server: the ssh client of the host logs in on terminal 5 (needs ssh, ssh-keyscan and ssh-keygen on the host)
ssh-test: ulix-shell.bin $(DISK)
	python3 tools/ssh_test.py ulix-shell.bin $(DISK)

# a cable that is plugged in after the boot: the network thread asks DHCP by itself
dhcp-retry-test: ulix-console.bin $(DISK)
	python3 tools/dhcp_retry_test.py ulix-console.bin $(DISK)

# conformance tests of the C library (chapter "Conformance Tests for the C Library"): libctest, filetest, localetest, threadtest in a login session
libc-test: ulix-shell.bin $(DISK)
	python3 tools/libc_test.py ulix-shell.bin $(DISK)

# the telnet server: a client of the host logs in on terminal 5, runs programs, hangs up; the server can be switched off in /etc/rc.conf
telnet-test: ulix-shell.bin $(DISK)
	python3 tools/telnet_test.py ulix-shell.bin $(DISK)

# server sockets for programs: the program echod listens and accepts (chapter "Servers as programs")
listen-test: ulix-shell.bin $(DISK)
	python3 tools/listen_test.py ulix-shell.bin $(DISK)

# user-space services: service, daemon, /etc/rc.d, pid file, start at boot (chapter "Daemons and services")
daemon-test: ulix-shell.bin $(DISK)
	python3 tools/daemon_test.py ulix-shell.bin $(DISK)

# CPython: the interpreter runs scripts in a login session (chapter "Python"; needs libc/build/python.elf, see PYTHON in this Makefile)
python-test: ulix-shell.bin $(DISK)
	python3 tools/python_test.py ulix-shell.bin $(DISK)

# a web server in Python (libc/hello_http.py): the host asks it with curl (sockets: listen and accept)
httpd-test: ulix-shell.bin $(DISK)
	python3 tools/httpd_test.py ulix-shell.bin $(DISK)

# scp: the host's scp copies files to and from the machine (sshd, port 2222)
scp-test: ulix-shell.bin $(DISK)
	python3 tools/scp_test.py ulix-shell.bin $(DISK)

# tar and unzip (libarchive): packs, lists and unpacks tar, tar.gz and zip files in a login session
archive-test: ulix-shell.bin $(DISK)
	python3 tools/archive_test.py ulix-shell.bin $(DISK)

# the GUI toolkit (chapter "The GUI Toolkit"): LVGL, the port layer, the font and the icons draw a small screen into memory and the pixels are checked (no window server needed)
lvgl-test: ulix-shell.bin $(DISK)
	python3 tools/lvgl_test.py ulix-shell.bin $(DISK)
.PHONY: lvgl-test

# the text editor nano (chapter "nano"): typing, editing, colours, saving in a login session and through telnet
nano-test: ulix-shell.bin $(DISK)
	python3 tools/nano_test.py ulix-shell.bin $(DISK)

# sockets for programs: a program of /musl talks to TCP and UDP servers of the host (chapter "Sockets for Programs")
socket-test: ulix-shell.bin $(DISK)
	python3 tools/socket_test.py ulix-shell.bin $(DISK)

# USB hot plug: devices are plugged in and pulled out through qemu's monitor (xHCI, hub, keyboard, mouse, stick; needs mtools)
usb-test: ulix-shell.bin $(DISK)
	python3 tools/usb_hotplug_test.py ulix-shell.bin $(DISK)

# sound from a USB headset or speaker (chapters "USB" and "Sound"): qemu's usb-audio writes what the machine sends to a WAV file, which the test analyses
usbaudio-test: ulix-shell.bin $(DISK)
	python3 tools/usbaudio_test.py ulix-shell.bin $(DISK)

# sound (chapter "Sound"): the ring buffer on the host, then /dev/audio and the program play in qemu (null driver)
audio-test: ulix-shell.bin $(DISK)
	mkdir -p $(GENDIR)
	cc -Wall -Werror -I. -o $(GENDIR)/audio_ring_test tools/audio_ring_test.c && $(GENDIR)/audio_ring_test
	cc -Wall -Werror -I. -o $(GENDIR)/hdmi_audio_test tools/hdmi_audio_test.c && $(GENDIR)/hdmi_audio_test
	python3 tools/audio_test.py ulix-shell.bin $(DISK)

# SDIO (chapter "Wi-Fi"): the pure parts on the host: command arguments, answers, the cutting of a transfer, the CIS, the register rule of the Arasan controller.
# Nothing here says anything about the board: the SDIO code has not run on one yet.
sdio-test:
	mkdir -p $(GENDIR)
	cc -Wall -Werror -I. -o $(GENDIR)/sdio_test tools/sdio_test.c && $(GENDIR)/sdio_test

# the sound mixer (chapter "The Mixer Daemon"): the mixing arithmetic on the host, named AF_UNIX sockets, then two clients at once in qemu (null driver)
mixer-test: ulix-shell.bin $(DISK)
	mkdir -p $(GENDIR)
	cc -Wall -Werror -Ilibc -o $(GENDIR)/mixcore_test tools/mixcore_test.c -lm && $(GENDIR)/mixcore_test
	python3 tools/mixer_test.py ulix-shell.bin $(DISK)

# The frame buffer of qemu's virt machine, ramfb (chapter "Screen"): console on the screen, /dev/fb0, fbdemo, fbbench, a USB keyboard; screen dumps of qemu
ramfb-test: ulix-shell.bin $(DISK)
	QEMU_PORT=$${QEMU_PORT:-47620} python3 tools/ramfb_test.py ulix-shell.bin $(DISK)

# The window server and its example client (chapter "The Window Server" of lit/winsrv.nw): winsrv and wintest started in qemu, mouse and keyboard through the monitor, screen dumps
.PHONY: gui-test
gui-test: ulix-shell.bin $(DISK)
	QEMU_PORT=$${QEMU_PORT:-47800} python3 tools/gui_test.py ulix-shell.bin $(DISK)

# The terminal window (chapter "The Terminal Window" of lit/winterm.nw): winsrv and winterm in qemu, text read off the screen dumps
# 3D graphics (chapters "The V3D GPU" of lit/v3d.nw and "3D Graphics: Mesa" of lit/mesa.nw): softpipe, the driver with the model of the GPU, windows; needs MESA=1
.PHONY: gl-test
gl-test: ulix-shell.bin $(DISK)
	QEMU_PORT=$${QEMU_PORT:-47920} python3 tools/gl_test.py ulix-shell.bin $(DISK)
.PHONY: winterm-test
winterm-test: ulix-shell.bin $(DISK)
	QEMU_PORT=$${QEMU_PORT:-47840} python3 tools/winterm_test.py ulix-shell.bin $(DISK)
# The file manager (chapter "The File Manager" of lit/files.nw): the operations of libc/files_ops.h on the host, then /musl/files in qemu with screen dumps
.PHONY: files-test
files-test: ulix-shell.bin $(DISK)
	mkdir -p $(GENDIR)
	cc -Wall -Werror -Ilibc -o $(GENDIR)/files_test tools/files_test.c && $(GENDIR)/files_test
	QEMU_PORT=$${QEMU_PORT:-47860} python3 tools/files_test.py ulix-shell.bin $(DISK)

# films (chapter "Playing Video" of lit/film.nw): decoding, a window with sound, pause, jump, a web server with and without TLS; needs the submodule ffmpeg
.PHONY: video-test
video-test: ulix-shell.bin $(DISK)
	QEMU_PORT=$${QEMU_PORT:-47960} python3 tools/video_test.py ulix-shell.bin $(DISK)

# the text browser (chapter "A Text Browser: Links" of lit/links.nw) against a web server on the host
.PHONY: links-test ffneeds-test bigfile-test share-test
links-test: ulix-shell.bin $(DISK)
	QEMU_PORT=$${QEMU_PORT:-47970} python3 tools/links_test.py ulix-shell.bin $(DISK)

# Firefox in a window of qemu, to try it by hand: make try-firefox URL=https://... (firefox.img: tools/firefox/make-disk.py)
try-firefox: ulix-shell.bin firefox.img
	python3 tools/firefox/try-firefox.py ulix-shell.bin firefox.img $(if $(URL),'$(URL)')

# what Firefox needs from the system (chapter "What Firefox Needs" of lit/firefox.nw)
ffneeds-test: ulix-shell.bin $(DISK)
	python3 tools/ffneeds_test.py ulix-shell.bin $(DISK)

# files of more than 64 MByte (the same chapter): on a bigger copy of the root disk and on a second disk, both in a temporary directory
bigfile-test: ulix-shell.bin $(DISK)
	QEMU_PORT=$${QEMU_PORT:-47990} python3 tools/bigfile_test.py ulix-shell.bin $(DISK)

# one copy of a file for all processes that map it (the same chapter)
share-test: ulix-shell.bin $(DISK)
	QEMU_PORT=$${QEMU_PORT:-48000} python3 tools/share_test.py ulix-shell.bin $(DISK)

# SpiderMonkey, the JavaScript engine of Firefox (the same chapter; ARM64-PORT.md, section 97.8). Needs third_party/firefox and tools/fetch-firefox-tools.sh.
# js-test: our test, half a minute; jit-test: each 60th of Mozilla's own tests (JIT_EVERY=1: all 8600, most of an hour)
.PHONY: js js-test jit-test
JS = host-tools/firefox-js/obj/dist/bin/js
JIT_EVERY ?= 60
js: $(MUSL_PROGS)
	tools/firefox/configure-js.sh build
js-test: ulix-shell.bin $(DISK)
	RAM=1024 QEMU_PORT=$${QEMU_PORT:-48010} python3 tools/js_test.py ulix-shell.bin $(DISK) $(JS)
jit-test: ulix-shell.bin $(DISK)
	QEMU_PORT=$${QEMU_PORT:-48020} python3 tools/jit_tests.py ulix-shell.bin $(DISK) $(JS) --every=$(JIT_EVERY)

# the pool of pseudo terminals (chapter "Servers as programs"): two shells at once on pairs, sizes, SIGWINCH, hang-up (qemu virt, an ordinary user)
pty-test: ulix-shell.bin $(DISK)
	python3 tools/pty_test.py ulix-shell.bin $(DISK)

# the terminal emulator of the HDMI console (chapter "Screen: the HDMI Console"): termcore.h alone on the host, fed with the output of ls, nano and ncurses
termcore-test:
	mkdir -p $(GENDIR)
	cc -Wall -Werror -Ilibc -o $(GENDIR)/termcore_test tools/termcore_test.c && $(GENDIR)/termcore_test

# Wi-Fi setup (chapter "Setting up Wi-Fi"): the parser of /etc/wifi.conf on the host, then wifisetup and wifid with the fake Wi-Fi driver in qemu (wifi=fake)
wifisetup-test: ulix-shell.bin $(DISK)
	mkdir -p $(GENDIR)
	cc -Wall -Werror -Ilibc -o $(GENDIR)/wificonf_test tools/wificonf_test.c && $(GENDIR)/wificonf_test
	python3 tools/wifisetup_test.py ulix-shell.bin $(DISK)

# Bluetooth (chapter "Bluetooth"): arithmetic, bt.conf and report maps on the host, then btsetup and btd on qemu's Raspberry Pi with a model of the chip on the second serial port
bt-test: bt-host-test kernel8-shell.img rpi4-qemu.dtb $(DISK) $(DISK2) $(DISK3)
	python3 tools/bt_test.py kernel8-shell.img
bt-host-test: libc/btcrypto.h libc/btconf.h libc/hidmap.h
	mkdir -p $(GENDIR)
	cc -Wall -Werror -Ilibc -o $(GENDIR)/bt_test tools/bt_test.c && $(GENDIR)/bt_test
.PHONY: bt-test bt-host-test bt-firmware

# The network: the net test kernel talks to a Python program on the host through qemu's user-mode network
net-test: ulix-net.bin
	python3 tools/net_test.py ulix-net.bin

# the Wi-Fi driver: the host test of the protocol functions, then the driver against the fake chip in qemu
wifi-test: ulix-wifi.bin
	mkdir -p $(GENDIR)
	cc -Wall -Werror -I. -o $(GENDIR)/wifi_test tools/wifi_test.c && $(GENDIR)/wifi_test
	python3 tools/wifi_test.py ulix-wifi.bin

# Interactive console test: types into the UART of a second kernel image and checks the answers
console-test: ulix-console.bin $(DISK)
	python3 tools/console_test.py ulix-console.bin $(DISK)

# A complete session: init, login, shell and the programs of lib-build/tools
shell-test: ulix-shell.bin $(DISK)
	python3 tools/shell_test.py ulix-shell.bin $(DISK)

clean:
	$(MAKE) -C user clean
	rm -rf gen
	$(MAKE) -C userland clean
	rm -rf check-logs
	rm -rf sd-boot; rm -f sd.img sd-pi.img kernel8*.img ulix-rpi4*.elf start-rpi4.o rpi4-qemu.dtb
	rm -f disk2.img disk3.img verify-fs.log check-el1.log check-el2.log *.o ulix.elf ulix-console.elf ulix-shell.elf disk.img disk-after.img verify.log bad-arch.elf bad-wx.elf

# stress test (chapter "Stress Tests"): /musl/stress from many processes at once, watched from the host; about 2 minutes by default.
# Long runs: make stress-test STRESS_SECONDS=900 STRESS_CONFIGS="1:0:128 2:1:64 4:1:128 4:0:64" STRESS_ROUNDS=4 (SMP:FAST:MByte, FAST=1 uses hvf)
stress-test: ulix-shell.bin $(DISK) $(DISK2) $(DISK3)
	python3 tools/stress_test.py ulix-shell.bin $(DISK) $(DISK2) $(DISK3)

# Kernel parts of the window server (chapter "Kernel Support for a Window Server"): the keymap on the host, then named shared memory, 64 sockets, the owner of
# the keyboard (qemu virt) and the owner of the screen (qemu raspi4b, screen dumps)
gui-kernel-test: ulix-shell.bin kernel8-shell.img rpi4-qemu.dtb sd.img $(DISK)
	mkdir -p $(GENDIR)
	cc -Wall -Werror -o $(GENDIR)/keymap_test tools/keymap_test.c && $(GENDIR)/keymap_test
	python3 tools/gui_kernel_test.py ulix-shell.bin $(DISK) kernel8-shell.img sd.img

# The desktop (chapter "The Desktop" of lit/desktop.nw): startx, desktop and panel in qemu, screen dumps, mouse and keyboard through the monitor
.PHONY: desktop-test
desktop-test: ulix-shell.bin $(DISK)
	QEMU_PORT=$${QEMU_PORT:-47820} python3 tools/desktop_test.py ulix-shell.bin $(DISK)
