/* This Source Code Form is subject to the terms of the Mozilla Public
 * License, v. 2.0. If a copy of the MPL was not distributed with this
 * file, You can obtain one at http://mozilla.org/MPL/2.0/. */

#include "nsWindow.h"

#include <algorithm>
#include <mutex>
#include <string.h>

#include "gfxPlatform.h"
#include "mozilla/MouseEvents.h"
#include "mozilla/TextEventDispatcher.h"
#include "mozilla/TextEventDispatcherListener.h"
#include "mozilla/TextEvents.h"
#include "mozilla/dom/WheelEventBinding.h"
#include "mozilla/gfx/2D.h"
#include "mozilla/layers/CompositorBridgeChild.h"
#include "mozilla/widget/Screen.h"
#include "mozilla/widget/ScreenManager.h"
#include "nsIRollupListener.h"
#include "nsIWidgetListener.h"

using namespace mozilla;
using namespace mozilla::gfx;
using namespace mozilla::widget;

// win.c knows nothing of threads. The main thread uses it for everything, the thread that renders only to show a picture; whoever uses it holds this lock.
// It is never held while code of Gecko runs.
static std::mutex sLock;
static bool sConnected;
static bool sMenusShouldClose;                            // the server saw a click that is not in a menu

// --- the connection -----------------------------------------------------------------------------------------------------------------------------------------

static void TellScreen() {
  LayoutDeviceIntRect all, work;
  {
    std::lock_guard<std::mutex> hold(sLock);
    const wp_welcome* s = win_screen();
    all = LayoutDeviceIntRect(0, 0, s->width, s->height);
    work = LayoutDeviceIntRect(s->work_x, s->work_y, s->work_w, s->work_h);
  }
  AutoTArray<RefPtr<Screen>, 1> list;
  list.AppendElement(MakeRefPtr<Screen>(all, work, 24, 24, 0, DesktopToLayoutDeviceScale(), CSSToLayoutDeviceScale(), 96.0f,
                                        Screen::IsPseudoDisplay::No, Screen::IsHDR::No));
  ScreenManager::Refresh(std::move(list));
}

bool nsWindow::Connect() {
  sConnected = win_connect("firefox") == 0;
  if (sConnected) TellScreen();
  return sConnected;
}

int nsWindow::Descriptor() { return sConnected ? win_fd() : -1; }

bool nsWindow::HandleMessage() {
  if (!sConnected) return false;
  wp_msg m;
  RefPtr<nsWindow> window;                                // (keeps it alive while the message is handled)
  int got;
  {
    std::lock_guard<std::mutex> hold(sLock);
    got = win_next(&m, 0);
    if (got > 0) {
      win* w = win_find(m.h.window);
      window = w ? static_cast<nsWindow*>(w->user) : nullptr;
    }
  }
  if (got < 0) {                                          // without its server a program with windows has no purpose
    fprintf(stderr, "firefox: the window server has gone\n");
    _exit(1);
  }
  if (got == 0) {                                         // everything is read, and the click did not come to us: it was in another program
    if (sMenusShouldClose) Rollup(nullptr);
    return false;
  }
  if (m.h.type == WP_E_WORKAREA) TellScreen();
  if (!window) return true;
  switch (m.h.type) {
    case WP_E_CONFIGURE:
      window->Configured(m.p.configure);
      break;
    case WP_E_MOVED:
      window->mBounds.MoveTo(m.p.point.x, m.p.point.y);
      window->NotifyWindowMoved(m.p.point.x, m.p.point.y);
      break;
    case WP_E_FOCUS:
      if (nsIWidgetListener* listener = window->mWidgetListener) {
        if (m.p.value) listener->WindowActivated();
        else listener->WindowDeactivated();
      }
      break;
    case WP_E_CLOSE_REQ:
      if (window->mWindowType == WindowType::Popup) sMenusShouldClose = true;
      else if (window->mWidgetListener) window->mWidgetListener->RequestWindowClose(window);
      break;
    case WP_E_LEAVE: {
      WidgetMouseEvent event(true, eMouseExitFromWidget, window, WidgetMouseEvent::eReal);
      event.mExitFrom = Some(window->IsTopLevelWidget() ? WidgetMouseEvent::ePlatformTopLevel : WidgetMouseEvent::ePlatformChild);
      event.AssignEventTime(WidgetEventTime());
      window->DispatchInputEvent(&event);
      break;
    }
    case WP_E_INPUT:
      if (m.p.input.ev.type == GEV_KEY) window->Key(m.p.input);
      if (m.p.input.ev.type == GEV_POINTER) window->Pointer(m.p.input.ev, m.p.input.mods);
      if (m.p.input.ev.type == GEV_WHEEL) window->Wheel(m.p.input.ev, m.p.input.mods);
      break;
  }
  return true;
}

