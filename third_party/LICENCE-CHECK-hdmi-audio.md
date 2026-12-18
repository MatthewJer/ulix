# Licence check: HDMI audio on the Raspberry Pi 4B (issue #74, checked 2026-12-18)

Nothing was imported or adapted. `arm64/lit/sound.nw` (`hdmicalc.h`, `hdmiaudio.c`) is new code. The maintainer allowed *reading* Linux for facts; Linux is GPL-2.0-only
and the project is GPLv3, so no code, no function or variable names, no comments and no structure of it were taken. The driver is organised differently on purpose
(pure calculations in a header with a host test; one `struct port` for the two cores; a snapshot-and-print dump).

## Facts, and where each came from

| fact | source | licence of the source |
|---|---|---|
| HDMI0 core at `0xfef00700`, HDMI1 at `0xfef05700`, packet RAM at `0xfef01b00` / `0xfef06b00`, shared "HD" block at `0xfef20000`, DVP clock block at `0xfef00000`; DMA request lines 10 (HDMI0) and 17 (HDMI1); DMA channel n has SPI 80+n | Linux `arch/arm/boot/dts/broadcom/bcm2711.dtsi`, `bcm2711-rpi.dtsi` (read through raw.githubusercontent.com) | GPL-2.0 OR MIT for the dtsi files (facts only) |
| audio clock of the HDMI blocks: 108 MHz fixed clock through the DVP gates, gate bits 3 (HDMI0) and 4 (HDMI1) in the register at offset 8, a set bit stops the clock | `bcm2711.dtsi`, Linux `drivers/clk/bcm/clk-bcm2711-dvp.c` | GPL-2.0-only (fact only) |
| register offsets in the HD block (`MAI_CTL` 0x10, `MAI_THR` 0x14, `MAI_FMT` 0x18, `MAI_DATA` 0x1c, `MAI_SMP` 0x20; HDMI1: +0x20) and in the core (`MAI_CHANNEL_MAP` 0x9c, `MAI_CONFIG` 0xa0, `AUDIO_PACKET_CONFIG` 0xb8, `RAM_PACKET_CONFIG` 0xbc, `RAM_PACKET_STATUS` 0xc4, `CRP_CFG` 0xc8, `CTS_0/1` 0xcc/0xd0, `SCHEDULER_CONTROL` 0xe0, `HOTPLUG` 0x1a8); packet slot stride 0x24 | Linux `drivers/gpu/drm/vc4/vc4_hdmi_regs.h` | GPL-2.0-only (numbers only) |
| bit positions of `MAI_CTL`, `MAI_THR`, `MAI_SMP` (N bits 31..8, M bits 7..0, N/(M+1) cycles per sample), `MAI_FMT` (format 23..16: PCM = 2, rate code 15..8), `AUDIO_PACKET_CONFIG`, `MAI_CONFIG`, `CRP_CFG`, `SCHEDULER_CONTROL` (bit 0 HDMI mode, bit 1 active), rate codes (44100 = 8, 48000 = 9) | Linux `drivers/gpu/drm/vc4/vc4_regs.h` | GPL-2.0-only (numbers only) |
| order of the steps (FIFO reset, timer, format, control, packet configuration, thresholds 0x10/0x1c, config with reversed bit order, channel map, N and CTS, infoframe, then DMA), stop sequence, burst of 2 words, 4-byte bus width, infoframe packet index = type - 0x80, 7-byte steps of two words | Linux `drivers/gpu/drm/vc4/vc4_hdmi.c` | GPL-2.0-only (a description of the sequence; no code kept) |
| clock regeneration `128 fs = f_TMDS * N / CTS`, recommended N (6144 at 48 kHz, 6272 at 44.1 kHz) and the CTS values of the table (148500 for 1080p60 at 48 kHz, 165000 at 44.1 kHz, 25200 / 28000 for 25.2 MHz ...) | HDMI 1.4 specification, audio clock regeneration (publicly described; the numbers are checked by `tools/hdmi_audio_test.c`). Linux uses N = 128 fs / 1000 instead, which the standard also allows; the recommended N was used | public standard |
| IEC 60958 sub-frame (preamble 0..3, sample 4..27, V, U, C, P; even parity over bits 4..31) and the consumer channel status bytes (byte 0 consumer / PCM / copyright flag, byte 2 channel number, byte 3 sampling frequency code, byte 4 word length code) | IEC 60958-1/-3 as described in public sources (S/PDIF) | public standard |
| audio infoframe: type 0x84, version 1, payload length 10, PB1 channel count - 1, checksum so that the sum is 0 | CTA-861 / HDMI 1.4 | public standard |
| the block-start marker 8 in the preamble (`B_FRAME_IDENTIFIER` = 8) | Linux `vc4_hdmi.c` (a number; the comment there says it is what alsa-lib sends) | GPL-2.0-only (number only); **not confirmed**, see the board checklist |
| HSM / pixel clocks of the common modes | CTA-861 timing tables (25.175, 74.25, 148.5, 297 MHz) | public standard |

## Permissive sources looked for first

FreeBSD (BSD-2-Clause): no vc4 HDMI driver; HDMI audio only through VCHIQ (`bcm2835_audio.c`). NetBSD (BSD-2-Clause): `vcaudio(4)` through VCHIQ.
OpenBSD: nothing found for bcm2711 HDMI audio. Circle (GPL-3.0): not read. The BCM2711 datasheet does not document the HDMI block.
So the registers have no permissively licensed source; they are facts (numbers) taken from the Linux headers and the device tree, which the maintainer allowed.

## Status

The sequence is **untested on hardware**. Where a fact is uncertain (the preamble marker, the layout of the packet slot, which core the firmware uses, the pixel clock) the driver prints the registers
and the board checklist in `ARM64-PORT.md` section 80 says what to compare.
