#!/usr/bin/env python3
"""The film player /musl/video (chapter "Playing Video", lit/film.nw; milestone M9) on qemu's virt machine.

usage (in arm64/): python3 tools/video_test.py ulix-shell.bin disk.img [PART...]        (serial port QEMU_PORT, default 47960; each part takes two ports)

tools/testclip.mp4 is ours: 4 s, H.264 and AAC, 320 x 180, 25 pictures a second, one background colour for each second (red, green, blue, yellow), a small moving test picture.
Three parts, each on its own machine, at the same time:
  decode  video -b: the checksum of all pictures is the one that FFmpeg computes on another computer (CHECKSUM below, from the raw pictures of a decoder without our build)
  window  the window server and the mixer run: the film is shown in the right colours at the right time, with sound; pause, jump, large window, q
  net     the same film from a web server of the host: http, https with a certificate that is checked (the right one, and one that nobody has signed)
The speed in qemu says nothing about the Raspberry Pi: that needs the board (video -b).
RAMFB_PNG=prefix keeps the screen dumps as prefix-NAME.png.
"""
import http.server, os, re, shutil, socket, ssl, subprocess, sys, tempfile, threading, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import screendump

kernel, disk = sys.argv[1:3]
PORT = int(os.environ.get('QEMU_PORT', 47960))
PROMPT = rb'ulix\[\d+\]:[/\w]*[$#] '
STATUS = re.compile(rb'\x1b7\x1b\[25;1H\x1b\[0;97;4[14]m.{80}\x1b\[0m\x1b8', re.S)
PICTURES, CHECKSUM = 100, 'df23bc36'
COLOURS = {'red': (0xc0, 0x20, 0x20), 'green': (0x20, 0xa0, 0x20), 'blue': (0x20, 0x20, 0xc0), 'yellow': (0xc0, 0xc0, 0x20)}
tmp = tempfile.mkdtemp(prefix='ulix-video-')


