/* This Source Code Form is subject to the terms of the Mozilla Public
 * License, v. 2.0. If a copy of the MPL was not distributed with this
 * file, You can obtain one at http://mozilla.org/MPL/2.0/. */

#include "ServicesUlix.h"

#include "nsINetAddr.h"

NS_IMPL_ISUPPORTS(NetworkLinkServiceUlix, nsINetworkLinkService)

NS_IMETHODIMP NetworkLinkServiceUlix::GetIsLinkUp(bool* aUp) {
  *aUp = true;
  return NS_OK;
}

NS_IMETHODIMP NetworkLinkServiceUlix::GetLinkStatusKnown(bool* aKnown) {
  *aKnown = false;
  return NS_OK;
}

NS_IMETHODIMP NetworkLinkServiceUlix::GetLinkType(uint32_t* aType) {
  *aType = LINK_TYPE_UNKNOWN;
  return NS_OK;
}

NS_IMETHODIMP NetworkLinkServiceUlix::GetNetworkID(nsACString& aID) {
  aID.Truncate();
  return NS_OK;
}

NS_IMETHODIMP NetworkLinkServiceUlix::GetDnsSuffixList(nsTArray<nsCString>& aList) {
  aList.Clear();
  return NS_OK;
}

NS_IMETHODIMP NetworkLinkServiceUlix::GetNativeResolvers(nsTArray<mozilla::net::NetAddr>& aList) { return NS_ERROR_NOT_IMPLEMENTED; }

NS_IMETHODIMP NetworkLinkServiceUlix::GetResolvers(nsTArray<RefPtr<nsINetAddr>>& aList) { return NS_ERROR_NOT_IMPLEMENTED; }

NS_IMETHODIMP NetworkLinkServiceUlix::GetPlatformDNSIndications(uint32_t* aIndications) { return NS_ERROR_NOT_IMPLEMENTED; }
