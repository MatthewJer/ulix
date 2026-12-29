# User programs linked with musl (unmodified, third_party/musl). See chapter "The C Library: musl on Ulix" (lit/libc.nw).
#
#   make              builds musl once (libc/build/musl) and every program in PROGS as build/<name>.elf
#
# The programs speak the Linux system call interface (linux_abi.c in the kernel); mark_musl.py tells the kernel's loader.

CROSS ?= aarch64-elf-
CC     = $(CROSS)gcc
MUSL   = ../../third_party/musl
B      = build
SYSROOT = $(abspath $(B)/sysroot)

# the flags of the kernel's user space: no PIC, no outlined atomics (they need a run-time check of the CPU features)
CFLAGS = -O1 -g0 -fno-pic -mno-outline-atomics -std=gnu11 -Wall

PROGS = ipctest bigtest sharetest hello cat ls filetest readtest fdtest threadtest sockettest localetest sockext chantest cxxtest cxxtest2 libctest resolvtest stress winsize evtest fbdemo fbbench play unixtest mixd mixctl mixtest wifisetup wifid btsetup btd shmtest gktest ptypool winsrv startx winterm ffneeds
ARCHIVE ?= 1
ifeq ($(ARCHIVE),1)
PROGS += bsdtar bsdunzip
endif

# nano (GNU nano, GPL-3.0-or-later, third_party/nano, chapter "nano" of lit/nano.nw): the text editor, with colours for Python, C and C++.
# It needs only the wide-character ncurses below. make NANO=0 leaves it out.
NANO ?= 1
ifeq ($(NANO),1)
PROGS += nano
endif

# The GUI toolkit (LVGL v9.6.1, third_party/lvgl, and Bootstrap Icons, third_party/bootstrap-icons; chapter "The GUI Toolkit" of lit/gui.nw): liblvgl.a, the icon
# bitmaps made at build time, and the test program /musl/lvtest. make GUI=0 leaves it all out (and then the submodules need not be there); the default is
# GUI=1 when the submodule lvgl is checked out and GUI=0 when it is not.
LVGL = $(abspath ../../third_party/lvgl)
BOOTSTRAP_ICONS = $(abspath ../../third_party/bootstrap-icons)
GUI ?= $(if $(wildcard $(LVGL)/lvgl.h),1,0)
ifeq ($(GUI),1)
PROGS += lvtest wintest desktop panel files
endif

# FFmpeg (third_party/ffmpeg, chapter "Playing Video" of lit/film.nw) and the player /musl/video. VIDEO=1 is the default when the submodule is checked out.
VIDEO ?= $(if $(wildcard ../../third_party/ffmpeg/configure),1,0)
ifeq ($(VIDEO),1)
PROGS += video
endif

# Links (third_party/links, chapter "A Text Browser: Links" of lit/links.nw): the text browser. It needs OpenSSL, zlib, bzip2 and xz below. make LINKS=0 leaves it out.
LINKS ?= $(if $(wildcard ../../third_party/openssl/Configure),1,0)
ifeq ($(LINKS),1)
PROGS += links
endif

# CPython (third_party/cpython, issue #59): make PYTHON=1 also builds build/python.elf. It is configured out of the tree for
# --host=aarch64-linux-musl with the compiler wrapper musl-cc, which links with the script musl.ld like every program here
# (the build of CPython needs a CPython of the same version on the host).
PYTHON ?= 0
ifeq ($(PYTHON),1)
PROGS += python
endif
# Mesa (third_party/mesa, chapter "3D Graphics: Mesa" of lit/mesa.nw): OpenGL and Vulkan. The default is MESA=1 when the submodule is checked out and the programs
# that build it are there (tools/fetch-mesa-tools.sh), else MESA=0. The rules are in mesa/mesa.mk.
MESA ?= $(if $(and $(wildcard ../../third_party/mesa/meson.build),$(wildcard ../host-tools/venv/bin/meson),$(wildcard ../host-tools/bison/bin/bison)),1,0)
GLPROGS = gltest
VKPROGS = vktest
BOTHPROGS = cube
ifeq ($(MESA),1)
PROGS += $(GLPROGS) $(VKPROGS) $(BOTHPROGS) v3dtest
endif
empty =
space = $(empty) $(empty)
THIRD = $(abspath ../../third_party)
CPYTHON = $(THIRD)/cpython
BUILD_PYTHON ?= $(shell command -v python3.12)

all: $(addprefix $(B)/,$(addsuffix .elf,$(PROGS)))

# musl: configure out of tree (the submodule is not touched), build the static library, install headers, libc.a and crt files
$(SYSROOT)/lib/libc.a:
	mkdir -p $(B)/musl
	cd $(B)/musl && CC=$(CROSS)gcc AR=$(CROSS)ar RANLIB=$(CROSS)ranlib CFLAGS="-O2 -fno-pic -mno-outline-atomics" \
	  $(abspath $(MUSL))/configure --target=aarch64 --disable-shared --prefix=$(SYSROOT) > configure.log 2>&1
	$(MAKE) -C $(B)/musl install > $(B)/musl/make.log 2>&1

$(B)/%.o: %.c $(SYSROOT)/lib/libc.a
	mkdir -p $(B)
	$(CC) $(CFLAGS) -nostdinc -isystem $(SYSROOT)/include -isystem $(shell $(CC) -print-file-name=include) -c -o $@ $<