class Machine:
    """one qemu with Ulix, a root session on its serial line, and what the checks have said so far"""
    def __init__(self, name, port, *extra):
        self.name, self.fails, self.lines, self.log = name, 0, [], b''
        accel = ['-accel', 'hvf', '-cpu', 'host'] if os.environ.get('QEMU_FAST') == '1' else ['-cpu', 'cortex-a72']
        self.qemu = subprocess.Popen(['qemu-system-aarch64', '-M', 'virt', *accel, '-m', '256', '-display', 'none', '-kernel', kernel, '-snapshot', '-smp', '4',
            '-drive', 'file=%s,format=raw,if=none,id=hd0' % (tmp + '/disk.img'), '-device', 'virtio-blk-device,drive=hd0', '-device', 'ramfb', '-device', 'virtio-rng-device', *extra,
            '-serial', 'tcp:127.0.0.1:%d,server=on,wait=on' % port, '-monitor', 'tcp:127.0.0.1:%d,server=on,wait=off' % (port + 1)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.serial, self.monitor = self.connect(port), self.connect(port + 1)
        self.wait(PROMPT, 120)
        self.type('su'); self.wait(b'password: ', 20); self.type('xyz'); self.wait(PROMPT, 20)

    def connect(self, port):
        for _ in range(100):
            try: s = socket.create_connection(('127.0.0.1', port)); s.settimeout(0.2); return s
            except OSError: time.sleep(0.1)
        raise RuntimeError('cannot connect to qemu')

    def wait(self, pattern, seconds):
        end = time.time() + seconds
        while time.time() < end:
            try: self.log = STATUS.sub(b'', self.log + self.serial.recv(4096))
            except socket.timeout: pass
            m = re.search(pattern, self.log)
            if m: out, self.log = self.log[:m.end()], self.log[m.end():]; return out.decode('latin1').replace('\r', '')
        out, self.log = self.log, b''
        return out.decode('latin1').replace('\r', '') + '\n[no answer after %d s]' % seconds

    def type(self, line):
        for c in line.encode() + b'\r': self.serial.send(bytes([c])); time.sleep(0.03)
    def run(self, line, seconds=100): self.type(line); return self.wait(PROMPT, seconds)
    def key(self, name): self.monitor.send(b'sendkey %s\n' % name.encode())

    def check(self, ok, what, output=''):
        self.lines.append('  %s %s: %s' % ('ok:  ' if ok else 'FAIL:', self.name, what)); self.fails += not ok
        if not ok and output: self.lines += ['        | ' + l for l in str(output).strip().split('\n')[-25:]]

    def colour(self, name):
        """which second of the film is on the screen: its colour and the number of its pixels"""
        w, h, px = screendump.dump(self.monitor)
        if os.environ.get('RAMFB_PNG'): screendump.write_png('%s-%s.png' % (os.environ['RAMFB_PNG'], name), w, h, px)
        n = dict.fromkeys(COLOURS, 0)
        for y in range(0, h, 4):
            for x in range(0, w, 4):
                i = 3 * (y * w + x)
                for c, rgb in COLOURS.items():
                    if all(abs(a - b) < 14 for a, b in zip(px[i:i + 3], rgb)): n[c] += 16
        best = max(n, key=n.get)
        return (best, n[best]) if n[best] > 10000 else ('none', 0)


def decode(m):
    out = m.run('/musl/video -b /musl/testclip.mp4')
    m.check('h264, 320 x 180, 25.00 pictures' in out, 'H.264 is recognised', out)
    m.check('%d pictures decoded in' % PICTURES in out and 'checksum ' + CHECKSUM in out, 'all %d pictures, bit for bit' % PICTURES, out)
    m.check('%d pictures decoded and converted' % PICTURES in out, 'converted for the screen', out)
    out = m.run('/musl/video /musl/ls')
    m.check('Invalid data' in out, 'a file that is no film: a message', out)
    out = m.run('/musl/video /musl/testclip.mp4', 30)
    r = re.search(r'video: (\d+) pictures shown, (\d+) left out, at (\S+) s, without sound', out)
    m.check(r is not None and int(r[1]) + int(r[2]) == PICTURES and 3.7 < float(r[3]) < 4.3, 'without window server and mixer: the whole screen, silent, to the end', out)


def start_desktop(m):
    m.run('service mixd start')
    m.run('daemon -p /var/run/winsrv.pid /musl/winsrv -l /tmp/winsrv.log')
    time.sleep(2)


def window(m):
    start_desktop(m)
    m.type('/musl/video /musl/testclip.mp4')
    begin, seen = time.time(), []
    while time.time() < begin + 9:
        c, n = m.colour('window')
        if not seen or seen[-1] != c: seen.append(c)
        if len(seen) > 2 and c == 'none': break
    m.check([c for c in seen if c != 'none'] == ['red', 'green', 'blue', 'yellow'], 'the four seconds one after the other: %s' % seen)
    out = m.wait(PROMPT, 20)
    r = re.search(r'video: (\d+) pictures shown, (\d+) left out, at (\S+) s, with sound', out)
    m.check(r is not None and int(r[1]) + int(r[2]) == PICTURES and 3.7 < float(r[3]) < 4.3, 'every picture was shown or left out, the clock agrees, the mixer had the sound', out)
    m.type('/musl/video /musl/testclip.mp4')
    for _ in range(40):
        if m.colour('start')[0] == 'red': break
    m.key('spc'); time.sleep(1.5)
    a = m.colour('pause'); time.sleep(2.5); b = m.colour('pause')
    m.check(a == b and a[0] in ('red', 'green'), 'pause: the picture stands still (%s, %s)' % (a, b))
    m.key('f'); time.sleep(1); m.key('spc'); time.sleep(0.6)
    for _ in range(6):                                  # (on a busy computer the first picture may be half drawn when we look)
        c = m.colour('large')
        if c[1] > 6 * a[1]: break
        time.sleep(0.4)
    m.check(c[1] > 6 * a[1], 'f: a large window, and it goes on (%s)' % (c,))
    m.key('right'); time.sleep(0.5); m.key('left'); time.sleep(0.9)
    c = m.colour('jump')
    m.check(c[0] == 'red', 'jump to the end and back to the beginning (%s)' % (c,))
    m.key('q'); time.sleep(1)
    m.check(m.colour('end')[0] == 'none' and 'pictures shown' in m.wait(PROMPT, 20), 'q ends it')
    out = m.run('/musl/mixctl')
    m.check('mixd: 48000 Hz' in out, 'the mixer still runs', out)


def net(m):
    """the server hands out the film with ranges, as every real one does"""
    film = open('tools/testclip.mp4', 'rb').read()
    asked = []
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            r = re.match(r'bytes=(\d+)-', self.headers.get('Range', ''))
            at = int(r[1]) if r else 0
            asked.append(self.path)
            self.send_response(206 if r else 200); self.send_header('Accept-Ranges', 'bytes'); self.send_header('Content-Type', 'video/mp4')
            if r: self.send_header('Content-Range', 'bytes %d-%d/%d' % (at, len(film) - 1, len(film)))
            self.send_header('Content-Length', str(len(film) - at)); self.end_headers(); self.wfile.write(film[at:])
        def log_message(self, *a): pass
    class Server(http.server.ThreadingHTTPServer):
        def handle_error(self, *a): pass
    def serve(cert=None):
        srv = Server(('127.0.0.1', 0), Handler)
        if cert:
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.load_cert_chain(tmp + '/%s.pem' % cert, tmp + '/srv.key')
            srv.socket = ctx.wrap_socket(srv.socket, server_side=True, do_handshake_on_connect=False)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        return srv.server_address[1]
    plain, stranger, tls = serve(), serve('self'), serve('srv')
    out = m.run('/musl/video -b http://10.0.2.2:%d/film.mp4' % plain)
    m.check('checksum ' + CHECKSUM in out, 'http: all pictures', out)
    n = len(asked)
    out = m.run('/musl/video -b https://10.0.2.2:%d/film.mp4' % stranger)
    m.check('checksum' not in out and 'certificate verify failed' in ' '.join(out.split()) and len(asked) == n, 'https with a certificate that nobody has signed: refused', out)
    out = m.run('/musl/video -b https://10.0.2.2:%d/film.mp4' % tls)
    m.check('checksum ' + CHECKSUM in out, 'https with a known authority: all pictures', out)


PARTS = {'decode': (decode,), 'window': (window, '-device', 'qemu-xhci', '-device', 'usb-kbd'), 'net': (net, '-netdev', 'user,id=n0', '-device', 'virtio-net-device,netdev=n0')}

def prepare():
    """a copy of the disk that trusts our own authority"""
    def openssl(*a): subprocess.run(['openssl', *a], cwd=tmp, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    open(tmp + '/cfg', 'w').write('[req]\ndistinguished_name = dn\n[dn]\n[ca]\nbasicConstraints = critical,CA:TRUE\nkeyUsage = keyCertSign,cRLSign\n[srv]\nbasicConstraints = CA:FALSE\nsubjectAltName = IP:10.0.2.2,DNS:10.0.2.2\n')
    openssl('req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-keyout', 'ca.key', '-out', 'ca.pem', '-subj', '/CN=Ulix Test CA', '-days', '30', '-config', 'cfg', '-extensions', 'ca')
    openssl('req', '-newkey', 'rsa:2048', '-nodes', '-keyout', 'srv.key', '-out', 'srv.csr', '-subj', '/CN=10.0.2.2', '-config', 'cfg')
    openssl('x509', '-req', '-in', 'srv.csr', '-CA', 'ca.pem', '-CAkey', 'ca.key', '-CAcreateserial', '-out', 'srv.pem', '-days', '30', '-extfile', 'cfg', '-extensions', 'srv')
    openssl('x509', '-req', '-in', 'srv.csr', '-signkey', 'srv.key', '-out', 'self.pem', '-days', '30', '-extfile', 'cfg', '-extensions', 'srv')
    shutil.copyfile(disk, tmp + '/disk.img')
    subprocess.run([sys.executable, 'tools/minix_add.py', tmp + '/disk.img', '/etc/ssl/cacert.pem=' + tmp + '/ca.pem'], check=True, stdout=subprocess.DEVNULL)

def part(name, port, results):
    m = None
    try:
        m = Machine(name, port, *PARTS[name][1:]); PARTS[name][0](m)
        m.check(b'EXCEPTION' not in m.log, 'no kernel exception')
        results[name] = (m.fails, m.lines)
    except Exception as x: results[name] = (1, (m.lines if m else []) + ['  FAIL: %s: %r' % (name, x)])
    finally:
        if m: m.qemu.kill()

prepare()
names, results = sys.argv[3:] or list(PARTS), {}
threads = [threading.Thread(target=part, args=(n, PORT + 2 * i, results)) for i, n in enumerate(names)]
for t in threads: t.start()
for t in threads: t.join()
shutil.rmtree(tmp)
for n in names: print('\n'.join(results[n][1]))
fails = sum(results[n][0] for n in names)
print('video test: %s' % ('all passed' if not fails else '%d FAILED' % fails))
sys.exit(1 if fails else 0)
