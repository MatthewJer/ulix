# Licence check: Firefox (milestone M9, issues #104 to #112; checked 2026-12-29 in the tree of the tag)

- Name:         Firefox, extended support release 140 (Gecko, SpiderMonkey and the program itself)
- Upstream URL: <https://github.com/mozilla-firefox/firefox> (the official repository of Mozilla)
- Tag:          `FIREFOX_140_17_0esr_RELEASE` (commit `6fed6a98fa2b24fe2dcb9bd3e7f13569ce24aeea`), shallow submodule `third_party/firefox`
- Licence:      MPL-2.0 for Mozilla's own code. `LICENSE` names `toolkit/content/license.html`, the list of all other licences in the tree
                (BSD, MIT, Apache-2.0, LGPL-2.1, LGPL-3.0 and more).
- Why it is compatible with GPLv3: MPL-2.0 names the GPL as a "Secondary License" (sections 1.12 and 3.3), unless a file carries the notice of its Exhibit B
  ("Incompatible With Secondary Licenses"). **Not yet checked file by file**; to be done for the parts that we really build.
- **Trademark:** the licence gives no right to the name "Firefox" and the logo. A changed build that is passed on must not use them (`--enable-official-branding` stays off).
- Linux code in it? Not examined yet; only headers that describe the interface of the kernel are to be expected.
- Patches:      none so far (musl will need some; they go to `patches/firefox/`)
- State:        only fetched. Nothing of it is built or runs on Ulix.
