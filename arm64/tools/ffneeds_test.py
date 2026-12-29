#!/usr/bin/env python3
"""What Firefox needs from the system (chapter "What Firefox Needs", lit/firefox.nw): runs /musl/ffneeds on qemu's virt machine with only 256 MByte of RAM.

What works today must go on working (HAVE); what is missing is printed, and is no failure. When something new works, it belongs into HAVE.
usage: ffneeds_test.py ulix-shell.bin disk.img"""
import os, re, socket, subprocess, sys, time

HAVE = ['reserve 256 MByte of addresses', 'reserve 2 GByte of addresses', 'reserve 8 GByte of addresses', 'give memory back (madvise)', 'both of them together with fork',
        'machine code made at run time', 'catch and repair a memory fault', 'go on elsewhere after a fault', '60 threads at once', 'shared memory without a name (memfd)', 'a view of it that can only read', 'pass a descriptor through a socket',
        'close-on-exec', 'epoll', 'eventfd', '1024 descriptors in a process', 'load a shared library (dlopen)', '/proc/self/maps', '/proc/self/exe', 'random numbers', '600 arguments and variables', 'catch an undefined instruction']
kernel, disk = sys.argv[1:3]
port = int(os.environ.get('QEMU_PORT', 47980))
qemu = subprocess.Popen(['qemu-system-aarch64', '-M', 'virt', '-cpu', 'cortex-a72', '-m', '256', '-smp', '2', '-display', 'none', '-monitor', 'none', '-kernel', kernel, '-snapshot',
    '-drive', 'file=%s,format=raw,if=none,id=hd0' % disk, '-device', 'virtio-blk-device,drive=hd0', '-device', 'virtio-rng-device', '-serial', 'tcp:127.0.0.1:%d,server=on,wait=on' % port])
log = b''

def wait(pattern, seconds):
    global log
    end = time.time() + seconds
    while time.time() < end:
        try: log += serial.recv(4096)
        except socket.timeout: pass
        m = re.search(pattern, log)
        if m: out, log = log[:m.end()], log[m.end():]; return out.decode('latin1').replace('\r', '')
    return log.decode('latin1').replace('\r', '') + '\n[no answer after %d s]' % seconds

def type_line(line):
    for c in line.encode() + b'\r': serial.send(bytes([c])); time.sleep(0.03)

try:
    for _ in range(100):
        try: serial = socket.create_connection(('127.0.0.1', port)); break
        except OSError: time.sleep(0.1)
    serial.settimeout(0.2)
    wait(rb'[$#] ', 120)
    type_line('/musl/ffneeds')
    out = wait(rb'ffneeds: \d+ of \d+', 90)
    type_line('/musl/ipctest')                              # the details: eventfd, epoll, descriptors through sockets, memfd, close-on-exec
    ipc = wait(rb'ipctest: (all checks passed|FAILED)', 60)
finally:
    qemu.kill()
bad = [what for what in HAVE if 'ffneeds: yes ' + what not in out]
for what in HAVE: print('  %s ffneeds: %s' % ('FAIL:' if what in bad else 'ok:  ', what))
print('  %s ipctest: %d checks' % ('ok:  ' if 'ipctest: all checks passed' in ipc else 'FAIL:', ipc.count('user ok:')))
print('  missing for Firefox: ' + ', '.join(re.findall(r'ffneeds: no  (.*)', out)))
if bad or 'KERNEL EXCEPTION' in out + ipc or 'ipctest: all checks passed' not in ipc: print(out[-3000:]); print(ipc[-6000:]); print('ffneeds test: FAILED'); sys.exit(1)
print('ffneeds test: all passed')
