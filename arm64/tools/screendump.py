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

# ------------------------------------------------------------------------------------------------------------------ reading text off a screen dump
def load_font ():
    """the Terminus 8x16 glyphs of ASCII: 16 bytes (one per line) -> character"""
    here = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(here, '..', '..', 'third_party', 'terminus', 'ter-u16n.bdf')
    glyphs, cp, rows, inbits = {}, None, [], False
    for line in open(path):
        t = line.split()
        if not t: continue
        if t[0] == 'ENCODING': cp = int(t[1])
        elif t[0] == 'BITMAP': rows, inbits = [], True
        elif t[0] == 'ENDCHAR':
            inbits = False
            if cp is not None and 0x20 <= cp < 0x7f: glyphs[bytes(rows)] = chr(cp)
        elif inbits: rows.append(int(t[0], 16))
    return glyphs

def text_of (d, ox, oy, cols, rows):
    """the characters of the cells (ox, oy = the top left pixel of the grid): a pixel is "set" if it is bright. Cells that are inverse (the cursor) are read as inverse."""
    w, h, px = d
    lines = []
    for r in range(rows):
        out = ''
        for c in range(cols):
            bits = []
            for y in range(16):
                b = 0
                for x in range(8):
                    p = 3 * ((oy + r * 16 + y) * w + ox + c * 8 + x)
                    b = b * 2 + (1 if px[p] + px[p + 1] + px[p + 2] > 300 else 0)
                bits.append(b)
            ch = GLYPHS.get(bytes(bits))
            if ch is None: ch = GLYPHS.get(bytes(255 - b for b in bits), '#') if sum(bits) > 16 * 128 else '?'   # the cursor block: swapped colours
            out += ch
        lines.append(out.rstrip())
    return lines

GLYPHS = load_font()
