/* This Source Code Form is subject to the terms of the Mozilla Public
 * License, v. 2.0. If a copy of the MPL was not distributed with this
 * file, You can obtain one at http://mozilla.org/MPL/2.0/. */

// The event loop of Firefox on Ulix. Gecko brings its own queue of events; this class only has to wait for things that come from outside: a wake-up of
// another thread (one byte in a pipe) and messages of the window server (nsWindow).
#ifndef nsAppShell_h_
#define nsAppShell_h_

#include "nsBaseAppShell.h"

class nsAppShell final : public nsBaseAppShell {
 public:
  nsresult Init();

 protected:
  ~nsAppShell() override;
  void ScheduleNativeEventCallback() override;            // (any thread)
  bool ProcessNextNativeEvent(bool aMayWait) override;    // (only the main thread)

 private:
  int mPipe[2] = {-1, -1};                                // [0] is read by the main thread, [1] is written to wake it
};

#endif
