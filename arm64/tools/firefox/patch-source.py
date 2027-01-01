#!/usr/bin/env python3
"""Teaches a copy of the Firefox source a new window system, "ulix". The submodule third_party/firefox stays as Mozilla published it: every file to be
changed is read from there, changed, and written to the copy in arm64/host-tools/firefox-src - only if the text differs, so that the next build compiles
only what is new. Each change names the text it replaces and how often it must occur: a new version of Firefox that moved something stops this script
instead of building something half right. usage: patch-source.py SUBMODULE COPY"""
import os, sys

ORIG, COPY = sys.argv[1], sys.argv[2]
HERE = os.path.dirname(os.path.abspath(__file__))
texts = {}

def change(name, old, new, count=1):
    text = texts.get(name) or open(os.path.join(ORIG, name)).read()
    if text.count(old) != count:
        sys.exit('%s: expected %d times, found %d times: %r' % (name, count, text.count(old), old))
    texts[name] = text.replace(old, new)

def everywhere(name, pairs):
    """the same change for every occurrence, however many there are (at least one)"""
    text = texts.get(name) or open(os.path.join(ORIG, name)).read()
    done = text
    for old, new in pairs:
        done = done.replace(old, new)
    if done == text:
        sys.exit('%s: nothing to change' % name)
    texts[name] = done

def like_android(name):
    """what holds for Android's fonts holds for ours"""
    text = texts.get(name) or open(os.path.join(ORIG, name)).read()
    text = text.replace('#ifdef MOZ_WIDGET_ANDROID', '#if defined(MOZ_WIDGET_ANDROID)')
    text = text.replace('defined(MOZ_WIDGET_ANDROID)', '(defined(MOZ_WIDGET_ANDROID) || defined(MOZ_WIDGET_ULIX))')
    texts[name] = text

def not_here(name):
    """what the source keeps from Android because it is about the desktop of Linux does not concern Ulix either"""
    everywhere(name, [('!defined(MOZ_WIDGET_ANDROID)', '!defined(MOZ_WIDGET_ANDROID) && !defined(MOZ_WIDGET_ULIX)')])

def put(name, text):
    path = os.path.join(COPY, name)
    if os.path.exists(path) and open(path).read() == text:
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, 'w').write(text)
    print('  ' + name)

# --- configure -------------------------------------------------------------------------------------------------------------------------------------------
f = 'toolkit/moz.configure'
change(f, '            "cairo-gtk3-x11-only",\n        )', '            "cairo-gtk3-x11-only",\n            "cairo-ulix",\n        )')
change(f, 'def midir_linux_support(target):\n    return (', 'def midir_linux_support(target):\n    return False  # no ALSA\n    return (')
change(f, '@depends(target, "--enable-skia-pdf")\ndef tree_freetype(target, skia_pdf):\n    if target.os == "Android" or',
          '@depends(target, "--enable-skia-pdf", toolkit)\ndef tree_freetype(target, skia_pdf, toolkit):\n    if target.os == "Android" or toolkit == "ulix" or')

# --- which files belong to the window system --------------------------------------------------------------------------------------------------------------
f = 'widget/moz.build'
change(f, 'if toolkit in ("android", "cocoa", "gtk", "uikit", "windows"):', 'if toolkit in ("android", "cocoa", "gtk", "uikit", "ulix", "windows"):')
change(f, 'if toolkit in {"gtk", "cocoa", "windows", "android", "uikit"}:', 'if toolkit in {"gtk", "cocoa", "windows", "android", "uikit", "ulix"}:')
change(f, 'if toolkit in {"gtk", "cocoa", "windows"}:', 'if toolkit in {"gtk", "cocoa", "windows", "ulix"}:')
change(f, 'if toolkit in ("gtk", "windows", "cocoa", "uikit", "android"):', 'if toolkit in ("gtk", "windows", "cocoa", "uikit", "android", "ulix"):')
for f in ('toolkit/themes/moz.build', 'browser/themes/moz.build'):
    change(f, 'elif toolkit == "gtk":', 'elif toolkit in ("gtk", "ulix"):')
change('toolkit/components/processtools/moz.build', 'if toolkit == "gtk" or toolkit == "android":', 'if toolkit in ("gtk", "android", "ulix"):')

