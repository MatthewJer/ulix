# Mesa: OpenGL and Vulkan for programs (issues #92, #93, #95, #96; chapter "3D Graphics: Mesa" of lit/mesa.nw). Included by libc/Makefile when MESA=1.
#
# The sources are the unmodified submodule third_party/mesa. Mesa has its own build system (Meson and Ninja, with Python programs that write a good part of the
# sources): mesa/setup.sh configures it out of tree in build/mesa, and we ask Ninja for the static libraries and link our programs with them. The programs of the
# host that this needs are fetched once by tools/fetch-mesa-tools.sh.
MESA_SRC   = $(THIRD)/mesa
HOST_TOOLS = $(abspath ../host-tools)
MESA_PATH  = $(HOST_TOOLS)/venv/bin:$(HOST_TOOLS)/bison/bin:$(PATH)
MESA_B     = $(B)/mesa

# the libraries, as Meson calls them: OpenGL with its two drivers ...
MESA_GL = src/gallium/frontends/osmesa/libosmesa_st.a src/mesa/libmesa.a src/mapi/glapi/libglapi_static.a src/compiler/glsl/libglsl.a src/compiler/glsl/glcpp/libglcpp.a \
  src/compiler/glsl/libglsl_util.a src/gallium/auxiliary/libgallium.a src/gallium/drivers/softpipe/libsoftpipe.a src/gallium/winsys/sw/null/libws_null.a \
  src/gallium/drivers/v3d/libv3d.a src/gallium/drivers/v3d/libv3d-v42.a src/gallium/drivers/v3d/libv3d-v71.a src/gallium/winsys/v3d/drm/libv3dwinsys.a
# ... what both interfaces share: the compiler for shaders and the generator of machine code for the GPU ...
MESA_COMMON = src/compiler/nir/libnir.a src/compiler/spirv/libvtn.a src/compiler/libcompiler.a src/broadcom/libbroadcom_v3d.a src/broadcom/libbroadcom-v42.a \
  src/broadcom/libbroadcom-v71.a src/broadcom/libv3d_neon.a src/broadcom/cle/libbroadcom_cle.a src/broadcom/compiler/libbroadcom_compiler.a src/broadcom/qpu/libbroadcom_qpu.a \
  src/broadcom/perfcntrs/libbroadcom_perfcntrs.a src/broadcom/perfcntrs/libv3d-perfcntrs-v42.a src/broadcom/perfcntrs/libv3d-perfcntrs-v71.a \
  src/util/libmesa_util.a src/util/libmesa_util_sse41.a src/util/libxmlconfig.a src/util/blake3/libblake3.a src/c11/impl/libmesa_util_c11.a
# ... and Vulkan. Meson only knows its driver as a shared library, which Ulix does not have: the object files of that library are linked directly.
MESA_VK = src/vulkan/runtime/libvulkan_lite_runtime.a \
  src/vulkan/runtime/libvulkan_runtime.a src/vulkan/runtime/libvulkan_instance.a src/vulkan/util/libvulkan_util.a
MESA_VK_OBJDIRS = src/broadcom/vulkan/libvulkan_broadcom.so.p src/vulkan/wsi/libvulkan_wsi.a.p src/broadcom/vulkan/libv3dv-v42.a.p src/broadcom/vulkan/libv3dv-v71.a.p

$(MESA_B)/build.ninja: mesa/setup.sh mesa/cross.ini.in mesa/pkg-config mesa/linux/types.h mesa/asm/ioctl.h | $(SYSROOT)/lib/libz.a $(SYSROOT)/lib/libc++.a $(SYSROOT)/lib/libunwind.a $(SYSROOT)/lib/libdrm.a
	PATH="$(MESA_PATH)" CROSS=$(CROSS) sh mesa/setup.sh > $(B)/mesa-setup.log 2>&1

# our small libdrm: how Mesa's V3D drivers talk to the kernel
$(SYSROOT)/lib/libdrm.a: mesa/drm.c mesa/xf86drm.h mesa/xf86drmMode.h mesa/linux/types.h mesa/asm/ioctl.h $(SYSROOT)/lib/libc.a
	./musl-cc -D__linux__ -std=gnu11 -Wall -Wextra -O1 -Imesa -I$(MESA_SRC)/include -c mesa/drm.c -o $(B)/drm.o
	$(CROSS)ar rcs $@ $(B)/drm.o

# (wsi_common_display.c drives a display by itself, through the kernel's mode setting: there is none on Ulix, and the file does not compile without all of libdrm)
$(B)/mesa.stamp: $(MESA_B)/build.ninja mesa/libsync.h mesa/mutex mesa/mesa.mk
	cd $(MESA_B) && export PATH="$(MESA_PATH)" && ninja -t targets all | sed -n 's/: .*//p' > ../mesa-targets.txt && \
	  grep -E "^($(subst $(space),|,$(strip $(MESA_VK_OBJDIRS))))/.*\.o$$" ../mesa-targets.txt | grep -v wsi_common_display > ../mesa-vk-objects.txt && \
	  ninja $(MESA_GL) $(MESA_COMMON) $(MESA_VK) $$(cat ../mesa-vk-objects.txt) > ../mesa-build.log 2>&1
	touch $@