// --- the life of a window -----------------------------------------------------------------------------------------------------------------------------------

nsresult nsWindow::Create(nsIWidget* aParent, const LayoutDeviceIntRect& aRect, InitData* aInitData) {
  BaseCreate(aParent, aInitData);
  mBounds = aRect;
  return NS_OK;
}

nsWindow::~nsWindow() { Destroy(); }

void nsWindow::Destroy() {
  if (mGone) return;
  mGone = true;
  CloseWindow();
  nsBaseWidget::Destroy();
  nsBaseWidget::OnDestroy();
}

// The window of the server exists only while the widget is shown.
void nsWindow::OpenWindow() {
  bool popup = mWindowType == WindowType::Popup;
  LayoutDeviceIntPoint at = popup ? mBounds.TopLeft() : LayoutDeviceIntPoint(WP_AUTO, WP_AUTO);
  {
    std::lock_guard<std::mutex> hold(sLock);
    mWin = win_create(popup ? WP_K_POPUP : WP_K_NORMAL, at.x, at.y, std::max(mBounds.width, 1), std::max(mBounds.height, 1), "Nightly");     // (the name of builds that are not Mozilla's: "Firefox" is a trademark)
    if (!mWin) return;
    mWin->user = this;
    mCopied = 0;
    mBounds.width = mWin->width;                          // (the server makes a window that does not fit smaller, and moves it)
    mBounds.height = mWin->height;
    mBounds.MoveTo(mWin->x, mWin->y);
    if (!popup) win_set_icon(mWin, "firefox");
    if (mSizeMode != nsSizeMode_Normal) win_set_state(mWin, mSizeMode == nsSizeMode_Minimized ? WP_S_MINIMISED : WP_S_MAXIMISED);
  }
}

void nsWindow::CloseWindow() {
  std::lock_guard<std::mutex> hold(sLock);
  if (mWin) win_close(mWin);
  mWin = nullptr;
}

void nsWindow::Show(bool aState) {
  if (aState == mShown || mGone) return;
  mShown = aState;
  if (!aState) {
    CloseWindow();
    return;
  }
  LayoutDeviceIntRect wanted = mBounds;
  OpenWindow();
  RefPtr<nsWindow> alive(this);
  if (mBounds.TopLeft() != wanted.TopLeft()) NotifyWindowMoved(mBounds.x, mBounds.y);
  if (mBounds.Size() != wanted.Size() && mWidgetListener) mWidgetListener->WindowResized(this, mBounds.width, mBounds.height);
  Invalidate(mBounds);
}

void nsWindow::Configured(const wp_configure& aNew) {
  if (mWindowType == WindowType::Popup) {                 // Firefox chooses size and place of a menu. This answer may be to an older question: a preview
    Invalidate(mBounds);                                  // of a tab grows while it opens, and must not get its first size back
    return;
  }
  LayoutDeviceIntRect old = mBounds;
  mBounds = LayoutDeviceIntRect(aNew.x, aNew.y, aNew.buf.width, aNew.buf.height);
  nsSizeMode mode = aNew.state == WP_S_MINIMISED ? nsSizeMode_Minimized : aNew.state == WP_S_NORMAL ? nsSizeMode_Normal
                    : mSizeMode == nsSizeMode_Fullscreen ? nsSizeMode_Fullscreen : nsSizeMode_Maximized;
  if (mode != mSizeMode) {
    mSizeMode = mode;
    if (mWidgetListener) mWidgetListener->SizeModeChanged(mode);
  }
  if (mBounds.TopLeft() != old.TopLeft()) NotifyWindowMoved(mBounds.x, mBounds.y);
  if (mBounds.Size() != old.Size()) {
    if (mWidgetListener) mWidgetListener->WindowResized(this, mBounds.width, mBounds.height);
    if (mAttachedWidgetListener) mAttachedWidgetListener->WindowResized(this, mBounds.width, mBounds.height);
  }
  Invalidate(mBounds);                                    // the shared buffer may be a new, empty one
}

