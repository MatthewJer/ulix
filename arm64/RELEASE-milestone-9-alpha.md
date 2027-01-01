# Ulix ARM64, milestone 9 (alpha): Firefox

Ulix on AArch64: the teaching operating system of Hans-Georg Esser (GPLv3), here with its ARM64 port for qemu and the Raspberry Pi 4B. This is an **alpha**. Firefox runs in a window of the Ulix desktop **in qemu**: pages, videos and sound from the internet. **On the Raspberry Pi 4B it starts, but is slow, and the sound is noise** (see "Known problems").

## What is new since milestone 4 (alpha 2)
- **Firefox** 140 ESR, its own source with a window back end for Ulix and a few small changes: tabs, menus, mouse and keyboard, https, WebM video with sound, the JavaScript compiler.
- **A desktop**: window server, panel with start menu, terminal windows, file manager. Started by `startx`.
- **3D graphics**: Mesa with OpenGL and Vulkan, and a driver for the GPU of the Pi 4. Vulkan has drawn on a board.
- **Sound**: `/dev/audio`, the jack, HDMI and USB, and a mixer, so that several programs can play at once. Also a player for videos (`/musl/video`).
- **Wi-Fi and Bluetooth** (keyboards and mice) with the set-up programs `wifisetup` and `btsetup`. They need firmware files that are not part of the images.
- **The kernel**: shared libraries, program files are read on demand, a better scheduler for programs that wait, a swap file, USB hot plug, and it is compiled with optimisation now.

## What is in the downloads
| file | what it is |
|---|---|
| `ulix-qemu-firefox-*.tar.xz` | **start here**: desktop and Firefox in a window of qemu, `sh run-qemu-desktop.sh` |
| `ulix-qemu-virt-*.tar.xz` | the small system without Firefox, as text in your terminal: `sh run-qemu-virt.sh` (ssh on port 2222, telnet 2323) |
| `ulix-qemu-raspi4b-*.tar.xz` | the kernel of the board and a small SD card image for qemu's Raspberry Pi 4B machine: `sh run-qemu-raspi4b.sh` |
| `ulix-rpi4-sd-*.img.xz` | the SD card image **with Firefox** for the real Raspberry Pi 4B, without the firmware (see below) |
| `add_pi_firmware.sh` | puts the Raspberry Pi firmware into the SD card image |
| `ulix-arm64-book-*.pdf` | the source of the ARM64 part as a book |
| `SHA256SUMS-*.txt` | checksums |

## The desktop in qemu, step by step
You need `qemu-system-aarch64` (macOS: `brew install qemu`; Debian/Ubuntu: `apt install qemu-system-arm`) and about 3 GByte of free memory.

1. Unpack and start:
   ```sh
   tar xf ulix-qemu-firefox-*.tar.xz && cd firefox
   sh run-qemu-desktop.sh
   ```
   With a US keyboard: `sh run-qemu-desktop.sh -append keymap=us` (the default is the German layout).
2. A window opens and shows the start messages. After a few seconds you are logged in as `esser`, and a line ends with `$`. Click into the window and type:
   ```
   startx
   ```
   The desktop appears.
3. Double-click **Terminal** and type:
   ```
   /musl/firefox
   ```
   **The first start takes about a minute.** Messages in the terminal, such as `Error fetching region`, do no harm.
4. qemu catches the mouse when you click into its window. Ctrl-Alt-G gives it back (on a Mac: Control-Option-G).
5. To leave the desktop: the start menu at the lower left, *Log out*. To end everything: close the window of qemu. **Changes are thrown away at the end**, also bookmarks; remove `-snapshot` in the script to keep them.

The speed depends on your computer. On an ARM computer (a Mac with Apple silicon, or ARM Linux with access to `/dev/kvm`) the processor runs Ulix directly, and Firefox can be used. On an Intel or AMD computer qemu has to emulate the processor: the desktop works, Firefox is very slow. The script was tried on a Mac with Apple silicon only.

## Raspberry Pi 4B
Full instructions: [`arm64/INSTALL-RPI4.md`](https://github.com/MatthewJer/ulix/blob/milestone-9-alpha/arm64/INSTALL-RPI4.md). In short: the firmware belongs to Broadcom and has its own licence, so you put it in with one command (needs `curl` and `mtools`):

```sh
xz -d ulix-rpi4-sd-*.img.xz
sh add_pi_firmware.sh ulix-rpi4-sd-*.img
diskutil list external                           # find the card (macOS); on Linux: lsblk
diskutil unmountDisk /dev/diskN
sudo dd if=ulix-rpi4-sd-*.img of=/dev/rdiskN bs=4m
```
With a monitor, a keyboard and a mouse the way to the desktop is the same: `startx`. `esser` and `root` have the password `xyz` for telnet and ssh, and every copy of the image has the same ssh host key: use it in your own network only.

## Known problems (alpha)
- **Sound on the Raspberry Pi** ([#177](https://github.com/MatthewJer/ulix/issues/177)): the sound of videos in Firefox was noise on the board. Causes that could be seen in qemu are fixed in this release; that has not been confirmed on a board.
- **OpenGL on the Raspberry Pi** ([#178](https://github.com/MatthewJer/ulix/issues/178)): only the first picture appears. Vulkan works.
- **Firefox does not use the GPU** or the video decoder of the chip: the processor draws and decodes everything. On the Pi 4B it is slow.
- **Memory**: on a Pi with 1 GByte about 90 % is in use while a video plays.
- **YouTube**: the page loads, but the player asks for a login, and no video has been played there yet.
- **Firefox**: add-ons have not been tried; clipboard, dragging and file dialogs are missing; there are no fonts for Arabic, Chinese and others. Its sandbox is switched off: do not use it for anything that matters.
- Bluetooth has not been tried on a board.

## About this Firefox
An unofficial build for Ulix, not made or supported by Mozilla; it calls itself "Nightly". Firefox is under the [Mozilla Public License 2.0](https://www.mozilla.org/MPL/2.0/). The source is the submodule `third_party/firefox` of this repository, and our changes are in `arm64/tools/firefox`. Firefox is a trademark of the Mozilla Foundation. The licences of all other parts: [`THIRD-PARTY.md`](https://github.com/MatthewJer/ulix/blob/milestone-9-alpha/THIRD-PARTY.md).
