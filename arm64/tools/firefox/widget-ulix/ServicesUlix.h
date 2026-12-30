/* This Source Code Form is subject to the terms of the Mozilla Public
 * License, v. 2.0. If a copy of the MPL was not distributed with this
 * file, You can obtain one at http://mozilla.org/MPL/2.0/. */

// Two small services that every window system of Firefox has. Scripts of the browser ask for them without checking that they exist.
#ifndef ServicesUlix_h_
#define ServicesUlix_h_

#include "mozilla/AppShutdown.h"
#include "nsINetworkLinkService.h"
#include "nsUserIdleService.h"

// How long has the user done nothing? The window server cannot tell, so Firefox counts from the last event in one of its own windows (the class of all
// systems does that).
class UserIdleServiceUlix final : public nsUserIdleService {
 public:
  static already_AddRefed<nsUserIdleService> GetInstance() {
    RefPtr<nsUserIdleService> service = nsUserIdleService::GetInstance();
    if (!service && !mozilla::AppShutdown::IsInOrBeyond(mozilla::ShutdownPhase::AppShutdownConfirmed)) service = new UserIdleServiceUlix();
    return service.forget();
  }
};

// Is there a network? The kernel sends no messages about it. The answer is "probably": then Firefox simply tries, and shows an error page if it fails.
class NetworkLinkServiceUlix final : public nsINetworkLinkService {
 public:
  NS_DECL_THREADSAFE_ISUPPORTS
  NS_DECL_NSINETWORKLINKSERVICE

 private:
  ~NetworkLinkServiceUlix() = default;
};

#endif