void nsWindow::Move(double aX, double aY) {
  LayoutDeviceIntPoint to(NSToIntRound(aX), NSToIntRound(aY));
  if (mWindowType != WindowType::Popup) return;           // the user, or the server, chooses the place of an ordinary window
  {
    std::lock_guard<std::mutex> hold(sLock);
    if (mWin && to != mBounds.TopLeft()) win_move(mWin, to.x, to.y);
  }
  mBounds.MoveTo(to);
  NotifyWindowMoved(to.x, to.y);
}

void nsWindow::Resize(double aWidth, double aHeight, bool aRepaint) {
  int32_t width = NSToIntRound(aWidth), height = NSToIntRound(aHeight);
  ConstrainSize(&width, &height);
  if (mBounds.width == width && mBounds.height == height) return;
  {
    std::lock_guard<std::mutex> hold(sLock);
    if (mWin) win_resize(mWin, std::max(width, 1), std::max(height, 1));      // (the answer, WP_E_CONFIGURE, has the size that the window really gets)
  }
  mBounds.SizeTo(width, height);
  if (mWidgetListener) mWidgetListener->WindowResized(this, width, height);
  if (mAttachedWidgetListener) mAttachedWidgetListener->WindowResized(this, width, height);
}

void nsWindow::Resize(double aX, double aY, double aWidth, double aHeight, bool aRepaint) {
  RefPtr<nsWindow> alive(this);
  Move(aX, aY);
  Resize(aWidth, aHeight, aRepaint);
}

void nsWindow::SetSizeMode(nsSizeMode aMode) {
  if (aMode == mSizeMode) return;
  mSizeMode = aMode;
  {
    std::lock_guard<std::mutex> hold(sLock);
    if (mWin) win_set_state(mWin, aMode == nsSizeMode_Normal ? WP_S_NORMAL : aMode == nsSizeMode_Minimized ? WP_S_MINIMISED : WP_S_MAXIMISED);
  }
  if (mWidgetListener) mWidgetListener->SizeModeChanged(aMode);
}

// The server has no windows without a frame that cover everything. "Full screen" is as large as a window can get here.
nsresult nsWindow::MakeFullScreen(bool aFullScreen) {
  SetSizeMode(aFullScreen ? nsSizeMode_Fullscreen : nsSizeMode_Normal);
  return NS_OK;
}

nsresult nsWindow::SetTitle(const nsAString& aTitle) {
  std::lock_guard<std::mutex> hold(sLock);
  if (mWin) win_set_title(mWin, NS_ConvertUTF16toUTF8(aTitle).get());
  return NS_OK;
}

LayoutDeviceIntPoint nsWindow::WidgetToScreenOffset() { return mBounds.TopLeft(); }

nsresult nsWindow::DispatchEvent(WidgetGUIEvent* aEvent, nsEventStatus& aStatus) {
  aStatus = nsEventStatus_eIgnore;
  nsIWidgetListener* listener = mAttachedWidgetListener ? mAttachedWidgetListener : mWidgetListener;
  if (listener) aStatus = listener->HandleEvent(aEvent, mUseAttachedEvents);
  return NS_OK;
}

// --- drawing ------------------------------------------------------------------------------------------------------------------------------------------------

void nsWindow::Invalidate(const LayoutDeviceIntRect& aRect) {
  if (!mShown) return;
  if (layers::CompositorBridgeChild* renderer = GetRemoteRenderer()) renderer->SendForcePresent(wr::RenderReasons::WIDGET);
}

