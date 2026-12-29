/* This Source Code Form is subject to the terms of the Mozilla Public
 * License, v. 2.0. If a copy of the MPL was not distributed with this
 * file, You can obtain one at http://mozilla.org/MPL/2.0/. */

// Printing: Ulix has no printers. Firefox asks for the settings of one all the same; they are those of a printer that writes a PDF file.
#ifndef nsPrintSettingsServiceUlix_h_
#define nsPrintSettingsServiceUlix_h_

#include "nsPrintSettingsService.h"

class nsPrintSettingsServiceUlix final : public nsPrintSettingsService {
 public:
  nsresult _CreatePrintSettings(nsIPrintSettings** aResult) override;
};

#endif