# --- fonts and graphics: as on Android, the fonts are files that FreeType reads; there is no fontconfig ----------------------------------------------------
f = 'gfx/2d/moz.build'
change(f, 'CONFIG["MOZ_WIDGET_TOOLKIT"] in ("android", "gtk")', 'CONFIG["MOZ_WIDGET_TOOLKIT"] in ("android", "gtk", "ulix")', 3)
change(f, 'if CONFIG["MOZ_WIDGET_TOOLKIT"] == "android":\n    SOURCES += [\n        "ScaledFontFreeType.cpp"',
          'if CONFIG["MOZ_WIDGET_TOOLKIT"] in ("android", "ulix"):\n    SOURCES += [\n        "ScaledFontFreeType.cpp"')
f = 'gfx/thebes/moz.build'
change(f, 'elif CONFIG["MOZ_WIDGET_TOOLKIT"] in ("cocoa", "uikit"):\n    EXPORTS += [\n        "gfxMacUtils.h"', '''elif CONFIG["MOZ_WIDGET_TOOLKIT"] == "ulix":
    EXPORTS += [
        "gfxFT2FontBase.h",
        "gfxFT2Fonts.h",
        "gfxPlatformUlix.h",
    ]
    EXPORTS.mozilla.gfx += [
        "PrintTargetPDF.h",
    ]
    SOURCES += [
        "gfxFT2FontBase.cpp",
        "gfxFT2FontList.cpp",
        "gfxFT2Fonts.cpp",
        "gfxFT2Utils.cpp",
        "gfxPlatformUlix.cpp",
        "PrintTargetPDF.cpp",
    ]
elif CONFIG["MOZ_WIDGET_TOOLKIT"] in ("cocoa", "uikit"):
    EXPORTS += [
        "gfxMacUtils.h"''')
change(f, 'if CONFIG["MOZ_WIDGET_TOOLKIT"] in ("android", "gtk"):', 'if CONFIG["MOZ_WIDGET_TOOLKIT"] in ("android", "gtk", "ulix"):')
change(f, 'if CONFIG["MOZ_WIDGET_TOOLKIT"] in ("android"):', 'if CONFIG["MOZ_WIDGET_TOOLKIT"] in ("android", "ulix"):')
f = 'gfx/skia/moz.build'
change(f, "if CONFIG['MOZ_WIDGET_TOOLKIT'] in ('gtk', 'android'):", "if CONFIG['MOZ_WIDGET_TOOLKIT'] in ('gtk', 'android', 'ulix'):")
change(f, "if CONFIG['MOZ_WIDGET_TOOLKIT'] == 'gtk':\n    UNIFIED_SOURCES += [", "if CONFIG['MOZ_WIDGET_TOOLKIT'] in ('gtk', 'ulix'):\n    UNIFIED_SOURCES += [")
f = 'gfx/thebes/gfxPlatform.cpp'
change(f, '#elif defined(ANDROID)\n#  include "gfxAndroidPlatform.h"', '#elif defined(MOZ_WIDGET_ULIX)\n#  include "gfxPlatformUlix.h"\n#elif defined(ANDROID)\n#  include "gfxAndroidPlatform.h"')
change(f, '#elif defined(ANDROID)\n    sHas', '#elif defined(MOZ_WIDGET_ULIX)\n    sHasVariationFontSupport = gfxPlatformUlix::CheckVariationFontSupport();\n#elif defined(ANDROID)\n    sHas')
change(f, '#elif defined(ANDROID)\n  gPlatform', '#elif defined(MOZ_WIDGET_ULIX)\n  gPlatform = new gfxPlatformUlix;\n#elif defined(ANDROID)\n  gPlatform')
change('gfx/thebes/gfxFT2Fonts.cpp', '#elif defined(ANDROID)', '#elif defined(MOZ_WIDGET_ULIX)\n#  include "gfxPlatformUlix.h"\n#  define gfxToolkitPlatform gfxPlatformUlix\n#elif defined(ANDROID)')
f = 'gfx/thebes/gfxFT2FontList.cpp'
change(f, '#include "gfxAndroidPlatform.h"', '#ifdef MOZ_WIDGET_ULIX\n#  include "gfxPlatformUlix.h"\n#else\n#  include "gfxAndroidPlatform.h"\n#endif')
change(f, '  mFontNameCache->Init();\n\n#if defined(MOZ_WIDGET_ANDROID)', '  mFontNameCache->Init();\n\n#if defined(MOZ_WIDGET_ULIX)\n  nsAutoCString androidFontsRoot("/usr/share/fonts");\n#elif defined(MOZ_WIDGET_ANDROID)')
change(f, '  /* TODO: what about Qt', '#if defined(MOZ_WIDGET_ULIX)\n  ff = FindFamily(aPresContext, "Open Sans"_ns);\n#endif\n  /* TODO: what about Qt')