already_AddRefed<DrawTarget> nsWindow::StartRemoteDrawingInRegion(const LayoutDeviceIntRegion& aRegion) {
  IntSize size = GetClientSize().ToUnknownSize();
  if (size.IsEmpty()) return nullptr;
  if (!mBack || mBack->GetSize() != size) mBack = Factory::CreateDrawTarget(BackendType::SKIA, size, SurfaceFormat::B8G8R8X8);
  return do_AddRef(mBack);
}

void nsWindow::EndRemoteDrawingInRegion(DrawTarget* aTarget, const LayoutDeviceIntRegion& aRegion) {
  uint8_t* data;
  IntSize size;
  int32_t stride;
  SurfaceFormat format;
  std::lock_guard<std::mutex> hold(sLock);
  if (!mWin || !mWin->pixels || !aTarget->LockBits(&data, &size, &stride, &format)) return;
  IntRect both(0, 0, std::min(size.width, mWin->width), std::min(size.height, mWin->height));
  IntRect part = aRegion.GetBounds().ToUnknownRect().Intersect(both);
  if (mCopied != mWin->gen) part = both;                  // a buffer that has nothing of the picture yet
  mCopied = mWin->gen;
  for (int y = part.y; y < part.YMost(); y++) {
    memcpy(reinterpret_cast<uint8_t*>(mWin->pixels) + y * mWin->pitch + 4 * part.x, data + y * stride + 4 * part.x, 4 * part.width);
  }
  aTarget->ReleaseBits(data);
  if (!part.IsEmpty()) win_damage(mWin, part.x, part.y, part.width, part.height);
}

// --- the mouse ----------------------------------------------------------------------------------------------------------------------------------------------

// The bits of the server are those of a USB keyboard: for each side control, shift, alt, "windows".
static Modifiers ToModifiers(uint32_t aMods) {
  Modifiers m = MODIFIER_NONE;
  if (aMods & 0x11) m |= MODIFIER_CONTROL;
  if (aMods & 0x22) m |= MODIFIER_SHIFT;
  if (aMods & 0x04) m |= MODIFIER_ALT;
  if (aMods & 0x40) m |= MODIFIER_ALTGRAPH;               // (the right Alt key makes characters; it is not for shortcuts)
  if (aMods & 0x88) m |= MODIFIER_META;
  return m;
}

static int16_t ToButtons(uint32_t aButtons) {
  return (aButtons & GBTN_LEFT ? MouseButtonsFlag::ePrimaryFlag : 0) | (aButtons & GBTN_RIGHT ? MouseButtonsFlag::eSecondaryFlag : 0) |
         (aButtons & GBTN_MIDDLE ? MouseButtonsFlag::eMiddleFlag : 0);
}

bool nsWindow::Rollup(const LayoutDeviceIntPoint* aPoint) {
  sMenusShouldClose = false;
  nsIRollupListener* listener = GetActiveRollupListener();
  if (!listener || !listener->GetRollupWidget()) return false;
  nsIRollupListener::RollupOptions options;
  options.mFlush = nsIRollupListener::FlushViews::Yes;
  options.mPoint = aPoint;
  return listener->Rollup(options);
}

void nsWindow::Pointer(const guievent& aEvent, uint32_t aMods) {
  uint32_t changed = aEvent.buttons ^ mButtons;
  mButtons = aEvent.buttons;
  if (!changed) {
    WidgetMouseEvent event(true, eMouseMove, this, WidgetMouseEvent::eReal);
    event.mRefPoint = LayoutDeviceIntPoint(aEvent.x, aEvent.y);
    event.mModifiers = ToModifiers(aMods);
    event.mButtons = ToButtons(mButtons);
    event.AssignEventTime(WidgetEventTime());
    DispatchInputEvent(&event);
  }
  for (uint32_t bit : {GBTN_LEFT, GBTN_RIGHT, GBTN_MIDDLE}) {
    if ((changed & bit) && !mGone) Button(aEvent, aMods, bit, mButtons & bit);
  }
}

