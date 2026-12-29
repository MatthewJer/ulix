/* This Source Code Form is subject to the terms of the Mozilla Public
 * License, v. 2.0. If a copy of the MPL was not distributed with this
 * file, You can obtain one at http://mozilla.org/MPL/2.0/. */

#include "nsPrintSettingsServiceUlix.h"

#include "nsPrintSettingsImpl.h"

class nsPrintSettingsUlix final : public nsPrintSettings {
 public:
  nsPrintSettingsUlix() {
    SetOutputFormat(nsIPrintSettings::kOutputFormatPDF);
    SetPrinterName(u"PDF"_ns);
  }
};

nsresult nsPrintSettingsServiceUlix::_CreatePrintSettings(nsIPrintSettings** aResult) {
  RefPtr<nsPrintSettings> settings = new nsPrintSettingsUlix();
  (void)InitPrintSettingsFromPrefs(settings, false, nsIPrintSettings::kInitSaveAll);
  settings.forget(aResult);
  return NS_OK;
}

already_AddRefed<nsIPrintSettings> CreatePlatformPrintSettings(const mozilla::PrintSettingsInitializer& aSettings) {
  RefPtr<nsPrintSettings> settings = new nsPrintSettingsUlix();
  settings->InitWithInitializer(aSettings);
  return settings.forget();
}