for f in ('2D.h', 'Factory.cpp', 'NativeFontResourceFreeType.cpp', 'NativeFontResourceFreeType.h', 'UnscaledFontFreeType.cpp', 'UnscaledFontFreeType.h'):
    like_android('gfx/2d/' + f)
f = 'gfx/thebes/gfxFT2FontList.cpp'
change(f, '#include <android/log.h>\n#define ALOG(args...) __android_log_print(ANDROID_LOG_INFO, "Gecko", ##args)',
          '#define ALOG(format, args...) fprintf(stderr, "Gecko: " format "\\n", ##args)')
change('gfx/webrender_bindings/moz.build', 'if CONFIG["MOZ_WIDGET_TOOLKIT"] in ("android", "gtk"):', 'if CONFIG["MOZ_WIDGET_TOOLKIT"] in ("android", "gtk", "ulix"):')
change('toolkit/moz.configure', 'if toolkit in ("windows", "gtk", "android"):', 'if toolkit in ("windows", "gtk", "android", "ulix"):')      # printing to PDF

# a window with a new size starts with an empty picture (nsWindow::StartRemoteDrawingInRegion): draw all of it, as for GTK, and not only what has changed
f = 'gfx/webrender_bindings/RenderCompositorSWGL.h'
change(f, '#ifdef MOZ_WIDGET_GTK', '#if defined(MOZ_WIDGET_GTK) || defined(MOZ_WIDGET_ULIX)')
f = 'gfx/webrender_bindings/RenderCompositorSWGL.cpp'
for first in ('  if (mLastRenderWidgetSize', "  // We're requested", '  mRequestFullRender = true;\n#endif'):
    change(f, '#ifdef MOZ_WIDGET_GTK\n' + first, '#if defined(MOZ_WIDGET_GTK) || defined(MOZ_WIDGET_ULIX)\n' + first)

# --- what only Linux has: DMA buffers, joysticks through udev, the netlink socket --------------------------------------------------------------------------
change('dom/webgpu/moz.build', 'if CONFIG["OS_TARGET"] == "Linux":', 'if CONFIG["OS_TARGET"] == "Linux" and CONFIG["MOZ_WIDGET_TOOLKIT"] != "ulix":')
not_here('dom/webgpu/ExternalTexture.cpp')
not_here('dom/webgpu/ipc/WebGPUParent.cpp')
change('dom/gamepad/moz.build', 'elif CONFIG["OS_ARCH"] in ("Linux", "FreeBSD", "DragonFly"):', 'elif CONFIG["OS_ARCH"] in ("Linux", "FreeBSD", "DragonFly") and CONFIG["MOZ_WIDGET_TOOLKIT"] != "ulix":')
change('netwerk/system/moz.build', 'elif CONFIG["OS_ARCH"] == "Linux":', 'elif CONFIG["OS_ARCH"] == "Linux" and CONFIG["MOZ_WIDGET_TOOLKIT"] != "ulix":')
change('netwerk/build/components.conf', "elif buildconfig.substs['OS_ARCH'] == 'Linux':\n    link_service", "elif buildconfig.substs['OS_ARCH'] == 'Linux' and toolkit != 'ulix':\n    link_service")

