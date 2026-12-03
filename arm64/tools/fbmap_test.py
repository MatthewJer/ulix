#!/usr/bin/env python3
"""Maps the frame buffer into a process on the emulated Pi (/musl/fbdemo, chapter "Screen") and looks at a screen dump:
the three colour bars of the program and the white square of its child must be on the screen.

usage (in arm64/): python3 tools/fbmap_test.py kernel8-shell.img sd.img
"""
import os, socket, subprocess, sys, tempfile, time

kernel, sd = sys.argv[1:3]
def free_port ():
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close(); return p
serial, monitor = free_port(), free_port()
qemu = subprocess.Popen(['qemu-system-aarch64', '-M', 'raspi4b', '-dtb', 'rpi4-qemu.dtb', '-display', 'none', '-kernel', kernel, '-snapshot',
    '-drive', 'file=%s,if=sd,format=raw' % sd, '-serial', 'tcp:127.0.0.1:%d,server=on,wait=on' % serial,
    '-monitor', 'tcp:127.0.0.1:%d,server=on,wait=off' % monitor], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
fails, log = 0, b''

def check (ok, what):
    global fails
    print('  %s %s' % ('ok:  ' if ok else 'FAIL:', what)); fails += not ok

def connect (port):
    for _ in range(100):
        try: return socket.create_connection(('127.0.0.1', port))
        except OSError: time.sleep(0.1)
    sys.exit('cannot connect to qemu')

def expect (s, text, what, seconds=90):
    global log
    end = time.time() + seconds
    while text not in log and time.time() < end:
        try: log += s.recv(4096)
        except socket.timeout: pass
    check(text in log, what)

try:
    s = connect(serial); s.settimeout(0.2)
    expect(s, b'$ ', 'a shell prompt', 200)
    log = b''
    for c in b'/musl/fbdemo 8\r': s.send(bytes([c])); time.sleep(0.05)
    expect(s, b'too long mapping refused', 'fbdemo mapped the buffer and drew')
    for l in log.split(b'\n'):
        if b'fbdemo:' in l: print('        ' + l.decode(errors='replace').strip())
    check(b"child's square seen, too long mapping refused" in log, 'fork shares the screen; a mapping past the end is refused')
    dump = os.path.join(tempfile.mkdtemp(), 'screen.ppm')
    m = connect(monitor); time.sleep(0.5); m.send(('screendump %s\n' % dump).encode()); time.sleep(3)
    data = open(dump, 'rb').read()
    magic, w, h, maxval, pixels = data.split(maxsplit=4)
    w, h = int(w), int(h)
    pixels = data[len(data) - w * h * 3:]
    at = lambda x, y: tuple(pixels[3 * (y * w + x):3 * (y * w + x) + 3])
    check(at(w // 6, h // 4) == (255, 0, 0), 'left bar is red: %s' % (at(w // 6, h // 4),))
    check(at(w // 2, h // 4) == (0, 255, 0), 'middle bar is green: %s' % (at(w // 2, h // 4),))
    check(at(5 * w // 6, h // 4) == (0, 0, 255), 'right bar is blue: %s' % (at(5 * w // 6, h // 4),))
    check(at(30, 30) == (255, 255, 255), "the child's square is white: %s" % (at(30, 30),))
    expect(s, b'fbdemo: done', 'the program unmapped the buffer and ended')
    check(b'BUG' not in log and b'xception' not in log, 'no complaint of the kernel')
finally:
    qemu.kill(); qemu.wait()
print('fbmap test: %s' % ('%d FAILED' % fails if fails else 'passed'))
sys.exit(1 if fails else 0)
