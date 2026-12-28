# Licence check: Bluetooth on the Raspberry Pi 4B, the CYW43455 (milestone M5, checked 2026-12-28)

No foreign source file was imported or adapted. This record covers (1) the firmware file, (2) where the facts in the code come from. The report is section 96 of `ARM64-PORT.md`.

## 1. The firmware file (data for the chip, not linked into the kernel or a program)

| file | bytes | licence | decision |
|---|---|---|---|
| `debian/firmware/broadcom/BCM4345C0.hcd` of the repository `RPi-Distro/bluez-firmware`, commit `924fde7d1f0613d796e4512ac44ac33e4b91c4e3`; SHA-256 `51c45e77ddad91a19e96dc8fb75295b2087c279940df2634b23baf71b6dea42c` | 63 806 | "Cypress Wireless Connectivity Devices Driver End User License Agreement", according to `debian/copyright` of the same commit | **not shipped**; the user fetches it |

It is the same licence as the one of the Wi-Fi firmware, and the same reasons hold (`LICENCE-CHECK-wifi.md`, section 1): object code only, only for use with Cypress chips, not transferable.
`arm64/tools/fetch_bt_firmware.sh` (`make bt-firmware`) shows the name of the licence, asks for "yes", fetches the file into the untracked directory `arm64/firmware-bt/` and keeps it only if
size and SHA-256 are right. The image build copies it to `/lib/firmware/brcm/` if it is there. The file was fetched once into a scratch directory to make the sum and to look at its form; it is not in the repository.

The file `LICENSE.cypress` in the root of that repository is a saved web page and not the licence text; `debian/copyright` has the text.

The tests do not need the file: `tools/bt_test.py` makes one of random bytes in the same form.

## 2. The code (`arm64/lit/bluetooth.nw`, `tools/btmodel.py`, `tools/bt_test.*`): written new for Ulix

| what | source of the facts |
|---|---|
| HCI, L2CAP, ATT/GATT, SMP, the numbers of commands and events; the example values for `c1` and `s1` | Bluetooth Core Specification (public) |
| boot protocol, HID over GATT, report maps | Bluetooth HID and HOGP profiles, USB HID 1.11 (public) |
| AES-128 and its example | FIPS 197 (public domain) |
| mini UART and GPIO registers | BCM2711 peripherals datasheet; the known corrections to the BCM2835 one |
| pins 30 to 33, the interrupt, line 0 of the expansion GPIO as `BT_ON` | facts from the device tree of the board (see `LICENCE-CHECK-wifi.md`, sections 3 and 4); no text copied |
| the maker's commands `fc2e` (a program follows), `fc4c`/`fc4e` (in the file itself), `fc01` (set the address) | widely documented facts about Broadcom chips; no code read or copied for them |

No code of BlueZ (GPL-2.0) or of the Linux kernel (GPL-2.0-only) was copied.