# --- the places where every system has a line of its own --------------------------------------------------------------------------------------------------
change('dom/ipc/PContent.ipdl', '#if defined(ANDROID)\n// Used on Android', '#if defined(ANDROID) || defined(MOZ_WIDGET_ULIX)\n// Used on Android')
change('gfx/webrender_bindings/Moz2DImageRenderer.cpp', '#elif defined(ANDROID)', '#elif defined(ANDROID) || defined(MOZ_WIDGET_ULIX)', 2)
change('layout/base/nsLayoutUtils.cpp', '#elif defined(MOZ_WIDGET_GTK)\n  // On Linux, there is not a default.', '#elif defined(MOZ_WIDGET_GTK) || defined(MOZ_WIDGET_ULIX)\n  // On Linux, there is not a default.')
change('widget/Theme.cpp', '#elif MOZ_WIDGET_GTK', '#elif defined(MOZ_WIDGET_GTK) || defined(MOZ_WIDGET_ULIX)')
change('layout/style/nsMediaFeatures.cpp', '#elif defined(MOZ_WIDGET_GTK)', '#elif defined(MOZ_WIDGET_GTK) || defined(MOZ_WIDGET_ULIX)')
everywhere('netwerk/base/nsNetUtil.cpp', [('#ifndef XP_IOS', '#if !defined(XP_IOS) && !defined(MOZ_WIDGET_ULIX)')])      # no pictures for the types of files
change('uriloader/exthandler/moz.build', 'if CONFIG["MOZ_WIDGET_TOOLKIT"] == "gtk":\n    UNIFIED_SOURCES += [', 'if CONFIG["MOZ_WIDGET_TOOLKIT"] in ("gtk", "ulix"):\n    UNIFIED_SOURCES += [')
change('netwerk/dns/GetAddrInfo.cpp', '#if defined(XP_WIN) || defined(XP_LINUX) || defined(XP_MACOSX)\n  return StaticPrefs', '#if (defined(XP_WIN) || defined(XP_LINUX) || defined(XP_MACOSX)) && !defined(MOZ_WIDGET_ULIX)\n  return StaticPrefs')
change('toolkit/xre/nsAppRunner.cpp', '#if defined(XP_WIN) || defined(MOZ_WIDGET_GTK) || defined(XP_MACOSX)', '#if defined(XP_WIN) || defined(MOZ_WIDGET_GTK) || defined(MOZ_WIDGET_ULIX) || defined(XP_MACOSX)', 2)     # --headless
# (the version of GCC's C++ library, for statistics. We have LLVM's - and on a Mac <link.h> would find dom/base/Link.h)
everywhere('xpcom/base/nsSystemInfo.cpp', [('#if defined(XP_LINUX) && !defined(ANDROID)', '#if defined(XP_LINUX) && !defined(ANDROID) && !defined(MOZ_WIDGET_ULIX)')])

# --- processes and their event loops -----------------------------------------------------------------------------------------------------------------------
change('ipc/chromium/src/base/message_loop.cc', '#  elif defined(XP_LINUX) || defined(__DragonFly__)', '#  elif defined(MOZ_WIDGET_ULIX)\n    pump_ = new base::MessagePumpDefault();\n#  elif defined(XP_LINUX) || defined(__DragonFly__)')
change('ipc/glue/GeckoChildProcessHost.cpp', '#  elif defined(MOZ_WIDGET_UIKIT)\nclass Ios', '#  elif defined(MOZ_WIDGET_ULIX)\ntypedef PosixProcessLauncher ProcessLauncher;\n#  elif defined(MOZ_WIDGET_UIKIT)\nclass Ios')

# --- Rust: the types of LLVM's C++ library are too much for bindgen, and Rust needs only their size ---------------------------------------------------------
change('tools/profiler/rust-api/build.rs', '        .opaque_type("std::vector")', '        .opaque_type("std::vector")\n        .opaque_type("std::.*")')

# --- a crash in Rust code says why (the reason is otherwise only in the crash report, which we do not have) -------------------------------------------------
f = 'mozglue/static/rust/wrappers.cpp'
change(f, '#include "js-confdefs.h"\n', '#include "js-confdefs.h"\n#include <stdio.h>\n')
change(f, '  MOZ_Crash(aFilename, aLine, aReason);', '  fprintf(stderr, "Rust panic: %s (%s:%d)\\n", aReason, aFilename, aLine);\n  MOZ_Crash(aFilename, aLine, aReason);')

