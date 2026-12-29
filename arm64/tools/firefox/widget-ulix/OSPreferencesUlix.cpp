/* This Source Code Form is subject to the terms of the Mozilla Public
 * License, v. 2.0. If a copy of the MPL was not distributed with this
 * file, You can obtain one at http://mozilla.org/MPL/2.0/. */

// The languages of the user. Ulix has no such setting: false means that Firefox takes the language it was built for, and the date and time of that language.
#include "OSPreferences.h"

using namespace mozilla::intl;

OSPreferences::OSPreferences() = default;
bool OSPreferences::ReadSystemLocales(nsTArray<nsCString>& aLocaleList) { return false; }
bool OSPreferences::ReadRegionalPrefsLocales(nsTArray<nsCString>& aLocaleList) { return false; }
bool OSPreferences::ReadDateTimePattern(DateTimeFormatStyle, DateTimeFormatStyle, const nsACString&, nsACString&) { return false; }
void OSPreferences::RemoveObservers() {}