void nsWindow::Button(const guievent& aEvent, uint32_t aMods, uint32_t aBit, bool aDown) {
  LayoutDeviceIntPoint at(aEvent.x, aEvent.y);
  if (aDown && mWindowType != WindowType::Popup) {
    LayoutDeviceIntPoint onScreen = at + WidgetToScreenOffset();
    if (Rollup(&onScreen) || mGone) return;
  }
  if (aDown) {                                            // the server knows no double clicks: twice, quickly, at the same place
    bool again = aBit == mClickBit && aEvent.time_ms - mClickTime < 400 && abs(at.x - mClickPoint.x) < 4 && abs(at.y - mClickPoint.y) < 4;
    mClickCount = again ? mClickCount + 1 : 1;
    mClickBit = aBit;
    mClickTime = aEvent.time_ms;
    mClickPoint = at;
  }
  WidgetMouseEvent event(true, aDown ? eMouseDown : eMouseUp, this, WidgetMouseEvent::eReal);
  event.mRefPoint = at;
  event.mModifiers = ToModifiers(aMods);
  event.mButton = aBit == GBTN_LEFT ? MouseButton::ePrimary : aBit == GBTN_RIGHT ? MouseButton::eSecondary : MouseButton::eMiddle;
  event.mButtons = ToButtons(mButtons);
  event.mClickCount = mClickCount;
  event.AssignEventTime(WidgetEventTime());
  DispatchInputEvent(&event);
  if (aDown && aBit == GBTN_RIGHT && !mGone) {
    WidgetPointerEvent menu(true, eContextMenu, this);
    menu.mRefPoint = at;
    menu.mModifiers = event.mModifiers;
    menu.mButton = MouseButton::eSecondary;
    menu.mClickCount = 1;
    menu.AssignEventTime(WidgetEventTime());
    DispatchInputEvent(&menu);
  }
}

void nsWindow::Wheel(const guievent& aEvent, uint32_t aMods) {
  WidgetWheelEvent event(true, eWheel, this);
  event.mRefPoint = LayoutDeviceIntPoint(aEvent.x, aEvent.y);
  event.mModifiers = ToModifiers(aMods);
  event.mDeltaMode = dom::WheelEvent_Binding::DOM_DELTA_LINE;
  event.mDeltaY = -3.0 * aEvent.wheel;                    // a step of the wheel towards the screen is positive and scrolls up, three lines
  event.mLineOrPageDeltaY = -3 * aEvent.wheel;
  event.AssignEventTime(WidgetEventTime());
  DispatchInputEvent(&event);
}

// --- the keyboard -------------------------------------------------------------------------------------------------------------------------------------------

// Gecko wants somebody to talk to about input methods (for Chinese, for example). There are none here.
class KeyListener final : public TextEventDispatcherListener {
 public:
  NS_DECL_ISUPPORTS
  NS_IMETHOD NotifyIME(TextEventDispatcher* aDispatcher, const IMENotification& aNotification) override {
    if (aNotification.mMessage == REQUEST_TO_COMMIT_COMPOSITION) aDispatcher->CommitComposition(mStatus);
    return NS_OK;
  }
  NS_IMETHOD_(IMENotificationRequests) GetIMENotificationRequests() override { return IMENotificationRequests(); }
  NS_IMETHOD_(void) OnRemovedFrom(TextEventDispatcher*) override {}
  NS_IMETHOD_(void) WillDispatchKeyboardEvent(TextEventDispatcher*, WidgetKeyboardEvent&, uint32_t, void*) override {}

 private:
  ~KeyListener() = default;
  nsEventStatus mStatus = nsEventStatus_eIgnore;
};
NS_IMPL_ISUPPORTS(KeyListener, TextEventDispatcherListener, nsISupportsWeakReference)

TextEventDispatcherListener* nsWindow::GetNativeTextEventDispatcherListener() {
  if (!mKeyListener) mKeyListener = new KeyListener();
  return mKeyListener;
}

