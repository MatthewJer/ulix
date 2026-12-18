#!/usr/bin/env python3
"""Takes a screen dump of a running qemu through its monitor and converts it, without any package besides Python itself.

As a program:  screendump.py MONITOR_PORT OUT.png|OUT.ppm      (MONITOR_PORT: qemu -monitor tcp:127.0.0.1:PORT,server=on,wait=off)
As a module:   from screendump import dump; w, h, pixels = dump(monitor_socket)   pixels: bytes, 3 per pixel (R, G, B), line by line

qemu's monitor command "screendump FILE" writes a PPM (P6) file; write_png turns such pixels into a PNG (zlib is part of Python).
"""
import os, socket, struct, sys, tempfile, time, zlib

def read_ppm (path):
    data = open(path, 'rb').read()
    magic, w, h, maxval, rest = data.split(maxsplit=4)      # (the pixels may start with a byte that looks like white space: use the size)
    w, h = int(w), int(h)
    return w, h, data[len(data) - w * h * 3:]

def write_png (path, w, h, pixels):
    def chunk (kind, body):
        return struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body))
    raw = b''.join(b'\0' + pixels[3 * w * y:3 * w * (y + 1)] for y in range(h))
    open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
                           + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b''))

def write_ppm (path, w, h, pixels):
    open(path, 'wb').write(b'P6\n%d %d\n255\n' % (w, h) + pixels)

def dump (monitor, path=None, wait=15):
    """monitor: a connected socket; returns (w, h, pixels). The monitor answers when the file is complete."""
    path = path or os.path.join(tempfile.mkdtemp(prefix='ulixdump'), 'screen.ppm')
    monitor.settimeout(0.2)
    monitor.send(('screendump %s\n' % path).encode())
    end = time.time() + wait
    while time.time() < end:
        try: monitor.recv(4096)
        except socket.timeout: pass
        if os.path.exists(path) and os.path.getsize(path) > 16:
            time.sleep(0.2)                                # (the monitor prompt comes back after the write; this is enough)
            w, h, px = read_ppm(path)
            if len(px) == w * h * 3: return w, h, px
    raise RuntimeError('no screen dump from qemu (does the machine have a display device, e.g. -device ramfb?)')

if __name__ == '__main__':
    if len(sys.argv) != 3: sys.exit(__doc__)
    s = socket.create_connection(('127.0.0.1', int(sys.argv[1])))
    w, h, px = dump(s)
    (write_png if sys.argv[2].endswith('.png') else write_ppm)(sys.argv[2], w, h, px)
    print('%s: %d x %d' % (sys.argv[2], w, h))
