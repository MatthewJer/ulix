/* This Source Code Form is subject to the terms of the Mozilla Public
 * License, v. 2.0. If a copy of the MPL was not distributed with this
 * file, You can obtain one at http://mozilla.org/MPL/2.0/. */

// The graphics platform of Ulix: fonts are files in /usr/share/fonts, read with Firefox' own FreeType, and everything is drawn by the processor.
#ifndef GFX_PLATFORM_ULIX_H
#define GFX_PLATFORM_ULIX_H

#include "gfxPlatform.h"

class gfxPlatformUlix final : public gfxPlatform {
 public:
  gfxPlatformUlix();
  ~gfxPlatformUlix() override;

  static gfxPlatformUlix* GetPlatform() { return static_cast<gfxPlatformUlix*>(gfxPlatform::GetPlatform()); }
  static bool CheckVariationFontSupport() { return true; }

  already_AddRefed<gfxASurface> CreateOffscreenSurface(const IntSize& aSize, gfxImageFormat aFormat) override;
  gfxImageFormat GetOffscreenFormat() override { return mozilla::gfx::SurfaceFormat::X8R8G8B8_UINT32; }

  bool CreatePlatformFontList() override;
  void ReadSystemFontList(mozilla::dom::SystemFontList*) override;
  void GetCommonFallbackFonts(uint32_t aCh, Script aRunScript, FontPresentation aPresentation, nsTArray<const char*>& aFontList) override;

  already_AddRefed<mozilla::gfx::VsyncSource> CreateGlobalHardwareVsyncSource() override;
};

#endif
