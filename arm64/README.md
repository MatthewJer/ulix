# Ulix on ARM64

> **Notice: not the work of the original authors.** This port to AArch64 is part of an unofficial fork of Ulix. It was **not
> written by the authors of Ulix** (Hans-Georg Eßer and Felix Freiling), who have nothing to do with it, did not review or
> endorse it and are not responsible for it. The original project is at <https://github.com/hgesser/ulix>. Licence: GNU GPL
> version 3, like the original (see `../LICENSE`).


This directory contains a port of the Ulix kernel (the code in [`../ulix-book.nw`](../ulix-book.nw)) to 64-bit ARM
(AArch64). It runs on the `virt` machine of qemu (`qemu-system-aarch64`), also on Apple-silicon Macs, and boots
the same system as the x86 version: `/init` → `/bin/login` → `/bin/sh`, with the programs of `lib-build/tools`.

**The x86 version is unchanged and still builds** (`make` in the top-level directory). Everything that the port
needed in the book is written so that the x86 code stays as it was: either behind `#if defined(__i386__)`, or
with types and macros that mean the same on both processors. After every change to the book, the x86 object code
was compared function by function with the original, and the x86 kernel was booted in qemu. The only functions
that differed in the last comparison (`../ARM64-PORT.md`, section 18) were the ones in which a bug was fixed (see
[Bugs found in the book](#bugs-found-in-the-book)); that comparison has not been repeated for the later changes (swap, pthreads, the
serial disk), which were written in the same way.

## The sources are a literate program

The source files of the port (`*.c`, `*.h`, `*.S` here and in `user/` and `userland/`) are **generated** from the chapters in
[`lit/`](lit/) (noweb files, one per topic: booting, hardware, memory, processes, console, disks, network, kernel tests, user
programs). `make` runs `tools/tangle.sh` first, which writes the files with `notangle`; they are not tracked by git. Edit
`lit/*.nw`, never the generated files. `make book` weaves the chapters into a book, `lit/build/ulix-arm64.pdf` (needs `tectonic`
or `xelatex`: `brew install tectonic`). A new source file is added to a chapter and to `lit/FILES`.

**Raspberry Pi 4B:** writing the SD card, the firmware, the first login, USB sticks, USB headsets: [`INSTALL-RPI4.md`](INSTALL-RPI4.md).

## Quick start (macOS)

Set-up from a fresh clone (Apple silicon or Intel Mac; `brew` lives in `/opt/homebrew` or `/usr/local`). A plain `git clone` leaves `third_party/` empty:
the foreign code comes as git submodules, and `make` stops at once when one is missing. The first `make` builds CPython, OpenSSL and the other
libraries: some 10 to 20 minutes on Apple silicon, longer on an Intel Mac (not measured there). `make -j` helps. On an Intel Mac qemu has no hardware acceleration and is slower.

```sh
brew install qemu noweb aarch64-elf-gcc aarch64-elf-binutils python@3.12   # python3.12 is for PYTHON=1 (the default when the submodule is there)
git submodule update --init --depth 1 $(git submodule status | awk '{print $2}' | grep -v llvm-project | grep -v bearssl)
arm64/tools/fetch-llvm.sh                       # the C++ library: sparse checkout (150 MByte; a plain submodule update would fetch GBytes)
git submodule update --init third_party/bearssl # no --depth: the BearSSL server refuses single commits
```

Less is possible: `make TLS=0 PYTHON=0 ARCHIVE=0` needs only `third_party/musl` and `fetch-llvm.sh` (no BearSSL, no Python, no `tar`/`unzip`).
If a `git submodule update --depth 1` fails for one entry, fetch that one without `--depth`.

```sh
cd arm64
make                 # kernel images, user programs, disk image (disk.img)
make run-shell       # boots to the shell; Ctrl-A X leaves qemu (with a network card: try  ping 10.0.2.2  or  ifconfig )
make check           # all test suites one after the other (slow)
make pcheck          # the same tests as parallel qemu instances (about 5 minutes)
make kernel8.img     # image for the Raspberry Pi 4B (work in progress, branch rpi4)
make run-rpi4-shell  # ... and the system with login and shell on qemu's raspi4b machine, with an SD card image (sd.img)
```

In the shell: `ls`, `cat`, `cd`, `cp`, `rm`, `mkdir`, `rmdir`, `touch`, `wc`, `grep`, `stat`, `ps`, `df`, `free`, `top`, `ping`, `ping6`, `host`, `ifconfig`, `route`, `dhclient`, `shutdown`, `poweroff`, `reboot`, …
(it is Ulix, so `echo` copies its input until you press Ctrl-C). `>` and `<` redirect. Keys:

| Key | Effect |
|---|---|
| Ctrl-C | ends the foreground program with all its processes (on x86: only one process) |
| Ctrl-T, then 1…9 or 0 | switches to another terminal (x86: Alt-1…0); other terminals buffer their output |
| Ctrl-] | stops the scheduler and opens the kernel shell (x86: Shift-Esc); `help`, `ps`, `queues`, `exit` |

