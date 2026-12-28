# Licence check: FFmpeg (milestone M9; checked 2026-12-28 in the tree of the tag)

- Name:         FFmpeg (libavformat, libavcodec, libswresample, libswscale, libavutil)
- Upstream URL: <https://ffmpeg.org>, mirror <https://github.com/FFmpeg/FFmpeg>
- Tag:          `n8.1.4` (commit `b591b1fc0f69af869a2462963b96ef8aeeb456b6`), shallow submodule `third_party/ffmpeg`
- Licence:      LGPL-2.1-or-later for what we build (`LICENSE.md`). `configure --enable-version3` makes it LGPL-3.0-or-later; `configure` demands that for OpenSSL 3 (Apache-2.0), and it prints
  "License: LGPL version 3 or later" for our options. **`--enable-gpl` and `--enable-nonfree` are not used**: none of the parts that `LICENSE.md` lists as GPL are built.
- Why it is compatible with GPLv3: LGPL-3.0 is GPLv3 with additional permissions. The text is on the disk (`/musl/ffmpeg-licence.txt`).
- `LICENSE.md` also says that OpenSSL is incompatible with the GPL. That is true for OpenSSL before 3.0; ours is 3.x under Apache-2.0.
- Linux code in it? No code of the kernel.
- Patches:      none. Our side is `arm64/lit/film.nw` and the rules in `arm64/libc/Makefile`.
- **Patents:** H.264, HEVC and AAC are covered by patents in some countries, whatever the licence of the code says. We publish source code; whoever distributes finished images should know that.
  VP8, VP9, Opus, Vorbis and FLAC are free of licence fees.

`arm64/tools/testclip.mp4` is our own: made with FFmpeg's test sources (colours, a test picture, a tone).
