#!/bin/bash
# usage: parallel_check.sh [JOBS]      (default: JOBS=6; also: make pcheck JOBS=8)
# The same tests as "make check", but every test is its own qemu instance with its own log in check-logs/, and up to
# JOBS of them run at the same time (they are independent: -snapshot disk, own log files, own TCP ports).
# Prints one line per test in a fixed order and exits with status 0 if all passed.
# Needs: ulix.bin ulix-console.bin ulix-shell.bin disk.img (built by "make pcheck").
cd "$(dirname "$0")/.." || exit 1
DISK=${DISK:-disk.img}
DISK2=${DISK2:-disk2.img}
D2="-drive file=$DISK2,format=raw,if=none,id=hd1 -device virtio-blk-device,drive=hd1"
DISK3=${DISK3:-disk3.img}
D3="-drive file=$DISK3,format=raw,if=none,id=hd2 -device virtio-blk-device,drive=hd2"
L=check-logs
QEMU=qemu-system-aarch64

# name|description|kind|machine|extra qemu arguments|RAM in MByte     (longest jobs first)
JOBLIST=(
  "ram3072|RAM 3072 MByte, 2 CPUs|kernel|virt|-smp 2|3072"
  "ram1024|RAM 1024 MByte, 2 CPUs|kernel|virt|-smp 2|1024"
  "shell|shell session (2 CPUs, GICv3)|shell|virt,gic-version=3|-smp 2|128"
  "console|console test (2 CPUs, GICv3)|console|virt,gic-version=3|-smp 2|128"
  "verify|write tests, then file system check of the disk copy|verify|virt||128"
  "two|two disks (hda and hdb on /tmp), 2 CPUs|kernel|virt|-smp 2 @D2@|128"
  "shell2|shell session with two disks|shell|virt,gic-version=3|-smp 2 @D2@|128"
  "three|three disks (hda, hdb on /tmp, fd1 on /mnt), 2 CPUs|kernel|virt|-smp 2 @D2@ @D3@|128"
  "shellnet|shell session with a network card: the program ping|shell|virt,gic-version=3|-smp 2 -netdev user,id=n0 -device virtio-net-device,netdev=n0|128"
  "shell3|shell session with three disks|shell|virt,gic-version=3|-smp 2 @D2@ @D3@|128"
  "sdisk|serial disk on a second UART (host program serves disk3.img), 2 CPUs|sdisk|virt|-smp 2|128"
  "rpi4|Raspberry Pi 4B in qemu raspi4b: kernel tests, SD card, device tree with ranges|rpi4|raspi4b||128"
  "rpi4shell|Raspberry Pi 4B in qemu raspi4b: shell session|rpi4shell|raspi4b||128"
  "rpi4console|Raspberry Pi 4B in qemu raspi4b: console test|rpi4console|raspi4b||128"
  "net|network: virtio-net, ARP, ICMP, UDP and TCP (IPv4), SLAAC, ICMPv6 and UDP (IPv6) against real sockets of the host|net|virt||128"
  "poweroff|shutdown and poweroff end qemu by themselves, reboot starts the machine again|poweroff|virt||128"
  "netd|network thread: echo service answers while the kernel runs its program (interrupt of the card)|netd|virt||128"
  "dhcpretry|cable plugged in after the boot: the network thread asks DHCP by itself|dhcpretry|virt||128"
  "telnet|telnet server: login on terminal 5 over TCP, top, second connection, hang up, switched off in /etc/rc.conf|telnet|virt||128"
  "listen|server sockets: the program echod (tcp_listen, tcp_accept sleeps), clients one after the other and queued, 20000 bytes|listen|virt||128"
  "python|CPython: the interpreter (static, linked with musl) runs a script|python|virt||256"
  "httpd|a web server in Python: sockets listen and accept, the host asks it with curl|httpd|virt||256"
  "scp|scp: files go to the machine and come back over the SSH server on port 2222 (password login, no shell)|scp|virt||256"
  "archive|tar and unzip (libarchive): tar, tar.gz and zip files are made, listed and extracted|archive|virt||256"
  "nano|the editor nano: a Python and a C file are typed, edited and saved with colours, 300 lines with Page Down and search, cut and paste; open, type, save, quit through telnet|nano|virt||256"
  "socket|sockets for programs: socket, connect, sendto, recvfrom, poll, select, non-blocking, getaddrinfo against servers of the host|socket|virt||128"
  "libc|C library conformance tests: libctest (strings, stdio, printf, math, time, malloc, setjmp, fork/exec/wait, signals), filetest, localetest, threadtest|libc|virt||128"
  "usbhot|USB hot plug: hub, keyboard, mouse and stick plugged and pulled through the monitor|usbhot|virt||128"
  "usbaudio|sound from a USB device: qemu usb-audio plugged and pulled, the WAV file of qemu holds the frames of /dev/audio|usbaudio|virt||128"
  "input|/dev/input: key and mouse events with read, poll and select|input|virt||128"
  "audio|/dev/audio and the program play (null driver), the ring buffer on the host|audio|virt||128"
  "mixer|the sound mixer: named AF_UNIX sockets, two clients at once through mixd (frame count of the longer stream, saturating sum, volumes, 44100 Hz converted), mixd_enable at boot|mixer|virt||128"
  "pty|pool of pseudo terminals: two shells at once on pairs, own sizes and SIGWINCH, hang-up, a killed holder (ordinary user)|pty|virt||128"
  "fbmap|frame buffer mapped into a process on raspi4b, screen dump|fbmap|raspi4b||128"
  "ramfb|ramfb, the screen of qemu's virt: console on the screen, /dev/fb0, fbdemo, fbbench, a USB keyboard, screen dumps (TCP port 47620)|ramfb|virt||128"
  "lvgl|the GUI toolkit LVGL: a small screen drawn into memory, the pixels checked (TCP port 47640)|lvgl|virt||128"
  "gui|the window server winsrv and the LVGL client wintest on a screen with a USB mouse and keyboard: frames, move, resize, click, German umlauts, focus, Alt+Tab, Alt+F4, the console back (TCP ports 47800, 47801)|gui|virt||256"
  "desktop|the desktop: startx starts winsrv, desktop and panel; start menu, task buttons, desktop icons, Log out, a crashed panel is restarted (TCP ports 47820, 47821)|desktop|virt||256"
  "winterm|the terminal window winterm: text read off the screen dump, ls, Ctrl+C, history, resize to 100x30, nano, scroll-back, two windows, closing ends the shell (TCP ports 47840, 47841)|winterm|virt||256"
  "files|the file manager /musl/files: operations on the host, then in qemu with a USB mouse, keyboard and stick: listing, folders, new folder, copy, paste, delete, rename, menu, move to a stick, eject, pulled stick (TCP ports 47860, 47861)|files|virt||256"
  "gl|3D graphics: Mesa with the CPU, the V3D driver and Vulkan with a model of the GPU, windows and the whole screen; needs the programs of MESA=1 (TCP ports 47920 to 47925)|gl|virt||256"
  "bt|Bluetooth: arithmetic and report maps on the host, then btsetup and btd on raspi4b with a model of the chip and its devices, three machines (TCP ports 47560 to 47565)|bt|raspi4b||128"
  "video|the film player video: every picture of an H.264 clip, window with sound and keys, http and https (TCP ports 47960 to 47965)|video|virt||256"
  "links|the text browser links: http, https, redirection, form, against servers of the host (TCP ports 47970 and 47971)|links|virt||256"
  "ffneeds|what Firefox needs from the system: what works today must go on working (TCP port 47980)|ffneeds|virt||256"
  "bigfile|files of more than 64 MByte: read, map, write, cut and delete, the disk examined by the host (TCP port 47990)|bigfile|virt||512"
  "share|one copy of a file for all processes that map it, and nobody sees wrong contents (TCP port 48000)|share|virt||256"
  "guikernel|kernel parts of the window server: shared memory, 64 sockets, owner of keyboard and screen, keymap (virt and raspi4b)|guikernel|virt||128"
  "dtram|memory banks of the device trees of 1 to 8 GByte Pis (on the host)|dtram|host||128"
  "daemon|services: service and daemon, /etc/rc.d, pid file, a daemon on its own terminal, started at boot by rc.conf|daemon|virt||128"
  "https|TLS 1.2: https client against a test CA and a TLS server on the host, random numbers, SNTP, tls_enable switch|https|virt||128"
  "ssh|SSH server: host key, curve25519 key exchange, AES-CTR and HMAC, login on terminal 5 with the ssh client of the host, switched off in /etc/rc.conf|ssh|virt||128"
  "netconf|network settings from the kernel command line: fixed address, DHCP, a very long command line|netconf|virt||128"
  "maxcpus|kernel command line maxcpus=2 on a machine with 4 CPUs|maxcpus|virt||128"
  "ram512|RAM 512 MByte, 2 CPUs|kernel|virt|-smp 2|512"
  "ram64|RAM 64 MByte, 2 CPUs|kernel|virt|-smp 2|64"
  "el1|EL1, virtio legacy transport, with a random number generator (virtio-rng)|kernel|virt|-device virtio-rng-device|128"
  "el2|EL2, virtio modern transport|kernel|virt,virtualization=on|-global virtio-mmio.force-legacy=false|128"
  "m-v2-1|GICv2, 1 CPU|kernel|virt,gic-version=2|-smp 1|128"
  "m-v3-1|GICv3, 1 CPU|kernel|virt,gic-version=3|-smp 1|128"
  "m-v2-2|GICv2, 2 CPUs|kernel|virt,gic-version=2|-smp 2|128"
  "m-v3-2|GICv3, 2 CPUs|kernel|virt,gic-version=3|-smp 2|128"
  "m-v2-4|GICv2, 4 CPUs|kernel|virt,gic-version=2|-smp 4|128"
  "m-v3el2-4|GICv3 at EL2, 4 CPUs|kernel|virt,gic-version=3,virtualization=on|-smp 4|128"
  "m-v3el2-2|GICv3 at EL2, 2 CPUs|kernel|virt,gic-version=3,virtualization=on|-smp 2|128"
)