// The keys that are no characters: the number of the key in USB's table, Firefox' old and new name for what it does, and the name of the key itself.
struct NamedKey {
  uint32_t usage, keyCode;
  KeyNameIndex name;
  CodeNameIndex code;
};
static const NamedKey sNamedKeys[] = {
    {0x28, NS_VK_RETURN, KEY_NAME_INDEX_Enter, CODE_NAME_INDEX_Enter},
    {0x29, NS_VK_ESCAPE, KEY_NAME_INDEX_Escape, CODE_NAME_INDEX_Escape},
    {0x2a, NS_VK_BACK, KEY_NAME_INDEX_Backspace, CODE_NAME_INDEX_Backspace},
    {0x2b, NS_VK_TAB, KEY_NAME_INDEX_Tab, CODE_NAME_INDEX_Tab},
    {0x39, NS_VK_CAPS_LOCK, KEY_NAME_INDEX_CapsLock, CODE_NAME_INDEX_CapsLock},
    {0x49, NS_VK_INSERT, KEY_NAME_INDEX_Insert, CODE_NAME_INDEX_Insert},
    {0x4a, NS_VK_HOME, KEY_NAME_INDEX_Home, CODE_NAME_INDEX_Home},
    {0x4b, NS_VK_PAGE_UP, KEY_NAME_INDEX_PageUp, CODE_NAME_INDEX_PageUp},
    {0x4c, NS_VK_DELETE, KEY_NAME_INDEX_Delete, CODE_NAME_INDEX_Delete},
    {0x4d, NS_VK_END, KEY_NAME_INDEX_End, CODE_NAME_INDEX_End},
    {0x4e, NS_VK_PAGE_DOWN, KEY_NAME_INDEX_PageDown, CODE_NAME_INDEX_PageDown},
    {0x4f, NS_VK_RIGHT, KEY_NAME_INDEX_ArrowRight, CODE_NAME_INDEX_ArrowRight},
    {0x50, NS_VK_LEFT, KEY_NAME_INDEX_ArrowLeft, CODE_NAME_INDEX_ArrowLeft},
    {0x51, NS_VK_DOWN, KEY_NAME_INDEX_ArrowDown, CODE_NAME_INDEX_ArrowDown},
    {0x52, NS_VK_UP, KEY_NAME_INDEX_ArrowUp, CODE_NAME_INDEX_ArrowUp},
    {0x58, NS_VK_RETURN, KEY_NAME_INDEX_Enter, CODE_NAME_INDEX_NumpadEnter},
    {0xe0, NS_VK_CONTROL, KEY_NAME_INDEX_Control, CODE_NAME_INDEX_ControlLeft},
    {0xe1, NS_VK_SHIFT, KEY_NAME_INDEX_Shift, CODE_NAME_INDEX_ShiftLeft},
    {0xe2, NS_VK_ALT, KEY_NAME_INDEX_Alt, CODE_NAME_INDEX_AltLeft},
    {0xe4, NS_VK_CONTROL, KEY_NAME_INDEX_Control, CODE_NAME_INDEX_ControlRight},
    {0xe5, NS_VK_SHIFT, KEY_NAME_INDEX_Shift, CODE_NAME_INDEX_ShiftRight},
    {0xe6, NS_VK_ALTGR, KEY_NAME_INDEX_AltGraph, CODE_NAME_INDEX_AltRight},
};
// The keypad without Num Lock: the server has made it a movement of the cursor.
static const NamedKey sCursorKeys[] = {
    {GKEY_UP, NS_VK_UP, KEY_NAME_INDEX_ArrowUp, CODE_NAME_INDEX_Numpad8},
    {GKEY_DOWN, NS_VK_DOWN, KEY_NAME_INDEX_ArrowDown, CODE_NAME_INDEX_Numpad2},
    {GKEY_LEFT, NS_VK_LEFT, KEY_NAME_INDEX_ArrowLeft, CODE_NAME_INDEX_Numpad4},
    {GKEY_RIGHT, NS_VK_RIGHT, KEY_NAME_INDEX_ArrowRight, CODE_NAME_INDEX_Numpad6},
    {GKEY_HOME, NS_VK_HOME, KEY_NAME_INDEX_Home, CODE_NAME_INDEX_Numpad7},
    {GKEY_END, NS_VK_END, KEY_NAME_INDEX_End, CODE_NAME_INDEX_Numpad1},
    {GKEY_DELETE, NS_VK_DELETE, KEY_NAME_INDEX_Delete, CODE_NAME_INDEX_NumpadDecimal},
};

