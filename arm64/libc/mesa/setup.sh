#!/bin/sh
# Configures the Meson build of Mesa in build/mesa (run by libc/Makefile). Drivers: softpipe (OpenGL on the CPU), v3d (OpenGL on the GPU of the Raspberry Pi 4)
# and broadcom (v3dv: Vulkan on the same GPU). No window system, no LLVM, no shared libraries, (v3d does not compile without the shader cache; it stays in memory, see ulixgl.c).
cd "$(dirname "$0")/.." || exit 1
sed -e "s,@LIBC@,$PWD," -e "s,@CROSS@,${CROSS:-aarch64-elf-}," mesa/cross.ini.in > build/mesa.ini
again=; test -f build/mesa/build.ninja && again=--reconfigure
off() { for o in "$@"; do printf ' -D%s=disabled' "$o"; done; }
exec meson setup $again build/mesa ../../third_party/mesa --cross-file build/mesa.ini -Dbuildtype=release -Doptimization=2 -Db_ndebug=true -Ddefault_library=static \
  -Dgallium-drivers=softpipe,v3d -Dvulkan-drivers=broadcom -Dosmesa=true -Dopengl=true -Dplatforms= -Dvulkan-layers= -Dvideo-codecs= -Dtools= -Dbuild-tests=false -Dcpp_rtti=false -Dshader-cache=enabled \
  $(off glx egl gbm llvm shared-glapi gles1 gles2 zstd expat xmlconfig libunwind valgrind lmsensors gallium-vdpau gallium-va gallium-xa)
