#!/usr/bin/env python3
"""The frame buffer of qemu's virt machine (-device ramfb): the kernel finds etc/ramfb in fw_cfg, gives itself a screen and shows the
console on it; /musl/fbdemo draws three bars through /dev/fb0; /musl/fbbench runs; a USB keyboard (qemu-xhci + usb-kbd) types into the
console on the screen. The checks look at screen dumps of qemu (tools/screendump.py); the last dump is kept as PNG when RAMFB_PNG=file.

usage (in arm64/): python3 tools/ramfb_test.py ulix-shell.bin disk.img        (serial port QEMU_PORT, default 47620; the monitor takes the next one)
"""
import os, socket, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import screendump

kernel, disk = sys.argv[1:3]
PORT = int(os.environ.get('QEMU_PORT', 47620))
cmd = ['qemu-system-aarch64', '-M', 'virt,gic-version=3', '-cpu', 'cortex-a72', '-m', '256', '-display', 'none', '-kernel', kernel, '-snapshot',
       '-drive', 'file=%s,format=raw,if=none,id=hd0' % disk, '-device', 'virtio-blk-device,drive=hd0',
       '-device', 'ramfb', '-device', 'qemu-xhci', '-device', 'usb-kbd', '-device', 'usb-mouse',
       '-serial', 'tcp:127.0.0.1:%d,server=on,wait=on' % PORT, '-monitor', 'tcp:127.0.0.1:%d,server=on,wait=off' % (PORT + 1)]
qemu = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
fails, log = 0, b''

def check (ok, what):
    global fails
    print('  %s %s' % ('ok:  ' if ok else 'FAIL:', what)); fails += not ok

def connect (port):
    for _ in range(100):
        try: return socket.create_connection(('127.0.0.1', port))
        except OSError: time.sleep(0.1)
    qemu.kill(); sys.exit('cannot connect to qemu')

def expect (s, text, what, seconds=120):
    global log
    end = time.time() + seconds
    while text not in log and time.time() < end:
        try: log += s.recv(4096)
        except socket.timeout: pass
    check(text in log, what)

def type_line (s, text):
    for c in text.encode() + b'\r': s.send(bytes([c])); time.sleep(0.05)

try:
    s = connect(PORT); s.settimeout(0.2)
    m = connect(PORT + 1)
    expect(s, b'Screen: 1024x768', 'the kernel found ramfb and says so')
    expect(s, b'$ ', 'a shell prompt', 240)
    w, h, px = screendump.dump(m)
    at = lambda x, y: tuple(px[3 * (y * w + x):3 * (y * w + x) + 3])
    check((w, h) == (1024, 768), 'the dump is 1024 x 768: %dx%d' % (w, h))
    lit = sum(1 for i in range(0, 3 * w * 16 * 8 * 4, 3) if px[i:i + 3] != b'\0\0\0')          # the first 4 lines of text: letters of the boot messages
    check(lit > 200, 'the console text is on the screen (%d lit pixels in the first lines)' % lit)
    log = b''
    type_line(s, '/musl/fbdemo 6')
    expect(s, b'too long mapping refused', 'fbdemo mapped /dev/fb0 and drew')
    time.sleep(0.5)
    w, h, px = screendump.dump(m)
    check(at(w // 6, h // 4) == (255, 0, 0), 'left bar is red: %s' % (at(w // 6, h // 4),))
    check(at(w // 2, h // 4) == (0, 255, 0), 'middle bar is green: %s' % (at(w // 2, h // 4),))
    check(at(5 * w // 6, h // 4) == (0, 0, 255), 'right bar is blue: %s' % (at(5 * w // 6, h // 4),))
    check(at(30, 30) == (255, 255, 255), "the child's square is white: %s" % (at(30, 30),))
    if os.environ.get('RAMFB_PNG'): screendump.write_png(os.environ['RAMFB_PNG'], w, h, px)
    expect(s, b'fbdemo: done', 'fbdemo ended')
    log = b''
    type_line(s, '/musl/fbbench 1')
    expect(s, b'fbbench: done', 'fbbench ran to the end', 240)
    for l in log.split(b'\n'):
        if b'fbbench:' in l: print('        ' + l.decode(errors='replace').strip())
    check(b'pixels ok' in log, 'fbbench: the pixels on the screen are the picture')
    log = b''
    for ch in ['e', 'c', 'h', 'o', 'spc', '1', '2', '3', 'ret']:                            # the USB keyboard types "echo 123"
        m.send(('sendkey %s\n' % ch).encode()); time.sleep(0.3)
    expect(s, b'123', 'a key from the USB keyboard reaches the shell', 20)
    check(b'BUG' not in log and b'xception' not in log, 'no complaint of the kernel')
finally:
    qemu.kill(); qemu.wait()
print('ramfb test: %s' % ('%d FAILED' % fails if fails else 'passed'))
sys.exit(1 if fails else 0)
