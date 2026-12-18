#!/usr/bin/env python3
"""Test of the Wi-Fi driver against the fake chip: usage: wifi_test.py ulix-wifi.bin

Boots the kernel of the Wi-Fi test (no disk, no processes) with "wifi=fake" on its command line. The kernel attaches the driver to the fake chip
(fakechip.c), scans, joins with a wrong and a right key, sends ARP, ping and DHCP frames through the network driver, and prints "ok" and "FAIL" lines and
a last line "RESULT:". This program only starts qemu, shows the output and checks that every line is ok. Set QEMU_M for another machine type."""
import os, subprocess, sys, tempfile, time

kernel = sys.argv[1]
log = os.path.join(tempfile.mkdtemp(), "console.log")
qemu = subprocess.Popen(["qemu-system-aarch64", "-M", os.environ.get("QEMU_M", "virt"), "-cpu", "cortex-a72", "-m", "128", "-display", "none",
    "-monitor", "none", "-serial", "file:" + log, "-kernel", kernel, "-append", "wifi=fake"],
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
text = ""
deadline = time.time() + 120
while time.time() < deadline:
    time.sleep(0.5)
    text = open(log, errors="replace").read() if os.path.exists(log) else ""
    if "RESULT:" in text or qemu.poll() is not None:
        break
qemu.kill()
qemu.wait()
text = open(log, errors="replace").read() if os.path.exists(log) else text
print(text, end="" if text.endswith("\n") else "\n")
checks = text.count("  ok:") + text.count("  FAIL:")
if "RESULT: all checks passed" in text and "FAIL" not in text and checks >= 50:
    print("wifi-test: %d checks passed" % checks)
    sys.exit(0)
print("wifi-test: FAILED (%d checks seen)" % checks)
sys.exit(1)