`top` shows the load of every CPU, the memory and the processes (`q` or Ctrl-C ends it).

`nano file.py` is a text editor with colours for Python, C and C++ (also over telnet and ssh): Ctrl-O saves, Ctrl-X ends, Ctrl-W searches, Ctrl-K and Ctrl-U cut and paste, Ctrl-G
helps; the arrow keys, Home, End, Page Up and Page Down work. Ctrl-C is a key of nano there (it shows the position); Ctrl-Q cancels a question. `make NANO=0` leaves it out,
`make nano-test` tests it (chapter "A text editor: nano", section 68 of `../ARM64-PORT.md`).

**Telnet:** a telnet server (the program `telnetd`, started by the boot as the service `telnetd`) listens on port 23. It shows terminal 5 (`tty4`, Ctrl-T 5 on the console): `telnet <address> 23`,
then log in as on the console. One session at a time; when you hang up, the programs of the session end and `login` asks again.
(The password goes over the network unencrypted: private networks only.) The server is switched on and off in `/etc/rc.conf`
(`telnetd_enable="YES"` is the default, `"NO"` switches it off; the file is read at boot; edit it as root with `vi`; the server is a service like the others: `service telnetd status|stop|start`; the same holds for `sshd`). `netlog_enable="YES"` (default `"NO"`) makes the network code write its messages (link, DHCP) to `/var/log/net.log`; the console stays quiet either way.
The address is shown by `ifconfig` (with `status: active` or `no carrier`; the network code writes on the console only during the boot and once when DHCP has given an address, so that nothing is printed into the middle of your typing). The cable may be plugged in after the boot: the network
thread notices the link (every two seconds) and then asks DHCP by itself.