# our side of it: which driver is used (ulixgl.c); it reads Mesa's internal headers, so it needs Mesa's settings
MESA_INC = -Imesa -I$(MESA_B)/src -I$(MESA_SRC)/include -I$(MESA_SRC)/src -I$(MESA_SRC)/src/gallium/include -I$(MESA_SRC)/src/gallium/auxiliary -I$(MESA_SRC)/src/gallium/drivers -I$(MESA_SRC)/src/gallium/winsys
$(B)/ulixgl.o: mesa/ulixgl.c $(B)/mesa.stamp
	./musl-cc -D__linux__ -D_GNU_SOURCE -DHAVE_PTHREAD -DHAVE_ENDIAN_H -DHAVE_SECURE_GETENV -DHAVE_STRUCT_TIMESPEC -O1 -Wall $(MESA_INC) -c mesa/ulixgl.c -o $@

# the window and the screen for Vulkan. Compiled as Ninja compiles the files next to it (it is one of Mesa's files, only it lives here)
$(B)/wsi_ulix.o: mesa/wsi_ulix.c mesa/ulixvk.h mesa/screen.h win.h winproto.h $(B)/mesa.stamp
	cd $(MESA_B) && PATH="$(MESA_PATH)" ninja -t commands src/vulkan/wsi/libvulkan_wsi.a.p/wsi_common_headless.c.o | tail -1 | \
	  sed -e 's, -o [^ ]*, -o ../wsi_ulix.o,' -e 's, -M[DQF] [^ ]*,,g' -e 's, -MD,,' -e 's, -c [^ ]*, -c ../../mesa/wsi_ulix.c,' > ../wsi_ulix.sh && sh ../wsi_ulix.sh

MESA_LINK = $(CROSS)g++ -static -nostdlib -nostartfiles -mno-outline-atomics -z max-page-size=4096 -z noexecstack -Wl,--eh-frame-hdr -Wl,--gc-sections -Wl,--build-id=sha1 -T musl.ld
MESA_SYSLIBS = $(SYSROOT)/lib/libdrm.a $(SYSROOT)/lib/libz.a $(SYSROOT)/lib/libc++.a $(SYSROOT)/lib/libunwind.a $(SYSROOT)/lib/libc.a -lgcc
# Vulkan as one object file. Mesa finds the functions of its driver through tables of weak references, which do not pull anything out of an archive: so all of it
# goes in, and --gc-sections of the last link throws out what no table names. The OpenGL driver has functions of the same names inside (on Linux the two are separate
# shared libraries): so only the two functions a program calls stay visible, and both drivers fit into one program.
$(B)/ulixvk.o: $(B)/wsi_ulix.o $(B)/mesa.stamp
	$(CROSS)ld -r -o $(B)/ulixvk-all.o $(B)/wsi_ulix.o $$(sed 's,^,$(MESA_B)/,' $(B)/mesa-vk-objects.txt) --whole-archive $(addprefix $(MESA_B)/,$(MESA_VK))
	$(CROSS)objcopy --keep-global-symbol=vkGetInstanceProcAddr --keep-global-symbol=vkCreateWindowSurfaceULIX $(B)/ulixvk-all.o $@
MESA_GL_LINK = $(B)/ulixgl.o $(addprefix $(MESA_B)/,$(MESA_GL))
MESA_VK_LINK = $(B)/ulixvk.o
$(addprefix $(B)/,$(addsuffix .elf,$(GLPROGS))):   MESA_PARTS = $(MESA_GL_LINK)
$(addprefix $(B)/,$(addsuffix .elf,$(VKPROGS))):   MESA_PARTS = $(MESA_VK_LINK)
$(addprefix $(B)/,$(addsuffix .elf,$(BOTHPROGS))): MESA_PARTS = $(MESA_VK_LINK) $(MESA_GL_LINK)
$(addprefix $(B)/,$(addsuffix .elf,$(GLPROGS) $(VKPROGS) $(BOTHPROGS))): $(B)/%.elf: $(B)/%.o $(B)/ulixgl.o $(B)/ulixvk.o $(B)/win.o $(B)/mesa.stamp $(SYSROOT)/lib/libdrm.a musl.ld ../tools/mark_musl.py
	$(MESA_LINK) -o $(@:.elf=.debug) $(SYSROOT)/lib/crt1.o $(SYSROOT)/lib/crti.o $(CRTBEGIN) $< $(B)/win.o \
	  -Wl,--start-group $(MESA_PARTS) $(addprefix $(MESA_B)/,$(MESA_COMMON)) $(MESA_SYSLIBS) -Wl,--end-group $(CRTEND) $(SYSROOT)/lib/crtn.o
	$(CROSS)strip -o $@ $(@:.elf=.debug)                           # (the .debug file has the names: aarch64-elf-addr2line -fe build/gltest.debug ADDRESS)
	python3 ../tools/mark_musl.py $@
$(B)/cube_spv.h: ../tools/cube_spirv.py
	python3 ../tools/cube_spirv.py > $@
$(B)/cube.o: $(B)/cube_spv.h
# the test of the kernel driver needs no Mesa, only the description of the interface
$(B)/v3dtest.o: v3dtest.c mesa/linux/types.h mesa/asm/ioctl.h $(SYSROOT)/lib/libc.a
	./musl-cc -D__linux__ -O1 -std=gnu11 -Wall -Imesa -I$(MESA_SRC)/include -c $< -o $@
$(addprefix $(B)/,$(addsuffix .o,$(GLPROGS) $(VKPROGS) $(BOTHPROGS))): $(B)/%.o: %.c mesa/ulixvk.h mesa/screen.h win.h winproto.h $(SYSROOT)/lib/libc.a
	mkdir -p $(B)
	./musl-cc -O1 -std=gnu11 -Wall -I$(B) -I$(MESA_SRC)/include -c $< -o $@
