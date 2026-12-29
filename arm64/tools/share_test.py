#!/usr/bin/env python3
"""One copy of a file for all processes that map it (chapter "What Firefox Needs", lit/firefox.nw): /musl/sharetest on qemu's virt machine with 256 MByte of RAM.
The files are on a second disk that is empty at first; the root disk is not changed.
usage: share_test.py ulix-shell.bin disk.img"""
import os, re, shutil, socket, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from minix_check import Minix, check

kernel, disk = sys.argv[1:3]
port = int(os.environ.get('QEMU_PORT', 48000))
tmp = tempfile.mkdtemp()
second = os.path.join(tmp, 'second.img')
qemu, out, log = None, '', b''

def wait(expr, seconds):
    global log
    end = time.time() + seconds
    while time.time() < end:
        try: log += serial.recv(4096)
        except socket.timeout: pass
        m = re.search(expr, log)
        if m: text, log = log[:m.end()], log[m.end():]; return text.decode('latin1').replace('\r', '')
    return log.decode('latin1').replace('\r', '') + '\n[no answer after %d s]' % seconds

def type_line(line):
    for c in line.encode() + b'\r': serial.send(bytes([c])); time.sleep(0.03)

try:
    subprocess.run([sys.executable, os.path.join(HERE, 'minix_mkfs.py'), second, '32768'], check=True, stdout=subprocess.DEVNULL)
    qemu = subprocess.Popen(['qemu-system-aarch64', '-M', 'virt', '-cpu', 'cortex-a72', '-m', '256', '-smp', os.environ.get('SMP', '4'), '-display', 'none', '-monitor', 'none', '-kernel', kernel,
        '-drive', 'file=%s,format=raw,if=none,id=hd0,snapshot=on' % disk, '-device', 'virtio-blk-device,drive=hd0', '-drive', 'file=%s,format=raw,if=none,id=hd1' % second,
        '-device', 'virtio-blk-device,drive=hd1', '-device', 'virtio-rng-device', '-serial', 'tcp:127.0.0.1:%d,server=on,wait=on' % port])
    for _ in range(100):
        try: serial = socket.create_connection(('127.0.0.1', port)); break
        except OSError: time.sleep(0.1)
    serial.settimeout(0.2)
    wait(rb'[$#] ', 120)
    type_line('/musl/sharetest /tmp')
    out = wait(rb'sharetest: (all checks passed|FAILED[^\n]*)', 180)
    wait(rb'[$#] ', 20)
    type_line('sync')                                       # the host reads the second disk after this
    out += wait(rb'[$#] ', 60)
    time.sleep(1)
finally:
    if qemu: qemu.kill(); qemu.wait()
problems, leaked, leaked_inodes, _, _ = check(Minix(second))
shutil.rmtree(tmp)
for line in re.findall(r'  (user (?:ok: .*|FAIL:.*)|\d+ (?:more )?processes .*)', out): print('  ' + line.replace('user ', ''))
bad = 'sharetest: all checks passed' not in out or 'KERNEL EXCEPTION' in out or 'BUG' in out or problems or leaked or leaked_inodes
if bad: print(out[-4000:]); print(problems[:3], len(leaked), len(leaked_inodes))
print('share test: ' + ('FAILED' if bad else 'all passed, and the disk is consistent'))
sys.exit(bool(bad))
