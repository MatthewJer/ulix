/* This Source Code Form is subject to the terms of the Mozilla Public
 * License, v. 2.0. If a copy of the MPL was not distributed with this
 * file, You can obtain one at http://mozilla.org/MPL/2.0/. */

#include "nsAppShell.h"
#include "nsWindow.h"

#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <stdio.h>
#include <unistd.h>

#include "HeadlessScreenHelper.h"
#include "gfxPlatform.h"
#include "mozilla/Hal.h"
#include "mozilla/widget/ScreenManager.h"
#include "nsXULAppAPI.h"

using namespace mozilla::widget;

nsresult nsAppShell::Init() {
  mozilla::hal::Init();                                   // (a video keeps the screen awake; without the table for that Firefox ends here)
  if (pipe2(mPipe, O_CLOEXEC | O_NONBLOCK) != 0) return NS_ERROR_FAILURE;
  if (XRE_IsParentProcess()) {                            // (the processes for the web pages have no windows)
    if (gfxPlatform::IsHeadless()) {
      ScreenManager::GetSingleton().SetHelper(mozilla::MakeUnique<HeadlessScreenHelper>());
    } else if (!nsWindow::Connect()) {
      fprintf(stderr, "firefox: no window server (start the desktop first, or use --headless)\n");
      return NS_ERROR_FAILURE;
    }
  }
  return nsBaseAppShell::Init();
}

nsAppShell::~nsAppShell() {
  for (int fd : mPipe) {
    if (fd >= 0) close(fd);
  }
}

void nsAppShell::ScheduleNativeEventCallback() {
  char wake = 1;
  ssize_t n;
  do {
    n = write(mPipe[1], &wake, 1);
  } while (n < 0 && errno == EINTR);                      // (a full pipe is fine: the main thread wakes up anyway)
}

bool nsAppShell::ProcessNextNativeEvent(bool aMayWait) {
  bool did = nsWindow::HandleMessage();                   // (first: a message may already be in the memory of win.c, where poll does not see it)
  struct pollfd wait[2] = {{mPipe[0], POLLIN, 0}, {nsWindow::Descriptor(), POLLIN, 0}};      // (poll skips a descriptor of -1)
  if (poll(wait, 2, aMayWait && !did ? -1 : 0) <= 0) return did;
  char bytes[64];
  if ((wait[0].revents & POLLIN) && read(mPipe[0], bytes, sizeof(bytes)) > 0) {
    NativeEventCallback();
    did = true;
  }
  return nsWindow::HandleMessage() || did;
}