static CodeNameIndex CodeOfCharacterKey(uint32_t aUsage) {
  static const CodeNameIndex others[] = {                 // 0x2c to 0x38
      CODE_NAME_INDEX_Space, CODE_NAME_INDEX_Minus, CODE_NAME_INDEX_Equal, CODE_NAME_INDEX_BracketLeft, CODE_NAME_INDEX_BracketRight,
      CODE_NAME_INDEX_Backslash, CODE_NAME_INDEX_Backslash, CODE_NAME_INDEX_Semicolon, CODE_NAME_INDEX_Quote, CODE_NAME_INDEX_Backquote,
      CODE_NAME_INDEX_Comma, CODE_NAME_INDEX_Period, CODE_NAME_INDEX_Slash};
  if (aUsage >= 0x04 && aUsage <= 0x1d) return CodeNameIndex(CODE_NAME_INDEX_KeyA + (aUsage - 0x04));
  if (aUsage >= 0x1e && aUsage <= 0x26) return CodeNameIndex(CODE_NAME_INDEX_Digit1 + (aUsage - 0x1e));
  if (aUsage == 0x27) return CODE_NAME_INDEX_Digit0;
  if (aUsage >= 0x2c && aUsage <= 0x38) return others[aUsage - 0x2c];
  if (aUsage == 0x64) return CODE_NAME_INDEX_IntlBackslash;
  return CODE_NAME_INDEX_UNKNOWN;
}

void nsWindow::Key(const wp_input& aInput) {
  const NamedKey* named = nullptr;
  for (const NamedKey& k : sNamedKeys) if (k.usage == aInput.usage) named = &k;
  if (!named && aInput.usage >= 0x59 && aInput.usage <= 0x63) {
    for (const NamedKey& k : sCursorKeys) if (k.usage == aInput.ev.key) named = &k;
  }

  WidgetKeyboardEvent event(true, aInput.ev.pressed ? eKeyDown : eKeyUp, this);
  event.mModifiers = ToModifiers(aInput.mods);
  event.mIsRepeat = aInput.repeat;
  if (named) {
    event.mKeyCode = named->keyCode;
    event.mKeyNameIndex = named->name;
    event.mCodeNameIndex = named->code;
  } else if (aInput.usage >= 0x3a && aInput.usage <= 0x45) {
    uint32_t n = aInput.usage - 0x3a;
    event.mKeyCode = NS_VK_F1 + n;
    event.mKeyNameIndex = KeyNameIndex(KEY_NAME_INDEX_F1 + n);
    event.mCodeNameIndex = CodeNameIndex(CODE_NAME_INDEX_F1 + n);
  } else if (aInput.ev.key) {
    uint32_t c = aInput.ev.key;
    if (c < 32) c += 'a' - 1;                             // Ctrl and a letter came as a control character, as a terminal wants it
    event.mKeyNameIndex = KEY_NAME_INDEX_USE_STRING;
    AppendUCS4ToUTF16(c, event.mKeyValue);
    event.mKeyCode = c < 128 ? WidgetUtils::ComputeKeyCodeFromChar(c) : 0;
    event.mCodeNameIndex = CodeOfCharacterKey(aInput.usage);
  } else {
    return;
  }
  event.AssignEventTime(WidgetEventTime());

  RefPtr<TextEventDispatcher> dispatcher = GetTextEventDispatcher();
  if (NS_FAILED(dispatcher->BeginNativeInputTransaction())) return;
  nsEventStatus status = nsEventStatus_eIgnore;
  dispatcher->DispatchKeyboardEvent(event.mMessage, event, status);
  if (aInput.ev.pressed && !mGone && status != nsEventStatus_eConsumeNoDefault) dispatcher->MaybeDispatchKeypressEvents(event, status);
}
