# Licence check: Links (issue #106; checked 2026-12-28 in the release archive)

- Name:         Links 2.30, the text browser (`/bin/links`)
- Upstream URL: <https://links.twibright.com/download/links-2.30.tar.bz2>. There is no official git repository, so the archive itself is in `third_party/links/`, as it was published
  (6 569 493 bytes, SHA-256 `c4631c6b5a11527cdc3cb7872fc23b7f2b25c2b021d596be410dadb40315f166`, computed from the download; there is no second source to compare it with). The build checks the sum and unpacks it.
- Licence:      the files say "released under GPL" without a version; `COPYING` is the text of version 2. Section 9 of that licence: if a program does not specify a version, the recipient may choose any
  version ever published. We choose version 3. `COPYING` also has the permission to link with OpenSSL.
- Why it is compatible with GPLv3: see above; OpenSSL 3 is Apache-2.0, which GPLv3 allows anyway.
- Linux code in it? The archive contains two patches for other programs (`framebuffer-accelerator.patch`, `gpm-*.patch`) that are neither applied nor compiled.
- Patches:      none.
