#!/usr/bin/env python3
"""Files of more than 64 MByte (chapter "What Firefox Needs", lit/firefox.nw): /musl/bigtest on qemu's virt machine.

The root disk is copied into a bigger image with a file of 70 MByte; the second disk (/tmp) is empty at first. The program reads the one and writes on
the other; afterwards the host examines the second disk with its own parser (minix_check.py). All images are in a temporary directory.
usage: bigfile_test.py ulix-shell.bin disk.img"""
import os, re, shutil, socket, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from minix_check import Minix, check

kernel, disk = sys.argv[1:3]
port = int(os.environ.get('QEMU_PORT', 47990))
BLOCKS, BORDER = 70 * 1024, 7 + 256 + 65536
def pattern(first, last): return b''.join(((b + 1) * 0x9E3779B97F4A7C15 % 2**64).to_bytes(8, 'little') * 128 for b in range(first, last))
def tool(name, *args): subprocess.run([sys.executable, os.path.join(HERE, name), *args], check=True, stdout=subprocess.DEVNULL)

fails = 0
def ok(cond, what):
    global fails
    print('  %s %s' % ('ok:  ' if cond else 'FAIL:', what)); fails += not cond

tmp = tempfile.mkdtemp()
root, second, big = (os.path.join(tmp, n) for n in ('root.img', 'second.img', 'big.bin'))
qemu, out = None, ''
try:
    open(big, 'wb').write(pattern(0, BLOCKS))
    tool('minix_mkfs.py', root, '262144', '--inodes=8000')
    tool('minix_copy.py', disk, root)
    tool('minix_add.py', root, '/big.bin=' + big)
    tool('minix_mkfs.py', second, '32768')
    qemu = subprocess.Popen(['qemu-system-aarch64', '-M', 'virt', '-cpu', 'cortex-a72', '-m', '512', '-smp', '2', '-display', 'none', '-monitor', 'none', '-kernel', kernel,
        '-drive', 'file=%s,format=raw,if=none,id=hd0' % root, '-device', 'virtio-blk-device,drive=hd0', '-drive', 'file=%s,format=raw,if=none,id=hd1' % second,
        '-device', 'virtio-blk-device,drive=hd1', '-device', 'virtio-rng-device', '-serial', 'tcp:127.0.0.1:%d,server=on,wait=on' % port])
    for _ in range(100):
        try: serial = socket.create_connection(('127.0.0.1', port)); break
        except OSError: time.sleep(0.1)
    serial.settimeout(0.2)
    log = b''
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
    wait(rb'[$#] ', 120)
    type_line('/musl/bigtest /big.bin %d /tmp' % BLOCKS)
    out = wait(rb'bigtest: (all checks passed|FAILED[^\n]*)', 240)
    wait(rb'[$#] ', 20)
    type_line('sync')                                       # the host reads the images after this
    out += wait(rb'[$#] ', 60)
    time.sleep(1)
finally:
    if qemu: qemu.kill(); qemu.wait()
for line in re.findall(r'user (ok: .*|FAIL:.*)', out): print('  ' + line)
ok('bigtest: all checks passed' in out, 'the program finds no mistake (%d checks)' % out.count('user ok:'))
ok('KERNEL EXCEPTION' not in out, 'no kernel exception')
if out.count('user ok:'):
    for image, name in ((root, 'the root disk'), (second, 'the second disk')):
        fs = Minix(image); problems, leaked, leaked_inodes, _, _ = check(fs)
        ok(not problems and not leaked and not leaked_inodes, 'host: %s is consistent, no zone is lost %s' % (name, (problems[:3], len(leaked), len(leaked_inodes)) if problems or leaked or leaked_inodes else ''))
    n = fs.lookup('/keep.bin')
    ok(n and fs.inode(n)['zones'][9] and fs.read(n)[(BORDER - 1500) * 1024:] == pattern(BORDER - 1500, BORDER + 1500), 'host: the file that Ulix wrote has the right contents')
shutil.rmtree(tmp)
if fails: print(out[-3000:])
print('bigfile test: ' + ('%d FAILED' % fails if fails else 'all passed'))
sys.exit(fails != 0)
