# Licence check: Wi-Fi on the Raspberry Pi 4B, the CYW43455 (issue #79, spike, checked 2026-12-18)

Nothing was imported, adapted or downloaded into the repository. This record covers (1) the firmware files that the driver will need at run time, (2) the BSD
sources the driver will be modelled on, (3) the Linux sources that were read for facts. The report is section 81 of `ARM64-PORT.md`.

## 1. Firmware files (data for the chip, not linked into the kernel)

| file (repository `linux-firmware`, read 2026-12-18) | bytes | licence | decision |
|---|---|---|---|
| `cypress/cyfmac43455-sdio.bin` (`brcm/brcmfmac43455-sdio.bin`) | 616 233 | `LICENCE.cypress` (WHENCE: "Redistributable. See LICENCE.cypress", SPDX `LicenseRef-LICENCE.cypress`) | **not shipped**; the user fetches it |
| `cypress/cyfmac43455-sdio.clm_blob` | 4 733 | the same | **not shipped**; the user fetches it |
| `brcm/brcmfmac43455-sdio.raspberrypi,4-model-b.txt` (NVRAM) | 1 883 | the file header says `GPL-2.0+`, (C) 2018 Raspberry Pi (Trading) Ltd; WHENCE lists the group as GPL-2.0-only | not shipped either (it travels with the other two); GPL-2.0-or-later may be used under GPLv3, GPL-2.0-only could not be combined, but as separate data it is only aggregation |

**What `LICENCE.cypress` allows** ("Cypress Wireless Connectivity Devices Driver End User Licence Agreement (source and binary distribution)", read in full): a
non-exclusive, **non-transferable** licence under Cypress's copyright "to reproduce and distribute the Software in object code form only, solely for use in
connection with Cypress integrated circuit products". It forbids modification, copying beyond the grant, reverse engineering and any use other than that
purpose; the software stays Cypress's property; the licence ends if you break a term; export laws apply; no warranty. It is not an open-source licence.

**Why the repository and the images do not contain them.** An Ulix image runs in qemu and on other boards where the files serve no Cypress chip, so the
"solely for use with Cypress products" purpose is not met; "non-transferable" makes a hand-over by us to the user a question that is better avoided; the repository
already treats the Broadcom boot files (`start4.elf`, `fixup4.dat`, the device tree) the same way (untracked directory `firmware/`, the user copies them).
Shipping an unmodified, separate firmware file next to a GPLv3 system would not make the system a derived work (the kernel does not link it; it is data written to
the chip), so GPLv3 is not the reason; the Cypress terms are. A script (`tools/fetch_wifi_firmware.sh`, to be written) fetches the three files from `linux-firmware`
with a pinned commit and SHA-256 sums into the untracked `firmware-wifi/` and shows the licence name; the image build copies them to `/lib/firmware/brcm/` of the root
file system if they exist. The user accepts the Cypress licence for himself when he fetches.

## 2. BSD sources (the model for the driver)

| source | licence | what we take (later, with the notice kept) |
|---|---|---|
| OpenBSD `sys/dev/ic/bwfm.c`, `bwfmvar.h`, `bwfmreg.h` (Copyright 2010-2016 Broadcom Corporation, 2016-2017 Patrick Wildt) | ISC | the order of the start steps, the iovar names, the layout of the escan and BCDC structures, the ioctl and event numbers, the NVRAM conversion, the CLM upload |
| OpenBSD `sys/dev/sdmmc/if_bwfm_sdio.c`, `if_bwfm_sdio.h` (same authors) | ISC | backplane window, chip clock, firmware download, SDPCM framing, the sequence of the polling task |
| NetBSD `sys/dev/ic/bwfm.c`, `sys/dev/sdmmc/if_bwfm_sdio.c` | the same ISC text (derived from the OpenBSD files) | read for differences (the firmware name search order; blob upload) |
| FreeBSD | BSD-2-Clause | no in-tree driver for this chip (the SDIO bus code exists); an out-of-tree port of OpenBSD/NetBSD `bwfm` was reported on the freebsd-wireless list in March 2026; not read |