$(B)/play.o $(B)/mixd.o $(B)/mixctl.o $(B)/mixtest.o: mixer.h mixcore.h
$(B)/ptypool.o: ulixpty.h
$(B)/wifisetup.o $(B)/wifid.o: ulixwifi.h wificonf.h ../wifiabi.h
$(B)/btd.o: btconf.h wificonf.h ulixwifi.h hidmap.h btcrypto.h ../btabi.h
$(B)/shmtest.o $(B)/gktest.o: ushm.h ../input.h ../keymap.h
# the window server (chapter "The Window Server", lit/winsrv.nw): the title font is made from the BDF file of Terminus at build time
$(B)/winfont.h: ../tools/winfont.py ../../third_party/terminus/ter-u16n.bdf
	mkdir -p $(B)
	python3 ../tools/winfont.py ../../third_party/terminus/ter-u16n.bdf > $@
$(B)/winsrv.o: winsrv.c winproto.h gui/guievent.h ushm.h ../input.h ../keymap.h $(B)/winfont.h
$(B)/win.o: win.c win.h winproto.h gui/guievent.h ushm.h
# the terminal window (chapter "The Terminal Window", lit/winterm.nw): no LVGL, only libwin; the fonts are made from the BDF files of Terminus at build time
$(B)/termfont.h: ../tools/termfont.py ../../third_party/terminus/ter-u16n.bdf ../../third_party/terminus/ter-u32n.bdf
	mkdir -p $(B)
	python3 ../tools/termfont.py ../../third_party/terminus/ter-u16n.bdf ../../third_party/terminus/ter-u32n.bdf > $@
$(B)/winterm.o: winterm.c win.h winproto.h termcore.h ulixpty.h ../keymap.h $(B)/termfont.h
$(B)/winterm.elf: $(B)/winterm.o $(B)/win.o musl.ld ../tools/mark_musl.py
	$(CC) -static -nostdlib -nostartfiles -mno-outline-atomics -z max-page-size=4096 -z noexecstack -T musl.ld -o $@ \
	  $(SYSROOT)/lib/crt1.o $(SYSROOT)/lib/crti.o $(B)/winterm.o $(B)/win.o $(SYSROOT)/lib/libc.a -lgcc $(SYSROOT)/lib/crtn.o
	python3 ../tools/mark_musl.py $@

# C++ (issue #43, section "C++ without a C++ library" of lit/libc.nw): no exceptions and no RTTI, because there is no C++ ABI library yet. The
# program is linked with the compiler's crtbegin.o/crtend.o, which register the call-frame tables (.eh_frame) with the unwinder of libgcc.
CRTBEGIN = $(shell $(CC) -print-file-name=crtbegin.o)
CRTEND   = $(shell $(CC) -print-file-name=crtend.o)
CXXFLAGS = -O1 -g0 -fno-pic -mno-outline-atomics -fno-exceptions -fno-rtti -fno-threadsafe-statics -Wall
$(B)/%.o: %.cc $(SYSROOT)/lib/libc.a
	mkdir -p $(B)
	$(CROSS)g++ $(CXXFLAGS) -nostdinc -isystem $(SYSROOT)/include -isystem $(shell $(CC) -print-file-name=include) -c -o $@ $<
$(B)/cxxtest.elf: $(B)/cxxtest.o musl.ld ../tools/mark_musl.py
	$(CROSS)g++ -static -nostdlib -nostartfiles -mno-outline-atomics -z max-page-size=4096 -z noexecstack -Wl,--eh-frame-hdr -T musl.ld -o $@ \
	  $(SYSROOT)/lib/crt1.o $(SYSROOT)/lib/crti.o $(CRTBEGIN) $< $(SYSROOT)/lib/libc.a -lgcc $(CRTEND) $(SYSROOT)/lib/crtn.o
	python3 ../tools/mark_musl.py $@

# with the C++ library (libcxx.mk): exceptions and RTTI on; libunwind finds the call-frame tables through dl_iterate_phdr (musl's static one, which reads the
# program headers that the start code got from the kernel in AT_PHDR)
include libcxx.mk
$(B)/cxxtest2.o: cxxtest2.cc $(CXXINC)/__config_site
	$(CROSS)g++ $(CXXCOMMON) -std=c++20 $(CXXHDRS) -c -o $@ $<
$(B)/cxxtest2.elf: $(B)/cxxtest2.o musl.ld ../tools/mark_musl.py $(SYSROOT)/lib/libc++.a $(SYSROOT)/lib/libunwind.a
	$(CROSS)g++ -static -nostdlib -nostartfiles -mno-outline-atomics -z max-page-size=4096 -z noexecstack -Wl,--eh-frame-hdr -T musl.ld -o $@ \
	  $(SYSROOT)/lib/crt1.o $(SYSROOT)/lib/crti.o $(CRTBEGIN) $< $(SYSROOT)/lib/libc++.a $(SYSROOT)/lib/libunwind.a $(SYSROOT)/lib/libc.a -lgcc $(CRTEND) $(SYSROOT)/lib/crtn.o
	python3 ../tools/mark_musl.py $@

# Shared libraries (chapter "What Firefox Needs" of lit/firefox.nw): musl once more, as libc.so (which is the dynamic linker, too), a small library and the first
# program that is linked with them. All of it is position independent; the linker's own script does (every segment on pages of its own: separate-code)
SHLIBC = $(B)/musl-shared/lib/libc.so
SHFLAGS = -O1 -g0 -mno-outline-atomics -std=gnu11 -Wall -nostdinc -isystem $(SYSROOT)/include -isystem $(shell $(CC) -print-file-name=include)
SHLINK  = -nostdlib -nostartfiles -Wl,-z,max-page-size=4096 -Wl,-z,separate-code -Wl,-z,noexecstack
$(SHLIBC):
	mkdir -p $(B)/musl-shared
	cd $(B)/musl-shared && CC=$(CROSS)gcc AR=$(CROSS)ar RANLIB=$(CROSS)ranlib CFLAGS="-O2 -mno-outline-atomics" LDFLAGS="-Wl,-z,max-page-size=4096" \
	  $(abspath $(MUSL))/configure --target=aarch64 --disable-static --prefix=/usr --syslibdir=/lib > configure.log 2>&1
	$(MAKE) -C $(B)/musl-shared lib/libc.so > $(B)/musl-shared/make.log 2>&1
