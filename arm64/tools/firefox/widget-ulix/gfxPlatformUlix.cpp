/* This Source Code Form is subject to the terms of the Mozilla Public
 * License, v. 2.0. If a copy of the MPL was not distributed with this
 * file, You can obtain one at http://mozilla.org/MPL/2.0/. */

#include "gfxPlatformUlix.h"

#include "VsyncSource.h"
#include "gfxFT2FontList.h"
#include "gfxImageSurface.h"
#include "mozilla/gfx/2D.h"

#include "ft2build.h"
#include FT_FREETYPE_H

using namespace mozilla;
using namespace mozilla::gfx;

static FT_Library sFreeType = nullptr;

gfxPlatformUlix::gfxPlatformUlix() {
  FT_Init_FreeType(&sFreeType);
  Factory::SetFTLibrary(sFreeType);
}

gfxPlatformUlix::~gfxPlatformUlix() {
  Factory::SetFTLibrary(nullptr);
  FT_Done_FreeType(sFreeType);
  sFreeType = nullptr;
}

already_AddRefed<gfxASurface> gfxPlatformUlix::CreateOffscreenSurface(const IntSize& aSize, gfxImageFormat aFormat) {
  if (!Factory::AllowedSurfaceSize(aSize)) return nullptr;
  RefPtr<gfxASurface> surface = new gfxImageSurface(aSize, aFormat);
  return surface.forget();
}

bool gfxPlatformUlix::CreatePlatformFontList() { return gfxPlatformFontList::Initialize(new gfxFT2FontList); }

void gfxPlatformUlix::ReadSystemFontList(mozilla::dom::SystemFontList* aFontList) {
  gfxFT2FontList::PlatformFontList()->ReadSystemFontList(aFontList);
}

void gfxPlatformUlix::GetCommonFallbackFonts(uint32_t, Script, FontPresentation aPresentation, nsTArray<const char*>& aFontList) {
  if (PrefersColor(aPresentation)) aFontList.AppendElement("Twemoji Mozilla");
  aFontList.AppendElement("DejaVu Sans");
  aFontList.AppendElement("Open Sans");
}

already_AddRefed<VsyncSource> gfxPlatformUlix::CreateGlobalHardwareVsyncSource() {
  return GetSoftwareVsyncSource();                        // a timer: the window server does not tell when the screen starts anew
}