To leave qemu: `poweroff` (or `shutdown now`) in the shell; `reboot` starts the system again. (qemu's own Ctrl-A X works in most terminals.)

Changes to the disk are discarded when qemu ends (`-snapshot`).

## How it works

The port keeps the book as the single source:

* `ulix-arm64.nw` is a small noweb file that **reuses the chunks of the book**. `notangle` produces the
  declarations, global variables and function implementations of the kernel; `tools/port.py` then picks the
  functions and globals listed in `port.manifest` (208 functions and 46 global variables: the Minix file system, the VFS layer,
  threads, scheduler, mutexes, semaphores, system calls, signals, the kernel shell, …). They are compiled
  unchanged into `gen/ulix-port.c`.
* What the book does for the x86 hardware is written again for ARM64 in the `arch_*` and driver files and has the
  same names and data structures. See the table below.
* The user space (`userland/`): `ulixlib`, `init` and the 60 programs of `../lib-build/tools` are compiled for
  AArch64, unchanged.

| x86 (book) | ARM64 (this directory) |
|---|---|
| GDT, IDT, TSS, `int 0x80`, `iret` | `vectors.S` (exception vectors, register frame), `svc #0`, `eret` |
| 8259 PIC, 8253 PIT | `gic.c` (GICv2 and GICv3), `irq.c`: generic timer (100 Hz) per CPU |
| 2-level paging, kernel at `0xC0000000` | `mmu.c`, `start.S`: 4 levels, kernel in the upper half at `0xFFFF000000000000 + physical` |
| fork/exec with kernel stacks inside the address space | `arch_thread.c`: separate kernel stack per thread, copy-on-write `fork`, `exec` with an ELF64 loader (`elf.c`) |
| context switch by swapping ESP/EBP/CR3 | `cpu_switch` (`vectors.S`) and `arch_context_switch` |
| signal delivery on the user stack | `arch_signal_check`, `sigreturn`, trampoline page |
| IDE / floppy | `virtio.c`, `glue.c`: up to three virtio-blk disks (hda, hdb, a stand-in for fd1), interrupt driven like the IDE driver; on the Raspberry Pi `sdcard.c` (SDHCI, polled) with the disks as partitions of the SD card; `minixfs.c`: small read-only reader used by the ELF loader |
| serial disk (`/dev/sdisk`, major 42; second COM port) | `glue.c`: second PL011 with interrupt, same protocol; `tools/serial_disk.py` serves the disk on the host (`make sdisk-test`) |
| VGA text mode, PS/2 keyboard, 10 virtual terminals | PL011 UART (`arch_console.c`); the screens of the terminals are a model of the VGA text screen (`arch_vt.c`) shown on the console with ANSI sequences |
| device detection by BIOS/ports, one CPU | `dt.c`: device tree; `smp.c`: more than one CPU (PSCI or spin table, big kernel lock) |
| swap file, page replacement | `arch_swap.c`: for the 4-level tables, with the access flag as accessed bit |
| CMOS clock | PL031 RTC (`arch_clock.c`) |

The kernel runs with interrupts masked, like the x86 kernel: the queues and tables of the book need no extra
locking. A timer interrupt switches threads when it arrives in user mode or in the idle thread.

## Files

```
ulix-arm64.nw    chunks that reuse the book         glue.c          block I/O, console output, shell replacements
port.manifest    which book functions are used      arch_thread.c   threads, address spaces, fork, exec, syscalls, signals
tools/port.py    selects them                       arch_console.c  UART input, Ctrl-C, kernel shell
start.S          boot, MMU on                       arch_clock.c    clock
vectors.S        exceptions, context switch         irq.c           interrupts, GIC, timer
mmu.c            frames, page tables, COW           virtio.c        block device
elf.c            ELF64 loader                       minixfs.c       Minix reader (for exec)
userland/        user library, init, programs       user/           small test programs (hello, forktest, sigtest, …)
tools/           minix_add.py, minix_check.py (host-side file system tools), disk_expected.py, test drivers,
                 serial_disk.py (the host end of the serial disk), sdisk_test.py, net_test.py (the host end of the network test),
                 make_sdcard.py (SD card image)
*_test.c         kernel test suites
sdcard.c         SD card (Raspberry Pi)             virtionet.c     network card (qemu virt)
genet.c          Ethernet (Raspberry Pi 4)          netdev.c        which network card is there
net.c  tcp.c     Ethernet, ARP, IP, ICMP, UDP, TCP  net.h           what the network layers offer each other
pty.c            pseudo terminal for a server       userland/telnetd.c, sshd.c   the telnet and SSH servers, programs started as services
```

## Tests (`make check`, or `make pcheck` for the parallel version)

* **Kernel tests** (129 checks with one disk, 132 with two, 134 with three; run at EL1 with the legacy virtio transport and at EL2 with
  the modern one, on GICv2 and GICv3, with 1 to 4 CPUs and 64 MByte to 3 GByte of RAM):
  MMU, file system (read and write, up to the double indirect zone), threads (mutexes, semaphores), ELF loader,
  `fork`/`exec`/`waitpid`, copy-on-write (measured by counting free frames), signals, faults in user programs.
* **`make verify`**: the write tests run on a copy of the disk; afterwards `tools/minix_check.py`, an independent
  implementation, checks the file system (tree, bitmaps, link counts, leaked blocks) and the contents of the files.
* **`make console-test`** (34 checks) types into the UART like a person; **`make shell-test`** (93 checks) runs a whole
  session: boot, auto login, the programs of `lib-build/tools`, Ctrl-C, terminal switching, `exit`, login with password.
* **`poweroff_test.py`** (job `poweroff`): `shutdown` and `poweroff` end qemu by themselves, `reboot` starts the kernel again.
* The shell test has a variant with a network card (`make pcheck`, job `shellnet`): the program `ping` in the Ulix shell.
* IPv6 (`ip6.c`): link-local address, Neighbor Discovery, an address and the router from a router advertisement (SLAAC), ICMPv6 echo and UDP; `ifconfig` shows the `inet6` addresses and `ping6 fec0::2` works under qemu's user network (jobs `net` and `shellnet`). TCP over IPv6 is not done; see section 26 of `ARM64-PORT.md`.
* The network is configured like on a BSD: the kernel command line (`ip=dhcp`, `ip=10.0.0.5/24 gw=… dns=…`), and as root (`su`) the
  programs `ifconfig`, `route` and `dhclient`; the tests are the `shellnet` and `netconf` jobs of `make pcheck`.
* `debug=http` on the kernel command line (`cmdline.txt` on the Pi) makes the kernel write a heartbeat and the system calls of the Python web server to the serial console (`ARM64-PORT.md`, section 43); without it nothing is printed.
* Host names: `host example.org` and `ping example.org` ask the name server of `ifconfig` (from DHCP or `dns=`) for an A record (`dns.c`); `make net-test` checks the resolver against a name server on the host and against qemu's forwarder.
* **`make netd-test`**: the network thread. The console kernel with the command line `netecho` has nothing but the thread to answer; Python
  sockets of the host get UDP and TCP echo back (up to 20000 bytes) while the kernel runs its program.
* **`make net-test`**: the network. The kernel (own image `ulix-net.bin`) runs on qemu's user-mode network and a Python program on the
  host talks to it with ordinary sockets: ping of the router, UDP echo, TCP echo of 100 and 20000 bytes, and the kernel as a TCP client
  that loses its first SYN and its first data segment on purpose and must send them again.
* **`make listen-test`** (`tools/listen_test.py`): server sockets for programs. The program `echod` (a service, switched on in `rc.conf` for the test) listens with `tcp_listen`, sleeps in `tcp_accept`, serves clients one after the other, queues a second client, and echoes 20000 bytes. `ptytest` (run in the root shell of `make shell-test`) holds terminal 5 through the pseudo terminal, logs in on it and hangs up.
* **`make telnet-test`** and **`make ssh-test`**: the telnet and SSH servers are programs (`telnetd`, `sshd`, started by the boot as services); the tests log in over the network, run programs, try a second connection, hang up and connect again, and switch the server off in `rc.conf`.
* **`make sdisk-test`**: the kernel tests with a second serial port that `tools/serial_disk.py` serves as a disk (the book's serial
  disk, `/dev/sdisk`); block I/O, the Minix code of the book on it, the buffer cache, two threads reading at the same time, and a
  check of the image on the host afterwards.
* The expected values for sizes and checksums are computed on the host by the independent parser, so the kernel is
  not compared with itself.

## Bugs found in the book

Running the code on a second processor and under a modern compiler showed problems that were already in the x86
version. They are fixed in `../ulix-book.nw` (x86 and ARM64 profit). The last column links to the place in the *original*
`ulix-book.nw` (upstream commit `32535a1`, the state this fork started from); line numbers refer to that file, not to the
current one.

| # | Bug | Where it was in the original |
|---|---|---|
| 1 | `wait_semaphore`/`signal_semaphore` worked on a *copy* of the semaphore, so they never worked. | `kl_semaphore sem = …` in [wait_semaphore](https://github.com/hgesser/ulix/blob/32535a19a1a25bdd2b52e269de52bc1930c73fbb/ulix-book.nw#L18163-L18164) and [signal_semaphore](https://github.com/hgesser/ulix/blob/32535a19a1a25bdd2b52e269de52bc1930c73fbb/ulix-book.nw#L18186-L18187); the same pattern is in the inactive variant at [19413–19426](https://github.com/hgesser/ulix/blob/32535a19a1a25bdd2b52e269de52bc1930c73fbb/ulix-book.nw#L19413-L19426) |
| 2 | `u_open` and `u_chdir` used a `struct stat` that stays uninitialised when the file does not exist: depending on the stack contents `open (..., O_CREAT)` could open the root directory. | `u_open`: [20519–20521](https://github.com/hgesser/ulix/blob/32535a19a1a25bdd2b52e269de52bc1930c73fbb/ulix-book.nw#L20519-L20521) (chunk "handle symlink"); `u_chdir`: [21444–21445](https://github.com/hgesser/ulix/blob/32535a19a1a25bdd2b52e269de52bc1930c73fbb/ulix-book.nw#L21444-L21445) |
| 3 | `mx_open` took a *closed* entry of its inode table for an open file; a new file with the inode number of a deleted one inherited the old size and blocks. | search loop in `mx_open`, [22860–22861](https://github.com/hgesser/ulix/blob/32535a19a1a25bdd2b52e269de52bc1930c73fbb/ulix-book.nw#L22860-L22861) (compares only `ino` and `device`, not `refcount`; `mx_close` starts at [22975](https://github.com/hgesser/ulix/blob/32535a19a1a25bdd2b52e269de52bc1930c73fbb/ulix-book.nw#L22975)) |
| 4 | `mx_rmdir` removed `.` and `..` of the *parent* directory instead of the removed one. | [24016–24022](https://github.com/hgesser/ulix/blob/32535a19a1a25bdd2b52e269de52bc1930c73fbb/ulix-book.nw#L24016-L24022) |
| 5 | `syscall_waitpid` wrote through a null status pointer (`waitpid (pid, 0, 0)`, as `login` does). | [11713](https://github.com/hgesser/ulix/blob/32535a19a1a25bdd2b52e269de52bc1930c73fbb/ulix-book.nw#L11713) (`status = r->ecx`) and [11729](https://github.com/hgesser/ulix/blob/32535a19a1a25bdd2b52e269de52bc1930c73fbb/ulix-book.nw#L11729) (`*status = …`) |
| 6 | `printf` of the user library read its arguments from the stack (x86 calling convention only). | [29393–29399](https://github.com/hgesser/ulix/blob/32535a19a1a25bdd2b52e269de52bc1930c73fbb/ulix-book.nw#L29393-L29399) (`varg = &format`) and `print` at [29356](https://github.com/hgesser/ulix/blob/32535a19a1a25bdd2b52e269de52bc1930c73fbb/ulix-book.nw#L29356) |
| 7 | Several 32-bit assumptions: `memaddress`, `size_t`, `hexdump`, `eax_return` (pointers cut to 32 bits). | [size_t](https://github.com/hgesser/ulix/blob/32535a19a1a25bdd2b52e269de52bc1930c73fbb/ulix-book.nw#L2217) and [memaddress](https://github.com/hgesser/ulix/blob/32535a19a1a25bdd2b52e269de52bc1930c73fbb/ulix-book.nw#L2228) (typedefs), [eax_return](https://github.com/hgesser/ulix/blob/32535a19a1a25bdd2b52e269de52bc1930c73fbb/ulix-book.nw#L9215) (cast to `unsigned int`), [hexdump](https://github.com/hgesser/ulix/blob/32535a19a1a25bdd2b52e269de52bc1930c73fbb/ulix-book.nw#L29851) (`uint` parameters) |
| 8 | `u_kill` with `SIGKILL` did not hand the children of the killed process to process 1 (as `exit` does): they kept a dead parent, and their zombies were never removed (Ctrl-C after `fork2` left them in `ps`). | [27781](https://github.com/hgesser/ulix/blob/32535a19a1a25bdd2b52e269de52bc1930c73fbb/ulix-book.nw#L27781) (`case SIGKILL`) |
| 9 | `mx_reopen` (used by `fork` through `u_reopen`) did not count the copy in `count_open_files`, but `mx_close` counts every entry down. The counter sank towards 0 with every fork and exit; `mx_open` takes the internal inode 0 *without looking* when it is 0 and so overwrote the internal inode of a file that was in use (on the ARM64 port: the swap file, whose writes then destroyed other files). Found when the Python standard library was put on the disk (`ARM64-PORT.md`, section 33). | `mx_reopen`: [https://github.com/hgesser/ulix/blob/32535a19a1a25bdd2b52e269de52bc1930c73fbb/ulix-book.nw#L23021](https://github.com/hgesser/ulix/blob/32535a19a1a25bdd2b52e269de52bc1930c73fbb/ulix-book.nw#L23021) (no `count_open_files++`), the shortcut in `mx_open`: chunk "[[mx_open]]" (`if (count_open_files == 0) { int_ino = 0;`) |
| 10 | `mx_unlink`, `mx_rmdir`, the undo of a failed block reservation and `mx_ftruncate` converted a zone number into a bit of the zone map with the constant `33` (or not at all), which is right only for a file system whose first data zone is 34 (the floppy image of the book). Any other layout, for example a file system with more inodes, freed the wrong zones. New function `mx_zone_bit` takes `s_firstdatazone` from the superblock. | [free this inode](https://github.com/hgesser/ulix/blob/32535a19a1a25bdd2b52e269de52bc1930c73fbb/ulix-book.nw#L23675) (six places), undo of the reservation [23432](https://github.com/hgesser/ulix/blob/32535a19a1a25bdd2b52e269de52bc1930c73fbb/ulix-book.nw#L23432), [23465](https://github.com/hgesser/ulix/blob/32535a19a1a25bdd2b52e269de52bc1930c73fbb/ulix-book.nw#L23465), [23485](https://github.com/hgesser/ulix/blob/32535a19a1a25bdd2b52e269de52bc1930c73fbb/ulix-book.nw#L23485), `mx_ftruncate` [23847](https://github.com/hgesser/ulix/blob/32535a19a1a25bdd2b52e269de52bc1930c73fbb/ulix-book.nw#L23847) |
| 11 | A name of exactly 30 characters: `mx_pathname_to_ino` and `mx_unlink` used `strequal` on the 30 bytes of a directory entry (no terminating 0: it reads on), and `basename`, `mx_write_link` and `mx_unlink` had buffers of 30 characters (no room for the 0). A path component longer than 30 characters overflowed `subpath`. | [mx_pathname_to_ino](https://github.com/hgesser/ulix/blob/32535a19a1a25bdd2b52e269de52bc1930c73fbb/ulix-book.nw#L22746), `basename` [22464](https://github.com/hgesser/ulix/blob/32535a19a1a25bdd2b52e269de52bc1930c73fbb/ulix-book.nw#L22464), `mx_unlink` [23631](https://github.com/hgesser/ulix/blob/32535a19a1a25bdd2b52e269de52bc1930c73fbb/ulix-book.nw#L23631) |
| 12 | `mx_unlink` of a file that is still open freed its blocks and its inode number at once. The next new file got the same number; the internal inode of the open file and the one of the new file then shared it, and the last `mx_close` of the old file wrote the old contents over the new inode (a directory reported as a plain file, found by Python's `multiprocessing`). Now only the name goes while the file is open, and the last `mx_close` frees it (`mx_free_inode`, `mx_find_open_inode`; kernel test "ghost"). Not built for x86. | `mx_unlink` and `mx_close` (new in the chapter on the Minix file system) |
| 13 | `mx_ftruncate` freed the bits of the data zones in the zone map but kept their numbers in the inode and in the indirect blocks, never freed the indirect blocks, skipped the last block of a file whose size is not a multiple of 1024, printed a line per zone, and left the old bytes in the kept part of the last block. When the file grew again, old and new pointers met (writes into zones that the zone map called free). New `mx_free_zone`/`mx_free_zones` (also used by `mx_unlink`, which now frees holes and big files correctly); kernel test "trunc" checks the count of free blocks through the double indirect, single indirect and direct range. Not built for x86. | `mx_ftruncate` and its two missing chunks (the entry in the "not fixed" table below is removed) |

### Bugs of the book that are *not* fixed

Found while porting, present on the x86 as well, left as they are in the book:

| Bug | Where |
|---|---|
| `u_write` returns -1 after writing to STDOUT/STDERR: the `case` has no `return`/`break` and falls into `default`. The output itself works. | [write: standard I/O](https://github.com/hgesser/ulix/blob/32535a19a1a25bdd2b52e269de52bc1930c73fbb/ulix-book.nw#L20713-L20731) |
| `mx_mkdir` does not check whether the directory exists (`u_mkdir` does); a second `mx_mkdir` on an existing path would damage the file system. | [23942](https://github.com/hgesser/ulix/blob/32535a19a1a25bdd2b52e269de52bc1930c73fbb/ulix-book.nw#L23942) |
| `u_kill` sets `used = false` at once, so a following `waitpid` of the parent reports -1. | [27781](https://github.com/hgesser/ulix/blob/32535a19a1a25bdd2b52e269de52bc1930c73fbb/ulix-book.nw#L27781) |

## The file system (extended Minix, issues #141, #142)

The root disk and `/dev/hdb` use **Minix v3** (magic `0x4D5A`, 1 KByte zones): 32-bit inode numbers, 64-byte directory entries with names of
up to 60 characters, directories that grow through indirect zones (no limit of 224 entries). The book's code (`ulix-book.nw`, chunks
`mx_fs`, `mx_dirent_*`, `mx_lookup_in_directory`) and the kernel reader (`minixfs.c`) pick the format from the superblock; Minix v2 with
30-character names still works (the third disk keeps it, `make disk.img ROOT_MKFS_FLAGS=--v2 ROOT_INODES=464` builds an old-format root disk).
Host tools: `tools/minix_mkfs.py IMAGE ZONES [--inodes=N] [--v2]`, `minix_add.py`, `minix_copy.py`, `minix_check.py` know both formats;
`make fs-host-test` (`tools/minix_v3_test.py`) tests them. **Difference to the x86 build of the book:** `struct stat.st_ino` and
`struct dir_entry.inode` are 32 bit now (they were 16 bit), so the layout of both structures changed; the x86 kernel and all x86 programs are built from the same
book, so they stay consistent, but the prebuilt x86 disk image (`bin-build/minixdata.img`) contains old programs and has to be rebuilt
with them. The x86 kernel was not rebuilt or started for this change. Details: `../ARM64-PORT.md`, section 45.

## Principles

Ulix is a teaching system; what the port and the Raspberry Pi work follow from the original authors' idea is written down in
[`PRINCIPLES.md`](PRINCIPLES.md), together with the plan (boot on the Pi, then networking, then telnet).

## Third-party code

* `genet.c` (the Ethernet controller of the Raspberry Pi 4B) is written new for Ulix, but its register names, register layout and the order
  of the setup steps are those of the FreeBSD driver `sys/arm64/broadcom/genet/if_genet.c` and `if_genetreg.h` (BSD-2-Clause, Copyright
  (c) 2020 Michael J Karels, (c) 2016, 2020 Jared McNeill; they derive from NetBSD's `bcmgenet.c`). The licence text and the copyrights are in the
  header of `genet.c`. The FreeBSD files themselves are not part of this repository.
* `sdhci.c`, `sdcard.c` and `sdio.c` (SD card and Wi-Fi bus of the Raspberry Pi 4B) are written new; register names follow FreeBSD `sys/dev/sdhci/sdhci.h` (BSD-2-Clause) and the
  SDIO names OpenBSD `sdmmc_io.c`/`sdmmcreg.h` (ISC); the rules of the older Arasan controller are facts from FreeBSD `sdhci_bcm.c` (BSD-2-Clause) and Linux (facts only, no code). Nothing is copied.
  The Wi-Fi firmware (Cypress/Broadcom, not free) is not part of this repository: `tools/fetch_wifi_firmware.sh` fetches it for the user (`third_party/LICENCE-CHECK-wifi.md`).
  The same holds for the Bluetooth firmware: `tools/fetch_bt_firmware.sh`, `third_party/LICENCE-CHECK-bluetooth.md`. The Bluetooth code (`bt.c`, `libc/btd.c`, `libc/btsetup.c` and their headers, chapter `lit/bluetooth.nw`) is written new from the public specifications.
* **FFmpeg** n8.1.4 (LGPL-3.0-or-later as built here) in the film player `/musl/video`, and **Links** 2.30 (GPL-2.0-or-later) as `/bin/links`: both unmodified, see
  `third_party/LICENCE-CHECK-ffmpeg.md` and `third_party/LICENCE-CHECK-links.md`.
* **musl libc** v1.2.6 (MIT, Copyright (c) 2005-2020 Rich Felker et al.) is the C library of the user space. It is an unmodified submodule in
  `third_party/musl`, built by `arm64/libc/Makefile`; our part is the system call layer (`linux_abi.c`, chapter 10 of the port's book). The rules for
  foreign code and the licence check are in `third_party/README.md` and `third_party/LICENCE-CHECK-musl.md`. Programs linked with musl carry its
  copyright notice with them (`COPYRIGHT` in the submodule).
* **CPython v3.12.7** (PSF License 2.0, which is GPL-compatible) is an unmodified, shallow git submodule in `../third_party/cpython`, configured and built by `libc/Makefile` (`make PYTHON=1`, the default when the submodule is there and a `python3.12` is on the host) as a static program linked with musl; not with `make PYTHON=0`. See `../third_party/LICENCE-CHECK-cpython.md`, the chapter "Python" of the port's book and section 30 of `../ARM64-PORT.md`.
* **BearSSL v0.6** (MIT, Copyright (c) 2016 Thomas Pornin) is an unmodified git submodule in `../third_party/bearssl` (`git submodule update --init`), compiled by
  `userland/Makefile` for the program `https` and into the kernel for the SSH server; not with `make TLS=0`. See `../third_party/README.md`.
* `etc/ssl/cacert.pem`: the list of certificate authorities of Mozilla, as extracted by the curl project (<https://curl.se/ca/cacert.pem>, date in its first lines;
  updated with `tools/update_cacert.sh`). Mozilla Public License 2.0, which allows the combination with GPLv3.

## Not done

* **What has run on a real board:** one Raspberry Pi 4B with 1 GByte of RAM (2026-11-08): boot from the SD card, the serial console, the
  shell and programs of the book (`fork2` with Ctrl-C, `top`), and the network through the Ethernet controller: link detection (also when
  the cable is plugged in after the boot), receiving and sending frames, DHCP from a home router, answering a ping and a telnet login.
  Everything else has only been run on qemu (`-M virt`, GICv2 and GICv3, 1 to 4 CPUs, EL1 and EL2, and `-M raspi4b`): the other Raspberry Pi
  models, more than one CPU on the board (started through the firmware's spin table, section 44 of `ARM64-PORT.md`; only tested in qemu `raspi4b`), the interrupt of the Ethernet controller (the thread polls every 50 ms
  anyway) and the SD card at speeds above the slow default. VirtualBox cannot run this on an ARM host; use qemu.
* On the Raspberry Pi the other three CPUs are started from the firmware's spin table (no PSCI; `maxcpus=N` on the command line limits them), the machine cannot be switched off or restarted
  by software yet (no PSCI; the watchdog registers would do), and the 4 and 8 GByte models are not supported (RAM and peripherals share one
  GByte of the boot tables). The SD card driver has no DMA and no 1.8 V mode.
* The network is small on purpose: for user programs only raw ICMP, TCP client sockets and TCP server sockets (`tcp_listen`, `tcp_accept`; no `socket`/`bind`/`connect` of the Unix kind, no UDP, no `poll`; sections 27 and 30 of `ARM64-PORT.md`), the DHCP lease is not
  renewed, no name resolution, one interface, no fragmentation, no congestion control in TCP. The telnet server (a program, section 30) serves one session, on one terminal, without encryption, and answers none of the client's option requests; the SSH server (a program, too; `make TLS=0` leaves it out) shares that terminal and has the limits listed in section 27 (only the interactive shell, user authentication by `login` on the terminal). TLS is version 1.2 only (BearSSL has no 1.3; SSL 2.0/3.0 are not implemented on purpose).
* IPv6 has no TCP, no duplicate address detection, no lifetimes of prefixes and routers, no DHCPv6, and `ifconfig` and `route` cannot set IPv6 addresses or routes (section 26 of `ARM64-PORT.md`). Not yet tried on the board: the home router must send a router advertisement.
* `/dev/fd0` has no drive behind it (a stand-in for the second floppy, `/dev/fd1`, is the only one).
* Not checked: the x86 build with the compiler that the makefiles name (`gcc-4.4`); all checks used GCC 16 (`i686-elf-gcc`). `ulixlib.c` still
  passes pointers as `uint` to the system call functions; that works because user addresses are below 2 GByte, and changing it would touch the
  x86 build.
* No `pthread_join` (the book has none either); `exit ()` and `exec ()` in threads behave like in the book.
* The book's kernel is single-processor code. More than one CPU is done with one big kernel lock (see `smp.c`): user programs run in
  parallel, the kernel does not.
* The book has one appendix about the port ("The ARM64 Port (an Unofficial Extension)"); `ulix-arm64.nw` and `../ARM64-PORT.md` (a log of
  the work with the reasoning behind each step, translated from German) go into more detail. The whole book (and the book of the port, `make book`) can be typeset with
  `tectonic` (`make pdf-tectonic` in the top-level directory, `tex-build/tectonic.sh`); the original `make pdf` was not run.