What is **not** taken: the framework (`net80211`, `ieee80211_*`, mbufs, taskqs, `sdmmc` function layer). The host WPA handshake of the BSDs is not taken either; the
plan uses the chip's own supplicant (`sup_wpa` = 1, `WLC_SET_WSEC_PMK`), which no BSD uses, so those two items come from Linux facts (below). If code is adapted later,
the ISC notices of Broadcom Corporation and Patrick Wildt go into the chapter and into `THIRD-PARTY.md`, in the form that `third_party/LICENCE-CHECK-bsd-pi-audio.md`
and the FreeBSD notices of `genet.c` use. ISC is compatible with GPLv3.

## 3. Linux (GPL-2.0-only; facts only, no code, no names, no comments, no structure)

| fact | source |
|---|---|
| the Wi-Fi chip is on the Arasan controller `mmc@7e300000` (`sdhci`), 4 bit, non-removable, child `wifi@1` (`brcm,bcm4329-fmac`); SD card on EMMC2 | `arch/arm/boot/dts/broadcom/bcm283x-rpi-wifi-bt.dtsi`, `bcm2711-rpi-4-b.dts` (GPL-2.0; facts) |
| GIC SPI 126 for `sdhci` (and EMMC2) | `bcm2711.dtsi` |
| `WL_ON` = line 1 of the firmware expansion GPIO (names `BT_ON, WL_ON, PWR_LED_OFF, GLOBAL_RESET, VDD_SD_IO_SEL, CAM_GPIO, SD_PWR_ON, SD_OC_N`), reached through the VideoCore | `bcm2711-rpi-4-b.dts`, `bcm2711-rpi.dtsi` (`raspberrypi,firmware-gpio`) |
| pins GPIO 34 to 39 (group `emmc_gpio34`); ALT3 and pulls | named in the dts; the function value is from memory (**unchecked**) |
| mailbox GPIO tags `0x00030041` / `0x00038041` and the offset 128 of the expansion GPIO | memory of `raspberrypi-exp-gpio.c` (**unchecked**) |
| register quirks of the Arasan controller (32 bit access, a pause between writes) | memory of `sdhci-iproc.c` (**unchecked**) |
| the firmware supplicant (`sup_wpa` = 1, `WLC_SET_WSEC_PMK` with a record of length, flags and a 64 byte key; flag 1 = passphrase), the `PSK_SUP` event, the `country` record | memory of `brcmfmac` (`cfg80211.c`, `fwil_types.h`); numbers 268 and the flag 1 are also in OpenBSD's `bwfmreg.h` |

No Linux file was copied or kept. When a driver is written, the register and structure facts are taken from the OpenBSD headers wherever they exist there (almost
everything above does), so that Linux stays a reading aid.

## 4. SDIO and the Arasan controller (issue #80, checked 2026-12-18)

Written new for Ulix (`arm64/lit/wifi.nw` section "The SDIO bus", `arm64/lit/disks.nw` section "The SD host controller"); **no source file of any other
project was copied or kept open as a template for the text.** What each source gave, and under which licence it is allowed:

| source | licence | what was taken |
|---|---|---|
| SD Association, "SDIO Simplified Specification" and "SD Host Controller Simplified Specification" (public) | free to read; facts | CMD5, 3, 7, 52, 53 and their arguments, R4/R5/R6 layouts, the CCCR and FBR registers, the SDHCI register layout and the clock divider |
| OpenBSD `sys/dev/sdmmc/sdmmc_io.c`, `sdmmcreg.h` (ISC, Copyright 2006 Uwe Stuehler and others) | ISC | the order of the start (CMD5 loop, CMD3, CMD7, then CCCR), the register names; the chapter text says "OpenBSD uses the same names", nothing is copied. If code is ever adapted from it, the ISC notice goes into the chapter and into `THIRD-PARTY.md` |
| FreeBSD `sys/dev/sdhci/sdhci_bcm.c` (BSD-2-Clause, Oleksandr Tymoshenko) | BSD-2-Clause | the fact that the BCM2835 "EMMC" controller has no capability register, takes only 32 bit accesses and has the transfer mode and the command in one register; nothing copied |
| Linux `drivers/mmc/host/sdhci-iproc.c`, `sdhci-bcm2835.c` (GPL-2.0-only) | facts only | the same three facts, and the two SD clock periods of pause between writes (read from the code's comments; no code, no names) |
| Linux `drivers/gpio/gpio-raspberrypi-exp.c`, `include/soc/bcm2835/raspberrypi-firmware.h` (GPL-2.0-only) | facts only | the mailbox tags 0x00038041/0x00038043/0x00030041 for the expansion GPIO, the line numbers from 128, the meaning of the answer; the field order of the "set configuration" tag is from memory **(unchecked)** |
| Linux `arch/arm/boot/dts/broadcom/bcm283x.dtsi` (GPL-2.0) | facts only | pins 34 to 39, function ALT3, pull values |

The mailbox clock tag 0x00030002 (clock id 1 = EMMC) and the pull register layout of the BCM2711 (two bits per pin from 0xe4) are from the public Raspberry Pi
firmware wiki and the BCM2711 peripherals datasheet. All facts that only a board can confirm are marked "unchecked" in section 82 of `ARM64-PORT.md`.

## 5. The firmware fetch script (issue #156)

`arm64/tools/fetch_wifi_firmware.sh` is our own file (GPLv3 like the rest). It downloads the three files of section 1 from the `linux-firmware` repository, **commit
`af1629cc577b2c04e16fffe5b930ae9a6a0b0a83`** (main on 2026-12-18), into the untracked `arm64/firmware-wifi/`, only after the user types "yes" to the licence names
(or passes `--yes`), and installs nothing unless the size and the SHA-256 of **all three** match:

| file (name in `firmware-wifi/`) | bytes | SHA-256 |
|---|---|---|
| `brcmfmac43455-sdio.bin` (from `cypress/cyfmac43455-sdio.bin`) | 616 233 | `eaff8d2b6d2501bb5c477ba343900c7487af915898eac13bc91b33b1285dadce` |
| `brcmfmac43455-sdio.clm_blob` (from `cypress/cyfmac43455-sdio.clm_blob`) | 4 733 | `8fbe9fc2952e2fbab062a142c1ea3e261cd74604761e12f304781b911df4a328` |
| `brcmfmac43455-sdio.raspberrypi,4-model-b.txt` (from `brcm/...`) | 1 883 | `edb6f4e4fb19e18940004124feb4ffe160d72fc607243a07a4480338a28b2748` |

The sums were made on the day by fetching the three files into a scratch directory and deleting them afterwards; the files are not in the repository, and the
Makefile copies them into the image only if the directory exists. The sizes agree with section 1.

## Status

Section 4 and 5 added for issues #80 and #156. Open: the first board run settles the facts marked unchecked; each of them is then entered here with its source.
## Status (update, branch `m5-wifi-core`)
The driver `arm64/lit/wifi.nw` (`bwfm.c`, `bwfmproto.h`, `bwfmbus.h`) is written **new** for Ulix, following the structure and numbers of the OpenBSD files named in section 2
(register offsets, command, event and record layouts, the start sequence, NVRAM conversion, SDPCM framing). No text of OpenBSD was copied into a file without being rewritten; the
ISC licence text with the notices of Broadcom Corporation (2010-2016) and Patrick Wildt (2016, 2017) is in the header of `bwfmproto.h` and `bwfm.c` and in `THIRD-PARTY.md`.
The OpenBSD files were read for this only (`bwfm.c`, `bwfmreg.h`, `bwfmvar.h`, `if_bwfm_sdio.c`, `if_bwfm_sdio.h`). The unchecked facts of the Linux table were checked there: the
`WSEC_PMK` record (69 bytes) and the escan, event and `bss_info` layouts are in OpenBSD; the supplicant (`sup_wpa` = 1) and the `PSK_SUP`/`LINK` event details remain Linux facts (numbers only,
no code), to be confirmed on the board. `fakechip.c` and the tests are original work.
Earlier status: report only. Open: the first board run settles the facts marked unchecked; each of them is then entered here with its source.