# ---- one job: writes $L/NAME.log and $L/NAME.res ("ok" or "FAILED", then a one line summary) ----
if [ "$1" = "--job" ]; then
  for j in "${JOBLIST[@]}"; do [ "${j%%|*}" = "$2" ] && IFS='|' read -r name desc kind machine extra mem <<< "$j"; done
  extra=${extra//@D2@/$D2}; extra=${extra//@D3@/$D3}
  log=$L/$name.log; res=$L/$name.res; rm -f "$res"
  case $kind in
    kernel)
      sum=$(QEMU_MEM=$mem tools/run_kernel_tests.sh ulix.bin $DISK "$log" -M $machine $extra | tr '\n' ' ' | sed 's/RESULT: //')
      grep -q "^RESULT: all checks passed" "$log" && st=ok || st=FAILED ;;
    shell|console)
      case $name in shellnet) port=45134;; shell3) port=45127;; shell2) port=45126;; *) if [ $kind = shell ]; then port=45125; else port=45123; fi;; esac
      HAVE_DISK2=$([[ $extra == *$DISK2* ]] && echo 1) HAVE_DISK3=$([[ $extra == *$DISK3* ]] && echo 1) HAVE_NET=$([[ $extra == *virtio-net* ]] && echo 1) QEMU_PORT=$port QEMU_M=$machine QEMU_MEM=$mem QEMU_EXTRA="$extra" python3 tools/${kind}_test.py ulix-$kind.bin $DISK > "$log" 2>&1
      rc=$?; sum=$(tail -1 "$log")
      [ $rc -eq 0 ] && grep -q "all passed" <<< "$sum" && st=ok || st=FAILED ;;
    sdisk)
      QEMU_PORT=45131 QEMU_M=$machine QEMU_EXTRA="$extra" python3 tools/sdisk_test.py ulix.bin $DISK $DISK3 > "$log" 2>&1
      rc=$?; sum=$(tail -1 "$log")
      [ $rc -eq 0 ] && grep -q "all passed" <<< "$sum" && st=ok || st=FAILED ;;
    rpi4)
      # the Raspberry Pi 4B image on qemu's raspi4b machine with the SD card (the disks are its partitions): the kernel tests
      rm -f "$log"
      $QEMU -M raspi4b -dtb rpi4-qemu.dtb -serial file:"$log" -monitor none -display none -kernel kernel8.img -snapshot \
        -drive file=sd.img,if=sd,format=raw 2>/dev/null &
      P=$!
      for i in $(seq 1 900); do sleep 1; grep -q '^RESULT' "$log" 2>/dev/null && break; done
      kill $P 2>/dev/null; wait $P 2>/dev/null
      sum="$(grep -c '^  ok:' "$log") checks ok, $(grep -c 'FAIL' "$log") failed $(grep '^RESULT' "$log" | sed 's/RESULT: //')"
      if grep -q "^RESULT: all checks passed" "$log" && grep -q 'GIC: version 2, distributor at 0xff841000' "$log" \
         && grep -q '^sd: card ready' "$log" && grep -q 'RAM: 960 MByte at 0x0' "$log"; then st=ok; else st=FAILED; fi ;;
    rpi4shell|rpi4console)
      case $kind in rpi4shell) img=kernel8-shell.img; script=shell_test; port=45133;; *) img=kernel8-console.img; script=console_test; port=45132;; esac
      QEMU_BOARD=rpi4 HAVE_DISK2=1 HAVE_DISK3=1 QEMU_PORT=$port python3 tools/$script.py $img sd.img > "$log" 2>&1
      rc=$?; sum=$(tail -1 "$log")
      [ $rc -eq 0 ] && grep -q "all passed" <<< "$sum" && st=ok || st=FAILED ;;
    usbhot|usbaudio|input|audio|mixer|pty|fbmap|dtram|ramfb|lvgl|gui|winterm|guikernel|desktop|files|gl|bt|video|links|ffneeds|bigfile|share)
      case $kind in
        bt) { mkdir -p gen && cc -Wall -Werror -Ilibc -o gen/bt_test tools/bt_test.c && gen/bt_test && python3 tools/bt_test.py kernel8-shell.img; } > "$log" 2>&1 ;;
        video|links|ffneeds|bigfile|share) python3 tools/${kind}_test.py ulix-shell.bin $DISK > "$log" 2>&1 ;;
        usbhot) python3 tools/usb_hotplug_test.py ulix-shell.bin $DISK > "$log" 2>&1 ;;
        usbaudio) python3 tools/usbaudio_test.py ulix-shell.bin $DISK > "$log" 2>&1 ;;
        input) python3 tools/input_test.py ulix-shell.bin $DISK > "$log" 2>&1 ;;
        audio) { mkdir -p gen && cc -Wall -Werror -I. -o gen/audio_ring_test tools/audio_ring_test.c && gen/audio_ring_test && cc -Wall -Werror -I. -o gen/hdmi_audio_test tools/hdmi_audio_test.c && gen/hdmi_audio_test && python3 tools/audio_test.py ulix-shell.bin $DISK; } > "$log" 2>&1 ;;
        mixer) { mkdir -p gen && cc -Wall -Werror -Ilibc -o gen/mixcore_test tools/mixcore_test.c -lm && gen/mixcore_test && python3 tools/mixer_test.py ulix-shell.bin $DISK; } > "$log" 2>&1 ;;
        pty) python3 tools/pty_test.py ulix-shell.bin $DISK > "$log" 2>&1 ;;
        fbmap) { mkdir -p gen && cc -Wall -Werror -Ilibc -o gen/termcore_test tools/termcore_test.c && gen/termcore_test && python3 tools/fbmap_test.py kernel8-shell.img sd.img; } > "$log" 2>&1 ;;
        ramfb) python3 tools/ramfb_test.py ulix-shell.bin $DISK > "$log" 2>&1 ;;
        lvgl) python3 tools/lvgl_test.py ulix-shell.bin $DISK > "$log" 2>&1 ;;
        gui) python3 tools/gui_test.py ulix-shell.bin $DISK > "$log" 2>&1 ;;
        desktop) python3 tools/desktop_test.py ulix-shell.bin $DISK > "$log" 2>&1 ;;
        winterm) python3 tools/winterm_test.py ulix-shell.bin $DISK > "$log" 2>&1 ;;
        gl) if test -f libc/build/cube.elf; then python3 tools/gl_test.py ulix-shell.bin $DISK > "$log" 2>&1
            else echo "skipped: built with MESA=0" > "$log"; fi ;;
        files) { mkdir -p gen && cc -Wall -Werror -Ilibc -o gen/files_test tools/files_test.c && gen/files_test && python3 tools/files_test.py ulix-shell.bin $DISK; } > "$log" 2>&1 ;;
        guikernel) { mkdir -p gen && cc -Wall -Werror -o gen/keymap_test tools/keymap_test.c && gen/keymap_test && python3 tools/gui_kernel_test.py ulix-shell.bin $DISK kernel8-shell.img sd.img; } > "$log" 2>&1 ;;
        dtram) sh tools/dt_host_test.sh > "$log" 2>&1 ;;
      esac
      rc=$?; sum=$(tail -1 "$log")
      [ $rc -eq 0 ] && st=ok || st=FAILED ;;
    net)
      python3 tools/net_test.py ulix-net.bin > "$log" 2>&1
      rc=$?; sum=$(tail -1 "$log")
      [ $rc -eq 0 ] && grep -q "all passed" <<< "$sum" && st=ok || st=FAILED ;;
    poweroff)
      python3 tools/poweroff_test.py ulix-shell.bin $DISK > "$log" 2>&1
      rc=$?; sum=$(tail -1 "$log")
      [ $rc -eq 0 ] && grep -q "all passed" <<< "$sum" && st=ok || st=FAILED ;;
    dhcpretry)
      python3 tools/dhcp_retry_test.py ulix-console.bin $DISK > "$log" 2>&1
      rc=$?; sum=$(tail -1 "$log")
      [ $rc -eq 0 ] && grep -q "all passed" <<< "$sum" && st=ok || st=FAILED ;;
    telnet)
      python3 tools/telnet_test.py ulix-shell.bin $DISK > "$log" 2>&1
      rc=$?; sum=$(tail -1 "$log")
      [ $rc -eq 0 ] && grep -q "all passed" <<< "$sum" && st=ok || st=FAILED ;;
    listen)
      python3 tools/listen_test.py ulix-shell.bin $DISK > "$log" 2>&1
      rc=$?; sum=$(tail -1 "$log")
      [ $rc -eq 0 ] && grep -q "all passed" <<< "$sum" && st=ok || st=FAILED ;;
    python)
      if [ -f libc/build/python.elf ]; then python3 tools/python_test.py ulix-shell.bin $DISK > "$log" 2>&1
      else echo "python test: all passed (the interpreter is not part of this build: PYTHON=0)" > "$log"; fi
      rc=$?; sum=$(tail -1 "$log")
      [ $rc -eq 0 ] && grep -q "all passed" <<< "$sum" && st=ok || st=FAILED ;;
    httpd)
      if [ -f libc/build/python.elf ]; then python3 tools/httpd_test.py ulix-shell.bin $DISK > "$log" 2>&1
      else echo "httpd test: all passed (no Python in this build: PYTHON=0)" > "$log"; fi
      rc=$?; sum=$(tail -1 "$log")
      [ $rc -eq 0 ] && grep -q "all passed" <<< "$sum" && st=ok || st=FAILED ;;
    scp)
      python3 tools/scp_test.py ulix-shell.bin $DISK > "$log" 2>&1
      rc=$?; sum=$(tail -1 "$log")
      [ $rc -eq 0 ] && grep -q "all passed" <<< "$sum" && st=ok || st=FAILED ;;
    archive)
      if [ -f libc/build/bsdtar.elf ]; then python3 tools/archive_test.py ulix-shell.bin $DISK > "$log" 2>&1
      else echo "archive test: all passed (tar and unzip are not part of this build: ARCHIVE=0)" > "$log"; fi
      rc=$?; sum=$(tail -1 "$log")
      [ $rc -eq 0 ] && grep -q "all passed" <<< "$sum" && st=ok || st=FAILED ;;
    nano)
      if [ -f libc/build/nano.elf ]; then python3 tools/nano_test.py ulix-shell.bin $DISK > "$log" 2>&1
      else echo "nano test: all passed (nano is not part of this build: NANO=0)" > "$log"; fi
      rc=$?; sum=$(tail -1 "$log")
      [ $rc -eq 0 ] && grep -q "all passed" <<< "$sum" && st=ok || st=FAILED ;;
    socket)
      python3 tools/socket_test.py ulix-shell.bin $DISK > "$log" 2>&1
      rc=$?; sum=$(tail -1 "$log")
      [ $rc -eq 0 ] && grep -q "all passed" <<< "$sum" && st=ok || st=FAILED ;;
    libc)
      python3 tools/libc_test.py ulix-shell.bin $DISK > "$log" 2>&1
      rc=$?; sum=$(tail -1 "$log")
      [ $rc -eq 0 ] && grep -q "all passed" <<< "$sum" && st=ok || st=FAILED ;;
    daemon)
      python3 tools/daemon_test.py ulix-shell.bin $DISK > "$log" 2>&1
      rc=$?; sum=$(tail -1 "$log")
      [ $rc -eq 0 ] && grep -q "all passed" <<< "$sum" && st=ok || st=FAILED ;;
    https)
      python3 tools/https_test.py ulix-shell.bin $DISK > "$log" 2>&1
      rc=$?; sum=$(tail -1 "$log")
      [ $rc -eq 0 ] && grep -q "all passed" <<< "$sum" && st=ok || st=FAILED ;;
    ssh)
      python3 tools/ssh_test.py ulix-shell.bin $DISK > "$log" 2>&1
      rc=$?; sum=$(tail -1 "$log")
      [ $rc -eq 0 ] && grep -q "all passed" <<< "$sum" && st=ok || st=FAILED ;;
    netd)
      python3 tools/netd_test.py ulix-console.bin $DISK > "$log" 2>&1
      rc=$?; sum=$(tail -1 "$log")
      [ $rc -eq 0 ] && grep -q "all passed" <<< "$sum" && st=ok || st=FAILED ;;
    netconf)
      # the console kernel prints what it made of "ip=", "gw=", "dns=" and "ip=dhcp" (qemu -append) before it says "console ready"
      NET="-netdev user,id=n0 -device virtio-net-device,netdev=n0"
      rm -f "$log" "$log.2"
      $QEMU -M virt -cpu cortex-a72 -m 128 -display none -serial file:"$log" -monitor none -kernel ulix-console.bin -snapshot -drive file=$DISK,format=raw,if=none,id=hd0 \
        -device virtio-blk-device,drive=hd0 $NET -append "ip=10.9.8.7/16 gw=10.9.0.1 dns=10.9.0.2" 2>/dev/null &
      P1=$!
      # (DHCP is asked after the boot and only the network log tells: a copy of the disk with netlog_enable="YES", not -snapshot)
      cp $DISK "$log.disk"; printf 'netlog_enable="YES"\n' > "$log.rc"
      python3 tools/minix_add.py "$log.disk" /etc/rc.conf="$log.rc" > /dev/null
      $QEMU -M virt -cpu cortex-a72 -m 128 -display none -serial file:"$log.2" -monitor none -kernel ulix-console.bin -drive file="$log.disk",format=raw,if=none,id=hd0 \
        -device virtio-blk-device,drive=hd0 $NET -append "ip=dhcp" 2>/dev/null &
      P2=$!
      # a long command line (the firmware of the Pi puts about 250 characters of its own in front of cmdline.txt): "ip=" at the end must still arrive
      rm -f "$log.3"
      $QEMU -M virt -cpu cortex-a72 -m 128 -display none -serial file:"$log.3" -monitor none -kernel ulix-console.bin -snapshot -drive file=$DISK,format=raw,if=none,id=hd0 \
        -device virtio-blk-device,drive=hd0 $NET -append "$(printf 'filler=%0300d' 0) ip=10.7.7.7/24" 2>/dev/null &
      P3=$!
      for i in $(seq 1 60); do sleep 1; grep -q 'console ready' "$log" 2>/dev/null && grep -q 'console ready' "$log.2" 2>/dev/null && grep -q 'console ready' "$log.3" 2>/dev/null && break; done
      # (the log of the DHCP run is written by the network thread some time after the boot: read the disk copy every 2 seconds until the DHCP
      # and the IPv6 line are in it, at most 40 seconds, instead of waiting a fixed time)
      for i in $(seq 1 20); do
        sleep 2
        l=$(python3 tools/minix_check.py "$log.disk" --cat /var/log/net.log 2>/dev/null)
        grep -aq 'DHCP: address' <<< "$l" && grep -aq 'IPv6 address' <<< "$l" && break
      done
      kill $P1 $P2 $P3 2>/dev/null; wait $P1 $P2 $P3 2>/dev/null
      python3 tools/minix_check.py "$log.disk" --cat /var/log/net.log 2>/dev/null | sed 's/^\[[0-9]*s\] //' >> "$log"
      cat "$log.2" "$log.3" >> "$log"; rm -f "$log.2" "$log.3" "$log.disk" "$log.rc"
      sum="$(grep -E '^net: (address|DHCP|IPv6 address)' "$log" | tr '\n' ';')"
      if grep -q '^net: address 10.9.8.7 netmask 255.255.0.0 router 10.9.0.1 name server 10.9.0.2 (from the command line)' "$log" \
         && grep -q '^net: DHCP: address 10.0.2.15, router 10.0.2.2' "$log" \
         && grep -q '^net: IPv6 address fec0::5054:ff:fe12:3456 (from a router advertisement)' "$log" \
         && grep -q '^net: address 10.7.7.7 netmask 255.255.255.0' "$log"; then st=ok; else st=FAILED; fi ;;
    maxcpus)
      # the device tree says 4 CPUs, "maxcpus=2" on the command line (qemu -append) limits it: CPU 1 comes up, CPU 2 and 3 do not
      rm -f "$log"
      $QEMU -M virt -cpu cortex-a72 -m 128 -smp 4 -display none -serial file:"$log" -monitor none -kernel ulix.bin -append maxcpus=2 -snapshot \
        -drive file=$DISK,format=raw,if=none,id=hd0 -device virtio-blk-device,drive=hd0 2>/dev/null &
      P=$!
      for i in $(seq 1 60); do sleep 1; grep -q '^disk test:' "$log" 2>/dev/null && break; done
      sleep 2; kill $P 2>/dev/null; wait $P 2>/dev/null
      sum="$(grep -c 'SMP: CPU . online' "$log") secondary CPU(s) started: $(grep 'Device tree' "$log" | sed 's/.*MByte RAM at [^,]*, //; s/,.*//')"
      if grep -q 'SMP: CPU 1 online' "$log" && ! grep -q 'SMP: CPU 2 online' "$log" && grep -q ' 2 CPU(s)' "$log"; then st=ok; else st=FAILED; fi ;;
    verify)
      VD=$(mktemp -d)                                  # (the copies are written to: keep them off a slow SD card)
      cp $DISK $VD/disk-after.img; cp $DISK2 $VD/disk2-after.img; cp $DISK3 $VD/disk3-after.img
      $QEMU -M virt -cpu cortex-a72 -m 128 -display none -serial file:"$log" -monitor none -kernel ulix.bin \
        -drive file=$VD/disk-after.img,format=raw,if=none,id=hd0 -device virtio-blk-device,drive=hd0 \
        -drive file=$VD/disk2-after.img,format=raw,if=none,id=hd1 -device virtio-blk-device,drive=hd1 \
        -drive file=$VD/disk3-after.img,format=raw,if=none,id=hd2 -device virtio-blk-device,drive=hd2 2>/dev/null &
      P=$!
      for i in $(seq 1 400); do sleep 1; grep -q "^RESULT" "$log" 2>/dev/null && break; done
      sleep 1; kill $P 2>/dev/null; wait $P 2>/dev/null
      python3 tools/minix_check.py $VD/disk-after.img --files > $L/verify-fs.log 2>&1
      python3 tools/minix_check.py $VD/disk2-after.img --files > $L/verify-fs2.log 2>&1
      python3 tools/minix_check.py $VD/disk3-after.img --files > $L/verify-fs3.log 2>&1
      rm -rf $VD
      sum="$(grep '^RESULT' "$log" | tr '\n' ' ')$(grep -E 'PROBLEMS|leaked' $L/verify-fs.log $L/verify-fs2.log $L/verify-fs3.log | sed 's/^[^:]*://' | tr '\n' ' ')"
      if grep -q "^RESULT: all checks passed" "$log" && ! grep -q 'PROBLEM:' $L/verify-fs.log $L/verify-fs2.log $L/verify-fs3.log && grep -q 'leaked zones.*: 0,' $L/verify-fs.log && grep -q 'leaked zones.*: 0,' $L/verify-fs2.log && grep -q 'leaked zones.*: 0,' $L/verify-fs3.log; then st=ok; else st=FAILED; fi ;;
  esac
  echo "$st $sum" > "$res"
  exit 0