$(B)/libneeds.so: libneeds.c $(SHLIBC) $(SYSROOT)/lib/libc.a Makefile
	$(CC) $(SHFLAGS) -fPIC -shared $(SHLINK) -Wl,-soname,libneeds.so -o $@ $< -L$(B)/musl-shared/lib -lc -lgcc
$(B)/ffneeds.elf: ffneeds.c $(B)/libneeds.so $(SHLIBC) ../tools/mark_musl.py Makefile
	$(CC) $(SHFLAGS) -fPIE -c -o $(B)/ffneeds.o $<
	$(CC) $(SHLINK) -Wl,-pie -Wl,-dynamic-linker,/lib/ld-musl-aarch64.so.1 -o $@ $(SYSROOT)/lib/Scrt1.o $(SYSROOT)/lib/crti.o $(B)/ffneeds.o -L$(B)/musl-shared/lib -lc -lgcc $(SYSROOT)/lib/crtn.o
	python3 ../tools/mark_musl.py $@

$(B)/%.elf: $(B)/%.o musl.ld ../tools/mark_musl.py
	$(CC) -static -nostdlib -nostartfiles -mno-outline-atomics -z max-page-size=4096 -z noexecstack -T musl.ld -o $@ \
	  $(SYSROOT)/lib/crt1.o $(SYSROOT)/lib/crti.o $< $(SYSROOT)/lib/libc.a -lgcc $(SYSROOT)/lib/crtn.o
	python3 ../tools/mark_musl.py $@

# Foreign libraries (unmodified sources in third_party/, built out of tree, installed in the sysroot so that every program can link them).
# zlib is used by the Python module of the same name and by libarchive (the tar/zip program).
$(SYSROOT)/lib/libz.a: $(SYSROOT)/lib/libc.a
	mkdir -p $(B)/zlib
	cd $(B)/zlib && CHOST=aarch64-linux-musl CC=$(abspath musl-cc) AR=$(CROSS)ar RANLIB=$(CROSS)ranlib CFLAGS="-O2" \
	  $(THIRD)/zlib/configure --static --prefix=$(SYSROOT) > configure.log 2>&1
	$(MAKE) -C $(B)/zlib install > $(B)/zlib/make.log 2>&1

# SQLite: the amalgamation (one C file) is made on the host from the sources (needs tclsh), and compiled for Ulix. No WAL and no memory-mapped
# i/o (they need shared memory and file mappings), no loadable extensions (no dlopen), temporary files in memory.
SQLITE_FLAGS = -Os -DSQLITE_THREADSAFE=1 -DSQLITE_OMIT_WAL -DSQLITE_MAX_MMAP_SIZE=0 -DSQLITE_OMIT_LOAD_EXTENSION -DSQLITE_TEMP_STORE=2 \
               -DSQLITE_OMIT_SHARED_CACHE -DSQLITE_DEFAULT_MEMSTATUS=0 -DHAVE_USLEEP=1 -DSQLITE_OMIT_DEPRECATED
$(SYSROOT)/lib/libsqlite3.a: $(SYSROOT)/lib/libc.a
	mkdir -p $(B)/sqlite
	cd $(B)/sqlite && $(THIRD)/sqlite/configure > configure.log 2>&1 && $(MAKE) sqlite3.c > make.log 2>&1
	./musl-cc -c $(SQLITE_FLAGS) -o $(B)/sqlite/sqlite3.o $(B)/sqlite/sqlite3.c
	$(CROSS)ar rcs $@ $(B)/sqlite/sqlite3.o
	cp $(B)/sqlite/sqlite3.h $(B)/sqlite/sqlite3ext.h $(SYSROOT)/include/