# --- without a window nobody sees a message box, and Firefox waits for the answer for ever: say at least what it wants ---------------------------------------
change('toolkit/components/prompts/src/CommonDialog.sys.mjs', '    commonDialogEl.setAttribute("windowtype", "prompt:" + this.args.promptType);\n',
       '    commonDialogEl.setAttribute("windowtype", "prompt:" + this.args.promptType);\n    if (Cc["@mozilla.org/gfx/info;1"].getService(Ci.nsIGfxInfo).isHeadless) {\n      console.error("message box:", this.args.title, "-", this.args.text);\n    }\n')

# --- sound: cubeb_ulix.c talks to the mixer of Ulix --------------------------------------------------------------------------------------------------------
f = 'media/libcubeb/src/cubeb.c'
change(f, '#if defined(USE_OSS)\nint\n', '#if defined(USE_ULIX)\nint\nulix_init(cubeb ** context, char const * context_name);\n#endif\n#if defined(USE_OSS)\nint\n')
change(f, '    init_oneshot,\n', '    init_oneshot,\n#if defined(USE_ULIX)\n    ulix_init,\n#endif\n')
change('media/libcubeb/src/moz.build', "FINAL_LIBRARY = 'xul'\n", "if CONFIG['MOZ_WIDGET_TOOLKIT'] == 'ulix':\n    SOURCES += ['cubeb_ulix.c']\n    DEFINES['USE_ULIX'] = True\n\nFINAL_LIBRARY = 'xul'\n")
put('media/libcubeb/src/cubeb_ulix.c', open(os.path.join(HERE, 'cubeb_ulix.c')).read())
for name in ('mixer.h', 'mixcore.h'):
    put('media/libcubeb/src/' + name, open(os.path.join(HERE, '../../libc', name)).read())

# --- a reload of the search engines that comes too early tries again, without any pause, until the first loading is done. Here that takes minutes, and the main thread
# of the browser would do nothing else: once a second is enough ----------------------------------------------------------------------------------------------
f = 'toolkit/components/search/SearchService.sys.mjs'
change(f, '      Services.tm.idleDispatchToMainThread(() => {\n        if (!this.#maybeReloadDebounce) {', '      ChromeUtils.importESModule("resource://gre/modules/Timer.sys.mjs").setTimeout(() => {\n        if (!this.#maybeReloadDebounce) {')
change(f, '        this._maybeReloadEngines(changeReason).catch(console.error);\n      }, 10000);', '        this._maybeReloadEngines(changeReason).catch(console.error);\n      }, 1000);')

# --- settings ----------------------------------------------------------------------------------------------------------------------------------------------
# Ulix has no memory that is writable and executable at once. The process of a web page asks for some by default (the main process does not).
# Firefox keeps three processes ready for the next web pages. It means to keep only one on a computer with 4 GByte or less, but the product 4096 * 1024 * 1024 does not fit
# into its 32 bits, so that never happens. One is enough: when a page takes it, the next one is started.
# Films and sound are decoded in the process of the page. Firefox has two more processes for that, so that a mistake in a decoder is locked in the sandbox of its process;
# there is no sandbox here. Every 20 ms of sound went to such a process and back, and on a busy machine half of them came too late.
# One second of sound is kept ready instead of 0.2 (Firefox does the same on Macs with an ARM processor).
f = 'modules/libpref/init/all.js'
texts[f] = open(os.path.join(ORIG, f)).read() + '\n#ifdef MOZ_WIDGET_ULIX\npref("javascript.options.content_process_write_protect_code", true);\npref("dom.ipc.processPrelaunch.fission.number", 1);\n' \
    'pref("media.rdd-process.enabled", false);\npref("media.utility-process.enabled", false);\npref("media.allow-audio-non-utility", true);\n' \
    'pref("media.audio.audiosink.threshold_ms", "1000.0");\n#endif\n'

for name, text in texts.items():
    put(name, text)
for name in sorted(os.listdir(os.path.join(HERE, 'widget-ulix'))):
    put(('gfx/thebes/' if name.startswith('gfxPlatform') else 'widget/ulix/') + name, open(os.path.join(HERE, 'widget-ulix', name)).read())
for name in ('win.c', 'win.h', 'winproto.h', 'gui/guievent.h', 'ushm.h'):  # how a program talks to the window server
    put('widget/ulix/' + name, open(os.path.join(HERE, '../../libc', name)).read())