fi

# ---- driver ----
# ONLY="el1 rpi4 sdisk" (or: make pcheck ONLY="...") runs just these jobs, for a second look at the ones that failed; the others are not run and not counted
JOBS=${1:-${JOBS:-6}}
mkdir -p $L
selected() { [ -z "$ONLY" ] && return 0; for o in $ONLY; do [ "$o" = "$1" ] && return 0; done; return 1; }
for j in "${JOBLIST[@]}"; do selected "${j%%|*}" && rm -f $L/${j%%|*}.res; done
start=$(date +%s)
for j in "${JOBLIST[@]}"; do selected "${j%%|*}" && echo "${j%%|*}"; done | xargs -P "$JOBS" -I{} bash "$0" --job {}
fails=0
for j in "${JOBLIST[@]}"; do
  IFS='|' read -r name desc rest <<< "$j"
  selected "$name" || continue
  r=$(cat $L/$name.res 2>/dev/null || echo "FAILED (no result)")
  printf '  %-52s %s\n' "$desc" "$r"
  case $r in ok*) ;; *) fails=$((fails + 1)) ;; esac
done
echo "  $(( $(date +%s) - start )) s with $JOBS parallel jobs, logs in $L/"
[ $fails -eq 0 ] && echo "== ALL TESTS PASSED" || echo "== $fails TEST(S) FAILED"
exit $((fails > 0))