# libffi (for the Python module ctypes): the upstream sources need autoconf, so the few files for AArch64 are compiled here, with the
# hand-written libc/fficonfig.h (what configure would have found) and ffi.h made from include/ffi.h.in. Calls into C work; callbacks need
# memory that is writable and executable at once, which the kernel's W^X rule refuses: closures.c is replaced by ffi_closures.c (write, then switch the
# page to read+execute).
FFI_SRC = src/prep_cif.c src/types.c src/raw_api.c src/java_raw_api.c src/aarch64/ffi.c src/aarch64/sysv.S
$(SYSROOT)/lib/libffi.a: $(SYSROOT)/lib/libc.a fficonfig.h ffi_closures.c
	mkdir -p $(B)/libffi
	$(RM) $(B)/libffi/*.o $@
	sed -e 's/@VERSION@/3.4.6/' -e 's/@TARGET@/AARCH64/' -e 's/@HAVE_LONG_DOUBLE@/1/' -e 's/@FFI_EXEC_TRAMPOLINE_TABLE@/0/' $(THIRD)/libffi/include/ffi.h.in > $(B)/libffi/ffi.h
	cp $(THIRD)/libffi/src/aarch64/ffitarget.h $(B)/libffi/
	for f in $(FFI_SRC); do ./musl-cc -c -O2 -DHAVE_CONFIG_H -I. -I$(B)/libffi -I$(THIRD)/libffi/include -I$(THIRD)/libffi/src/aarch64 -I$(THIRD)/libffi/src \
	  -o $(B)/libffi/$$(basename $$f).o $(THIRD)/libffi/$$f || exit 1; done
	./musl-cc -c -O2 -I$(B)/libffi -o $(B)/libffi/ffi_closures.o ffi_closures.c
	$(CROSS)ar rcs $@ $(B)/libffi/*.o
	cp $(B)/libffi/ffi.h $(B)/libffi/ffitarget.h $(SYSROOT)/include/

# dlopen and dlsym for a static program (dlshim.c): ctypes finds the C library and the interpreter itself in a table of the symbols of the
# executable. The table is made from the finished program, so the program is linked twice: first with an empty table, then with the real one.
$(B)/dl/dlshim.o: dlshim.c $(SYSROOT)/lib/libc.a
	mkdir -p $(B)/dl
	./musl-cc -c -O1 -o $@ dlshim.c

# named semaphores for multiprocessing (semshim.c: the kernel keeps them, there is no shared memory); the linker sends the calls on semaphores to it
# (and ffi_prep_closure_loc to ffi_closures.c, which makes the closure page executable after libffi has written it)
$(B)/dl/semshim.o: semshim.c $(SYSROOT)/lib/libc.a
	mkdir -p $(B)/dl
	./musl-cc -c -O1 -o $@ semshim.c
SEMWRAP = -Wl,--wrap=sem_wait -Wl,--wrap=sem_trywait -Wl,--wrap=sem_timedwait -Wl,--wrap=sem_post -Wl,--wrap=sem_getvalue -Wl,--wrap=ffi_prep_closure_loc

# bsdtar and bsdunzip of libarchive (BSD licence): tar, zip, gzip and more in one library; with zlib. Built with cmake out of tree. Nothing else is switched
# on (no zstd, OpenSSL, xattrs, ACLs: they are libraries that are not here). make ARCHIVE=0 leaves them out.
LIBARCHIVE_OPTS = -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DCMAKE_TOOLCHAIN_FILE=$(abspath musl.cmake) -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DCMAKE_C_FLAGS=-Os \
  -DENABLE_TEST=OFF -DENABLE_CPIO=OFF -DENABLE_CAT=OFF -DENABLE_UNZIP=ON -DENABLE_TAR=ON -DENABLE_OPENSSL=OFF -DENABLE_NETTLE=OFF -DENABLE_MBEDTLS=OFF \
  -DENABLE_LIBB2=OFF -DENABLE_LZ4=OFF -DENABLE_LZO=OFF -DENABLE_LZMA=ON -DENABLE_ZSTD=OFF -DENABLE_BZip2=ON -DENABLE_LIBXML2=OFF -DENABLE_EXPAT=OFF \
  -DENABLE_PCREPOSIX=OFF -DENABLE_PCRE2POSIX=OFF -DENABLE_ICONV=OFF -DENABLE_ACL=OFF -DENABLE_XATTR=OFF -DENABLE_CNG=OFF -DENABLE_LIBGCC=OFF \
  -DENABLE_ZLIB=ON -DZLIB_ROOT=$(SYSROOT)
$(B)/bsdtar.elf: $(SYSROOT)/lib/libz.a $(SYSROOT)/lib/libbz2.a $(SYSROOT)/lib/liblzma.a musl.cmake musl.ld ../tools/mark_musl.py
	mkdir -p $(B)/libarchive
	cd $(B)/libarchive && MUSL_LDSCRIPT=$(abspath musl.ld) cmake -S $(THIRD)/libarchive -B . $(LIBARCHIVE_OPTS) > configure.log 2>&1
	cd $(B)/libarchive && MUSL_LDSCRIPT=$(abspath musl.ld) cmake --build . --target bsdtar bsdunzip -j4 > make.log 2>&1
	$(CROSS)strip -o $(B)/bsdtar.elf $(B)/libarchive/bin/bsdtar
	$(CROSS)strip -o $(B)/bsdunzip.elf $(B)/libarchive/bin/bsdunzip
	python3 ../tools/mark_musl.py $(B)/bsdtar.elf
	python3 ../tools/mark_musl.py $(B)/bsdunzip.elf
$(B)/bsdunzip.elf: $(B)/bsdtar.elf

# Links: the archive of the release is unpacked in the build directory; the wrapper finds the headers and libraries in the sysroot
LINKS_ARCHIVE = $(THIRD)/links/links-2.30.tar.bz2
LINKS_SUM = c4631c6b5a11527cdc3cb7872fc23b7f2b25c2b021d596be410dadb40315f166
$(B)/links.elf: $(LINKS_ARCHIVE) $(SYSROOT)/lib/libssl.a $(SYSROOT)/lib/libz.a $(SYSROOT)/lib/libbz2.a $(SYSROOT)/lib/liblzma.a musl.ld ../tools/mark_musl.py
	test "$$(shasum -a 256 $(LINKS_ARCHIVE) | cut -d' ' -f1)" = $(LINKS_SUM)
	mkdir -p $(B)/links && tar xjf $(LINKS_ARCHIVE) -C $(B)/links --strip-components 1
	cd $(B)/links && MUSL_LDSCRIPT=$(abspath musl.ld) CC=$(abspath musl-cc) AR=$(CROSS)ar RANLIB=$(CROSS)ranlib CFLAGS=-Os ./configure --host=aarch64-linux-musl --prefix=/usr \
	  --with-ssl=$(SYSROOT) --disable-ssl-pkgconfig --without-libevent --without-gpm --without-brotli --without-zstd --without-lzip --without-openmp --without-x > configure.log 2>&1
	cd $(B)/links && MUSL_LDSCRIPT=$(abspath musl.ld) $(MAKE) -j4 > make.log 2>&1
	$(CROSS)strip -o $@ $(B)/links/links
	python3 ../tools/mark_musl.py $@

# nano: configure out of tree (the sources are the unmodified release tarball; the generated files come with it, so aclocal, autoconf and automake are switched
# off (ACLOCAL=: ...): after a git checkout all files have the same time and make would think that Makefile.in is out of date and call automake); no translations, no libmagic (file type by contents), no spell checker
# (it starts another program). Colours, nanorc files and several buffers are on. /etc/nanorc and the syntax files in /usr/share/nano are on the disk.
$(B)/nano.elf: $(SYSROOT)/lib/libncursesw.a musl.ld ../tools/mark_musl.py
	mkdir -p $(B)/nano
	cd $(B)/nano && MUSL_LDSCRIPT=$(abspath musl.ld) CC=$(abspath musl-cc) CPP="$(abspath musl-cc) -E" AR=$(CROSS)ar RANLIB=$(CROSS)ranlib CFLAGS=-Os \
	  ACLOCAL=: AUTOCONF=: AUTOMAKE=: AUTOHEADER=: MAKEINFO=: \
	  NCURSESW_CFLAGS=-I$(SYSROOT)/include NCURSESW_LIBS="-L$(SYSROOT)/lib -lncursesw" $(THIRD)/nano/configure --host=aarch64-linux-musl \
	  --build=$$($(CPYTHON)/config.guess) --prefix=/usr --sysconfdir=/etc --disable-nls --disable-libmagic --disable-speller --disable-dependency-tracking \
	  --enable-utf8 --enable-color --enable-nanorc --enable-multibuffer > configure.log 2>&1
	cd $(B)/nano && export MUSL_LDSCRIPT=$(abspath musl.ld) && $(MAKE) -C lib > make.log 2>&1 && $(MAKE) -C src nano >> make.log 2>&1
	$(CROSS)strip -o $@ $(B)/nano/src/nano
	python3 ../tools/mark_musl.py $@

# ncurses (for the Python module curses): the wide-character version, static. There are no terminfo files on the disk: the descriptions of a few
# terminals are compiled in (--with-fallbacks). Making that table needs a tic and an infocmp that run on the host, with the same options, so a
# host copy is built first (ncurses-host). The host's infocmp writes `short` for the numbers, the target wants `int`: sed repairs the generated table.
NCURSES_TERMS = linux,vt100,vt220,xterm,xterm-256color,ansi,screen,dumb
$(SYSROOT)/lib/libncursesw.a: $(SYSROOT)/lib/libc.a
	mkdir -p $(B)/ncurses-host $(B)/ncurses
	cd $(B)/ncurses-host && $(THIRD)/ncurses/configure --without-shared --without-debug --enable-widec --without-cxx --without-cxx-binding --without-ada \
	  --without-manpages --without-tests > configure.log 2>&1 && $(MAKE) -C include > make.log 2>&1 && $(MAKE) -C ncurses >> make.log 2>&1 \
	  && $(MAKE) -C progs tic infocmp >> make.log 2>&1
	cd $(B)/ncurses && MUSL_LDSCRIPT=$(abspath musl.ld) CC=$(abspath musl-cc) CPP="$(abspath musl-cc) -E" AR=$(CROSS)ar RANLIB=$(CROSS)ranlib CFLAGS=-Os \
	  $(THIRD)/ncurses/configure --host=aarch64-linux-musl --build=$$($(CPYTHON)/config.guess) --prefix=$(SYSROOT) --without-shared --with-normal --without-debug \
	  --enable-widec --enable-overwrite --without-cxx --without-cxx-binding --without-ada --without-manpages --without-tests --without-progs --disable-database \
	  --with-fallbacks=$(NCURSES_TERMS) --with-tic-path=$(abspath $(B)/ncurses-host/progs/tic) --with-infocmp-path=$(abspath $(B)/ncurses-host/progs/infocmp) \
	  --without-gpm --disable-stripping --disable-leaks --without-pthread --disable-home-terminfo --with-build-cc=cc > configure.log 2>&1
	cd $(B)/ncurses && { $(MAKE) > make.log 2>&1 || { sed -i.bak 's/^static short \(.*_number_data\)/static int \1/' ncurses/fallback.c && $(MAKE) > make.log 2>&1; }; }
	cd $(B)/ncurses && $(MAKE) install.libs install.includes > install.log 2>&1

# OpenSSL 3.0 (Apache-2.0), for the Python modules ssl and hashlib's _hashlib (and everything else that wants the OpenSSL interface; the
# programs of the system that use TLS take BearSSL). Static, no assembler (portable C), no engines, no dlopen, no ktls. The certificate
# authorities are read from /etc/ssl/cacert.pem (--openssldir=/etc/ssl; ssl.create_default_context finds cert.pem there, see python-setup.local).
$(SYSROOT)/lib/libssl.a: $(SYSROOT)/lib/libc.a
	mkdir -p $(B)/openssl
	cd $(B)/openssl && CC=$(abspath musl-cc) AR=$(CROSS)ar RANLIB=$(CROSS)ranlib MUSL_LDSCRIPT=$(abspath musl.ld) perl $(THIRD)/openssl/Configure linux-aarch64 \
	  no-shared no-asm no-dso no-engine no-afalgeng no-async no-tests no-secure-memory no-ktls no-ssl3 no-comp --prefix=$(SYSROOT) --openssldir=/etc/ssl -Os > configure.log 2>&1
	cd $(B)/openssl && $(MAKE) build_libs -j4 > make.log 2>&1 && $(MAKE) install_dev > install.log 2>&1

# bzip2 (BSD-style licence): seven C files, compiled here (its own Makefile builds in the source tree). For the Python module bz2 and for libarchive (tar -j).
BZ2_SRC = blocksort.c bzlib.c compress.c crctable.c decompress.c huffman.c randtable.c
$(SYSROOT)/lib/libbz2.a: $(SYSROOT)/lib/libc.a
	mkdir -p $(B)/bzip2
	for f in $(BZ2_SRC); do ./musl-cc -c -Os -D_FILE_OFFSET_BITS=64 -o $(B)/bzip2/$$f.o $(THIRD)/bzip2/$$f || exit 1; done
	$(CROSS)ar rcs $@ $(B)/bzip2/*.o
	cp $(THIRD)/bzip2/bzlib.h $(SYSROOT)/include/

# xz's liblzma (public domain / 0BSD) for the Python module lzma and for libarchive (tar -J). Version 5.4.7: NOT 5.6.0 or 5.6.1 (the backdoored releases).
$(SYSROOT)/lib/liblzma.a: $(SYSROOT)/lib/libc.a musl.cmake
	mkdir -p $(B)/xz
	cd $(B)/xz && MUSL_LDSCRIPT=$(abspath musl.ld) cmake -S $(THIRD)/xz -B . -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DCMAKE_TOOLCHAIN_FILE=$(abspath musl.cmake) \
	  -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DCMAKE_C_FLAGS=-Os -DXZ_NLS=OFF -DXZ_DOC=OFF > configure.log 2>&1
	cd $(B)/xz && cmake --build . --target liblzma -j4 > make.log 2>&1
	cp $(B)/xz/liblzma.a $@
	cp -R $(THIRD)/xz/src/liblzma/api/lzma.h $(THIRD)/xz/src/liblzma/api/lzma $(SYSROOT)/include/

# GNU readline 8.2 (GPLv3+, which is the licence of this project) with the ncurses above, for the Python module readline (line editing and history)
$(SYSROOT)/lib/libreadline.a: $(SYSROOT)/lib/libncursesw.a
	mkdir -p $(B)/readline
	cd $(B)/readline && MUSL_LDSCRIPT=$(abspath musl.ld) CC=$(abspath musl-cc) AR=$(CROSS)ar RANLIB=$(CROSS)ranlib CFLAGS="-Os -std=gnu99" \
	  bash_cv_wcwidth_broken=no bash_cv_func_sigsetjmp=present bash_cv_func_ctype_nonascii=no bash_cv_must_reinstall_sighandlers=no \
	  bash_cv_func_strcoll_broken=no bash_cv_func_snprintf=yes bash_cv_func_vsnprintf=yes bash_cv_getcwd_malloc=yes bash_cv_job_control_missing=present \
	  bash_cv_sys_named_pipes=present bash_cv_unusable_rtsigs=no $(THIRD)/readline/configure --host=aarch64-linux-musl --build=$$($(CPYTHON)/config.guess) \
	  --prefix=$(SYSROOT) --disable-shared --enable-static --with-curses > configure.log 2>&1
	cd $(B)/readline && $(MAKE) static > make.log 2>&1 && $(MAKE) install-static install-headers > install.log 2>&1

# (no unlinkat: the kernel does not know the path of an open directory, so shutil.rmtree must use paths and not directory descriptors;
#  no epoll: the kernel has none, and selectors.DefaultSelector would pick it and asyncio would fail with ENOSYS; without it the poll selector is used)
$(B)/python/Makefile: $(SYSROOT)/lib/libc.a $(SYSROOT)/lib/libz.a $(SYSROOT)/lib/libsqlite3.a $(SYSROOT)/lib/libffi.a $(SYSROOT)/lib/libncursesw.a $(SYSROOT)/lib/libssl.a $(SYSROOT)/lib/libbz2.a $(SYSROOT)/lib/liblzma.a $(SYSROOT)/lib/libreadline.a musl-cc musl.ld python-setup.local Makefile
	mkdir -p $(B)/python/Modules
	cp python-setup.local $(B)/python/Modules/Setup.local          # (configure leaves an existing Setup.local alone)
	cd $(B)/python && MUSL_LDSCRIPT=$(abspath musl.ld) CC=$(abspath musl-cc) CPP="$(abspath musl-cc) -E" AR=$(CROSS)ar RANLIB=$(CROSS)ranlib \
	  READELF=$(CROSS)readelf $(CPYTHON)/configure --host=aarch64-linux-musl --build=$$($(CPYTHON)/config.guess) \
	  --with-build-python=$(BUILD_PYTHON) --disable-shared --without-ensurepip --disable-ipv6 \
	  ac_cv_file__dev_ptmx=no ac_cv_file__dev_ptc=no ac_cv_func_epoll_create=no ac_cv_func_epoll_create1=no ac_cv_func_unlinkat=no > configure.log 2>&1

# (dlundef.ld names every function of libc.a, so that ctypes can call all of them, not only the ones that Python itself uses: 150 KByte more)
PYLINK = MUSL_LDSCRIPT=$(abspath musl.ld) $(MAKE) -C $(B)/python python.exe LDFLAGS_NODIST="$(abspath $(B)/dl/dlshim.o) $(abspath $(B)/dl/semshim.o) $(abspath $(B)/dl/dlsyms.o) $(abspath $(B)/dl/dlundef.ld) $(SEMWRAP)"
$(B)/python.elf: $(B)/python/Makefile $(B)/dl/dlshim.o $(B)/dl/semshim.o FORCE ../tools/mark_musl.py gen_dlsyms.py
	python3 gen_dlsyms.py --extern $(CROSS)nm $(SYSROOT)/lib/libc.a > $(B)/dl/dlundef.ld
	python3 gen_dlsyms.py - > $(B)/dl/dlsyms.c && ./musl-cc -c -O1 -o $(B)/dl/dlsyms.o $(B)/dl/dlsyms.c
	$(PYLINK) > $(B)/python/make.log 2>&1
	python3 gen_dlsyms.py $(CROSS)readelf $(B)/python/python.exe > $(B)/dl/dlsyms.c && ./musl-cc -c -O1 -o $(B)/dl/dlsyms.o $(B)/dl/dlsyms.c
	$(RM) $(B)/python/python.exe
	$(PYLINK) >> $(B)/python/make.log 2>&1
	$(CROSS)strip -o $@ $(B)/python/python.exe
	python3 ../tools/mark_musl.py $@

ifeq ($(MESA),1)
include mesa/mesa.mk
endif

# --- FFmpeg (unmodified submodule, configured out of tree; chapter "Playing Video") ---
# Only the formats that are named here. Its licence is the LGPL, version 3 because of OpenSSL (Apache-2.0); no part under the GPL is switched on.
FFMPEG_PARTS = --enable-decoder=h264,hevc,vp8,vp9,mpeg4,aac,mp3,opus,vorbis,flac,pcm_s16le --enable-demuxer=mov,matroska,mpegts,hls,aac,mp3,ogg,flac,wav \
  --enable-parser=h264,hevc,vp8,vp9,mpeg4video,aac,mpegaudio,opus,vorbis,flac --enable-bsf=vp9_superframe_split,aac_adtstoasc --enable-protocol=file,async,http,https,tcp,udp,tls,crypto
FFMPEG_LIBS = $(addprefix $(SYSROOT)/lib/,libavformat.a libavcodec.a libswresample.a libswscale.a libavutil.a libssl.a libcrypto.a)
$(SYSROOT)/lib/libavcodec.a: $(SYSROOT)/lib/libssl.a
	mkdir -p $(B)/ffmpeg
	cd $(B)/ffmpeg && MUSL_LDSCRIPT=$(abspath musl.ld) $(THIRD)/ffmpeg/configure --prefix=$(SYSROOT) --enable-cross-compile --target-os=linux --arch=aarch64 --cpu=cortex-a72 \
	  --cc=$(abspath musl-cc) --ar=$(CROSS)ar --ranlib=$(CROSS)ranlib --nm=$(CROSS)nm --strip=$(CROSS)strip --host-cc=cc --pkg-config=false --enable-version3 --disable-autodetect \
	  --disable-everything --disable-programs --disable-doc --disable-avdevice --disable-avfilter --disable-debug --enable-openssl $(FFMPEG_PARTS) > configure.log 2>&1
	cd $(B)/ffmpeg && $(MAKE) -j4 > make.log 2>&1 && $(MAKE) install > install.log 2>&1
$(B)/video.o: video.c win.h winproto.h mixer.h mesa/screen.h $(SYSROOT)/lib/libavcodec.a
	./musl-cc -O2 -std=gnu11 -Wall -c $< -o $@
$(B)/video.elf: $(B)/video.o $(B)/win.o $(SYSROOT)/lib/libavcodec.a musl.ld ../tools/mark_musl.py
	MUSL_LDSCRIPT=musl.ld ./musl-cc -o $(@:.elf=.debug) $(B)/video.o $(B)/win.o $(FFMPEG_LIBS)
	$(CROSS)strip -o $@ $(@:.elf=.debug)
	python3 ../tools/mark_musl.py $@

# --- LVGL (unmodified submodule, built out of tree, file by file; chapter "The GUI Toolkit") ---
# Only the directories of the core, the software renderer, the widgets of lv_conf.h and tiny_ttf are compiled: not src/libs (decoders with other licences), not src/drivers,
# demos, examples, tests. A file whose feature lv_conf.h switches off compiles to nothing.
LV_DIRS = core display draw draw/sw draw/sw/blend draw/convert font/fmt_txt font/tiny_ttf indev layouts layouts/flex layouts/grid misc misc/cache misc/cache/class \
          misc/cache/instance stdlib stdlib/clib themes themes/default tick logging
LV_WIDGETS = bar button buttonmatrix checkbox dropdown image label line menu slider switch textarea
LV_SRC = $(LVGL)/src/lv_init.c $(LVGL)/src/fs/lv_fs.c $(LVGL)/src/osal/lv_os.c $(LVGL)/src/font/lv_font.c $(LVGL)/src/font/lv_font_unscii_8.c $(LVGL)/src/image/lv_bin_decoder.c $(LVGL)/src/image/lv_image_decoder.c \
         $(foreach d,$(LV_DIRS),$(wildcard $(LVGL)/src/$(d)/*.c)) $(foreach w,$(LV_WIDGETS),$(wildcard $(LVGL)/src/widgets/$(w)/*.c))
LV_OBJS = $(patsubst $(LVGL)/%.c,$(B)/lvgl/%.o,$(LV_SRC))
GUI_INC = -DLV_CONF_INCLUDE_SIMPLE -I$(LVGL) -I$(abspath gui)
GUI_CFLAGS = -O2 -g0 -fno-pic -mno-outline-atomics -std=gnu11 $(GUI_INC) -nostdinc -isystem $(SYSROOT)/include -isystem $(shell $(CC) -print-file-name=include)

$(B)/lvgl/%.o: $(LVGL)/%.c gui/lv_conf.h $(SYSROOT)/lib/libc.a
	mkdir -p $(@D)
	$(CC) $(GUI_CFLAGS) -w -c -o $@ $<
$(SYSROOT)/lib/liblvgl.a: $(LV_OBJS)
	$(RM) $@
	$(CROSS)ar rcs $@ $(LV_OBJS)

# the icons: bitmaps from the icon font (tools/mkicons.py; without Pillow on the host it falls back to six built-in shapes and says so)
$(B)/gui/icons.c: ../tools/mkicons.py gui/icons.list $(wildcard $(BOOTSTRAP_ICONS)/font/fonts/bootstrap-icons.woff)
	mkdir -p $(B)/gui
	python3 ../tools/mkicons.py --font $(BOOTSTRAP_ICONS)/font/fonts/bootstrap-icons.woff --names $(BOOTSTRAP_ICONS)/font/bootstrap-icons.json --list gui/icons.list --out $@
$(B)/gui/icons.o: $(B)/gui/icons.c gui/icons.h gui/lv_conf.h
	$(CC) $(GUI_CFLAGS) -w -c -o $@ $<
$(B)/gui/lvport.o: gui/lvport.c gui/lvport.h gui/guievent.h gui/icons.h gui/lv_conf.h $(SYSROOT)/lib/libc.a
	mkdir -p $(B)/gui
	$(CC) $(GUI_CFLAGS) -Wall -c -o $@ $<
$(B)/lvtest.o: lvtest.c gui/lvport.h gui/guievent.h gui/icons.h gui/lv_conf.h $(SYSROOT)/lib/libc.a
	mkdir -p $(B)
	$(CC) $(GUI_CFLAGS) -Wall -c -o $@ $<
$(B)/lvtest.elf: $(B)/lvtest.o $(B)/gui/lvport.o $(B)/gui/icons.o $(SYSROOT)/lib/liblvgl.a musl.ld ../tools/mark_musl.py
	$(CC) -static -nostdlib -nostartfiles -mno-outline-atomics -z max-page-size=4096 -z noexecstack -T musl.ld -o $@ \
	  $(SYSROOT)/lib/crt1.o $(SYSROOT)/lib/crti.o $(B)/lvtest.o $(B)/gui/lvport.o $(B)/gui/icons.o $(SYSROOT)/lib/liblvgl.a $(SYSROOT)/lib/libc.a -lgcc $(SYSROOT)/lib/crtn.o
	python3 ../tools/mark_musl.py $@

# The clients of the window server that use LVGL (libc/lvwin.c: a window with an LVGL display). Every program of WINCLIENTS is libc/<name>.c and links the
# window library, the LVGL glue of the window system, the port layer, the icons and LVGL itself. Add the name here (and to PROGS above and MUSL_NAMES in ../Makefile).
WINCLIENTS = wintest desktop panel files
LVWIN_OBJS = $(B)/win.o $(B)/lvwin.o $(B)/gui/lvport.o $(B)/gui/icons.o
$(B)/lvwin.o: lvwin.c lvwin.h win.h winproto.h gui/lvport.h gui/guievent.h gui/lv_conf.h $(SYSROOT)/lib/libc.a
	mkdir -p $(B)
	$(CC) $(GUI_CFLAGS) -Wall -c -o $@ $<
$(addprefix $(B)/,$(addsuffix .o,$(WINCLIENTS))): $(B)/%.o: %.c lvwin.h win.h winproto.h gui/lvport.h gui/guievent.h gui/icons.h gui/lv_conf.h deskutil.h ulixwifi.h mixer.h $(SYSROOT)/lib/libc.a
$(addprefix $(B)/,$(addsuffix .o,$(WINCLIENTS))): $(B)/%.o: %.c files_ops.h lvwin.h win.h winproto.h gui/lvport.h gui/guievent.h gui/icons.h gui/lv_conf.h $(SYSROOT)/lib/libc.a
	mkdir -p $(B)
	$(CC) $(GUI_CFLAGS) -Wall -c -o $@ $<
$(addprefix $(B)/,$(addsuffix .elf,$(WINCLIENTS))): $(B)/%.elf: $(B)/%.o $(LVWIN_OBJS) $(SYSROOT)/lib/liblvgl.a musl.ld ../tools/mark_musl.py
	$(CC) -static -nostdlib -nostartfiles -mno-outline-atomics -z max-page-size=4096 -z noexecstack -T musl.ld -o $@ \
	  $(SYSROOT)/lib/crt1.o $(SYSROOT)/lib/crti.o $< $(LVWIN_OBJS) $(SYSROOT)/lib/liblvgl.a $(SYSROOT)/lib/libc.a -lgcc $(SYSROOT)/lib/crtn.o
	python3 ../tools/mark_musl.py $@

# the same test on the host (the library does not depend on the system): make gui-host writes build/host/lvtest.ppm, a picture to look at
gui-host: $(B)/gui/icons.c
	@mkdir -p $(B)/host
	@echo cc -O1 lvtest.c gui/lvport.c and the sources of LVGL '(host)'
	@cc -O1 -w $(GUI_INC) -I$(B)/gui -o $(B)/host/lvtest lvtest.c gui/lvport.c $(B)/gui/icons.c $(LV_SRC) -lm
	$(B)/host/lvtest $(abspath ../../third_party/opensans) $(B)/host/lvtest.ppm
.PHONY: gui-host

FORCE:

clean:
	rm -rf $(B)
