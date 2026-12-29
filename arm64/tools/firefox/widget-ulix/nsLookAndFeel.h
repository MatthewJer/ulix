/* This Source Code Form is subject to the terms of the Mozilla Public
 * License, v. 2.0. If a copy of the MPL was not distributed with this
 * file, You can obtain one at http://mozilla.org/MPL/2.0/. */

// Colours, sizes and times of the desktop. The values are those Firefox uses for a machine without a desktop (HeadlessLookAndFeelGTK.cpp).
#ifndef nsLookAndFeel_h_
#define nsLookAndFeel_h_

#include "nsXPLookAndFeel.h"

class nsLookAndFeel final : public nsXPLookAndFeel {
 public:
  nsLookAndFeel();
  ~nsLookAndFeel() override;
  void NativeInit() final {}
  nsresult NativeGetInt(IntID, int32_t& aResult) override;
  nsresult NativeGetFloat(FloatID, float& aResult) override;
  nsresult NativeGetColor(ColorID, ColorScheme, nscolor& aResult) override;
  bool NativeGetFont(FontID, nsString& aFontName, gfxFontStyle&) override;
  char16_t GetPasswordCharacterImpl() override;
};

#endif
