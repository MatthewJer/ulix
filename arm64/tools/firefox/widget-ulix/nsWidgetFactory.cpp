/* This Source Code Form is subject to the terms of the Mozilla Public
 * License, v. 2.0. If a copy of the MPL was not distributed with this
 * file, You can obtain one at http://mozilla.org/MPL/2.0/. */

// The small parts of the window system "ulix": the start and the end of the module, windows, the clipboard, and answers to questions Ulix has no use for.
#include "HeadlessClipboard.h"
#include "Theme.h"
#include "gfxPlatform.h"
#include "mozilla/Components.h"
#include "mozilla/WidgetUtils.h"
#include "mozilla/dom/MediaControlKeySource.h"
#include "nsAppShell.h"
#include "nsAppShellSingleton.h"
#include "nsIBidiKeyboard.h"
#include "nsIWidget.h"
#include "nsLookAndFeel.h"
#include "nsWidgetFactory.h"
#include "nsWindow.h"

using namespace mozilla;
using namespace mozilla::widget;

NS_IMPL_COMPONENT_FACTORY(nsIClipboard) {                 // a clipboard inside Firefox; the one of the window server comes later
  nsCOMPtr<nsIClipboard> clipboard = new HeadlessClipboard();
  return clipboard.forget();
}

void nsWidgetUlixModuleCtor() { nsAppShellInit(); }

void nsWidgetUlixModuleDtor() {
  WidgetUtils::Shutdown();
  nsLookAndFeel::Shutdown();
  nsAppShellShutdown();
}

already_AddRefed<nsIWidget> nsIWidget::CreateTopLevelWindow() {
  if (gfxPlatform::IsHeadless()) return CreateHeadlessWidget();
  return do_AddRef(new nsWindow());
}
already_AddRefed<nsIWidget> nsIWidget::CreateChildWindow() { return CreateTopLevelWindow(); }
already_AddRefed<nsIBidiKeyboard> nsIWidget::CreateBidiKeyboardInner() { return nullptr; }

already_AddRefed<Theme> do_CreateNativeThemeDoNotUseDirectly() {
  return do_AddRef(new Theme(Theme::ScrollbarStyle()));
}

namespace mozilla::widget {
mozilla::dom::MediaControlKeySource* CreateMediaControlKeySource() { return nullptr; }   // no media keys
}  // namespace mozilla::widget
