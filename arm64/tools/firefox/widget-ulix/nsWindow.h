/* This Source Code Form is subject to the terms of the Mozilla Public
 * License, v. 2.0. If a copy of the MPL was not distributed with this
 * file, You can obtain one at http://mozilla.org/MPL/2.0/. */

// A window of Firefox on Ulix: a window of the window server (winsrv), used through the client library win.c. Firefox draws with the processor into a buffer
// of its own, and what is new is copied into the buffer that is shared with the server.
#ifndef nsWindow_h_
#define nsWindow_h_

#include "mozilla/EventForwards.h"
// (the next file does not include what it needs, so the order counts)
#include "mozilla/TextEventDispatcherListener.h"
#include "nsBaseWidget.h"

extern "C" {
#include "win.h"
}

class nsWindow final : public nsBaseWidget {
 public:
  NS_INLINE_DECL_REFCOUNTING_INHERITED(nsWindow, nsBaseWidget)

  // The connection to the server. All of this belongs to the main thread.
  static bool Connect();                                  // false: there is no window server
  static int Descriptor();                                // for poll; -1 without a connection
  static bool HandleMessage();                            // takes one message, if one is there

  using nsBaseWidget::Create;
  nsresult Create(nsIWidget* aParent, const LayoutDeviceIntRect& aRect, mozilla::widget::InitData* aInitData) override;
  void Destroy() override;

  void Show(bool aState) override;
  bool IsVisible() const override { return mShown; }
  void Enable(bool aState) override { mEnabled = aState; }
  bool IsEnabled() const override { return mEnabled; }
  void Move(double aX, double aY) override;
  void Resize(double aWidth, double aHeight, bool aRepaint) override;
  void Resize(double aX, double aY, double aWidth, double aHeight, bool aRepaint) override;
  nsSizeMode SizeMode() override { return mSizeMode; }
  void SetSizeMode(nsSizeMode aMode) override;
  nsresult MakeFullScreen(bool aFullScreen) override;
  void SetFocus(Raise, mozilla::dom::CallerType) override {}   // (the server gives the keyboard to the window that is clicked, or new)
  void Invalidate(const LayoutDeviceIntRect& aRect) override;
  nsresult SetTitle(const nsAString& aTitle) override;
  LayoutDeviceIntPoint WidgetToScreenOffset() override;
  void* GetNativeData(uint32_t aDataType) override { return nullptr; }
  void SetInputContext(const InputContext& aContext, const InputContextAction&) override { mInputContext = aContext; }
  InputContext GetInputContext() override { return mInputContext; }
  mozilla::widget::TextEventDispatcherListener* GetNativeTextEventDispatcherListener() override;
  nsresult DispatchEvent(mozilla::WidgetGUIEvent* aEvent, nsEventStatus& aStatus) override;

  // Drawing, in the thread that renders.
  already_AddRefed<DrawTarget> StartRemoteDrawingInRegion(const LayoutDeviceIntRegion& aRegion) override;
  void EndRemoteDrawingInRegion(DrawTarget* aTarget, const LayoutDeviceIntRegion& aRegion) override;

 private:
  ~nsWindow() override;
  void OpenWindow();
  void CloseWindow();
  void Configured(const wp_configure& aNew);              // the server says which place, size and state the window has
  void Pointer(const guievent& aEvent, uint32_t aMods);
  void Button(const guievent& aEvent, uint32_t aMods, uint32_t aBit, bool aDown);
  void Wheel(const guievent& aEvent, uint32_t aMods);
  void Key(const wp_input& aInput);
  static bool Rollup(const LayoutDeviceIntPoint* aPoint); // closes open menus; true: the click has done its work with that

  win* mWin = nullptr;                                    // changed only with sLock held
  RefPtr<DrawTarget> mBack;                               // the picture; belongs to the thread that renders
  uint32_t mCopied = 0;                                   // the number (gen) of the shared buffer that has the whole picture
  bool mShown = false, mEnabled = true, mGone = false;
  nsSizeMode mSizeMode = nsSizeMode_Normal;
  InputContext mInputContext;
  RefPtr<mozilla::widget::TextEventDispatcherListener> mKeyListener;
  uint32_t mButtons = 0;                                  // the buttons that are down
  uint32_t mClickTime = 0, mClickBit = 0, mClickCount = 0;
  LayoutDeviceIntPoint mClickPoint;
};

#endif
