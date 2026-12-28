#!/usr/bin/env python3
"""The text browser Links (chapter "A Text Browser: Links", lit/links.nw; issue #106) on qemu's virt machine, with a web server of the host.

usage (in arm64/): python3 tools/links_test.py ulix-shell.bin disk.img        (serial port QEMU_PORT, default 47970, and the next one)
No Internet is needed: the pages, the certificate authority and the servers are made here.
"""
import gzip, http.server, os, re, shutil, socket, ssl, subprocess, sys, tempfile, threading, time

kernel, disk = sys.argv[1:3]
PORT = int(os.environ.get('QEMU_PORT', 47970))
PROMPT = rb'ulix\[\d+\]:[/\w]*[$#] '
STATUS = re.compile(rb'\x1b7\x1b\[25;1H\x1b\[0;97;4[14]m.{80}\x1b\[0m\x1b8', re.S)
tmp = tempfile.mkdtemp(prefix='ulix-links-')
PAGES = {'/': '<title>Front page</title><h1>Ulix</h1><p>A <a href="/second">second page</a>, <a href="/form">a form</a>.<table border=1><tr><td>left<td>right</table>&Uuml;ber &euro;',
         '/second': '<title>Second</title><p>You followed the link.',
         '/form': '<title>Form</title><form action="/answer">Name: <input name="who"> <input type=submit value="Send"></form>'}
asked = []


caret = []

class Machine:
    """one qemu with Ulix, a root session on its serial line, and what the checks have said so far"""
    def __init__(self, name, port):
        self.name, self.fails, self.lines, self.log = name, 0, [], b''
        accel = ['-accel', 'hvf', '-cpu', 'host'] if os.environ.get('QEMU_FAST') == '1' else ['-cpu', 'cortex-a72']
        self.qemu = subprocess.Popen(['qemu-system-aarch64', '-M', 'virt', *accel, '-m', '256', '-display', 'none', '-kernel', kernel, '-snapshot', '-smp', '2',
            '-drive', 'file=%s,format=raw,if=none,id=hd0' % (tmp + '/disk.img'), '-device', 'virtio-blk-device,drive=hd0', '-device', 'virtio-rng-device', '-netdev', 'user,id=n0', '-device', 'virtio-net-device,netdev=n0',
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
            if m and b'^[' in self.log[:m.end()]: caret.append(1)      # the terminal was not in raw mode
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



class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        asked.append(self.path)
        if self.path == '/moved': self.send_response(302); self.send_header('Location', '/second'); self.end_headers(); return
        page = PAGES.get(self.path.split('?')[0], '<p>Nothing here' if '?' not in self.path else '<p>Thank you, form received.')
        body = page.encode()
        self.send_response(200); self.send_header('Content-Type', 'text/html; charset=utf-8')
        if 'gzip' in self.headers.get('Accept-Encoding', ''): body = gzip.compress(body); self.send_header('Content-Encoding', 'gzip')
        self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)
    def log_message(self, *a): pass
class Server(http.server.ThreadingHTTPServer):
    def handle_error(self, *a): pass
def serve(cert=None):
    srv = Server(('127.0.0.1', 0), Handler)
    if cert:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.load_cert_chain(tmp + '/%s.pem' % cert, tmp + '/srv.key')
        srv.socket = ctx.wrap_socket(srv.socket, server_side=True, do_handshake_on_connect=False)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return '10.0.2.2:%d' % srv.server_address[1]


def prepare():
    """a copy of the disk that trusts our own authority"""
    def openssl(*a): subprocess.run(['openssl', *a], cwd=tmp, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    open(tmp + '/cfg', 'w').write('[req]\ndistinguished_name = dn\n[dn]\n[ca]\nbasicConstraints = critical,CA:TRUE\nkeyUsage = keyCertSign,cRLSign\n[srv]\nbasicConstraints = CA:FALSE\nsubjectAltName = IP:10.0.2.2,DNS:10.0.2.2\n')
    openssl('req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-keyout', 'ca.key', '-out', 'ca.pem', '-subj', '/CN=Ulix Test CA', '-days', '30', '-config', 'cfg', '-extensions', 'ca')
    openssl('req', '-newkey', 'rsa:2048', '-nodes', '-keyout', 'srv.key', '-out', 'srv.csr', '-subj', '/CN=10.0.2.2', '-config', 'cfg')
    openssl('x509', '-req', '-in', 'srv.csr', '-CA', 'ca.pem', '-CAkey', 'ca.key', '-CAcreateserial', '-out', 'srv.pem', '-days', '30', '-extfile', 'cfg', '-extensions', 'srv')
    openssl('x509', '-req', '-in', 'srv.csr', '-signkey', 'srv.key', '-out', 'self.pem', '-days', '30', '-extfile', 'cfg', '-extensions', 'srv')
    shutil.copyfile(disk, tmp + '/disk.img')
    subprocess.run([sys.executable, 'tools/minix_add.py', tmp + '/disk.img', '/etc/ssl/cacert.pem=' + tmp + '/ca.pem', '/etc/ssl/cert.pem=' + tmp + '/ca.pem'], check=True, stdout=subprocess.DEVNULL)

prepare()
plain, stranger, tls = serve(), serve('self'), serve('srv')
m = Machine('links', PORT)
try:
    out = m.run('links -dump http://%s/' % plain)
    m.check('second page' in out and re.search(r'left\W+right', out) is not None, 'http, compressed: a page as text, with a table', out)
    out = m.run('links -dump http://%s/moved' % plain); m.check('You followed the link' in out, 'a redirection', out)
    out = m.run('links -dump https://%s/' % tls); m.check('second page' in out, 'https with a known authority', out)
    n = len(asked); out = m.run('links -dump https://%s/' % stranger)
    m.check('second page' not in out and len(asked) == n, 'https with a certificate that nobody has signed: refused', out)
    m.type('links http://%s/' % plain)
    out = m.wait(rb'Front page', 30); m.check('no answer' not in out, 'the browser on the whole terminal, with the title', repr(out)); time.sleep(1)
    m.serial.send(b'\r'); m.check('no answer' not in m.wait(rb'You followed', 20), 'Enter follows the first link'); time.sleep(0.5)
    m.serial.send(b'\x1b[D'); m.check('no answer' not in m.wait(rb'Front page', 20), 'the left arrow goes back'); time.sleep(0.5)
    m.serial.send(b'\x1b[B'); time.sleep(0.5); m.serial.send(b'\r'); m.check('no answer' not in m.wait(rb'Name', 20), 'the second link: a form'); time.sleep(0.5)
    for c in b'Ulix\r\r':      # (the first Enter goes on to the button)
        m.serial.send(bytes([c])); time.sleep(0.1)
    out = m.wait(rb'form received', 20); m.check('/answer?who=Ulix' in asked, 'the form is filled in and sent (%s)' % asked[-1], out); time.sleep(0.5)
    m.check(not caret, 'the terminal gets the escape sequences unchanged all the time')
    m.serial.send(b'q'); time.sleep(0.7); m.serial.send(b'\r')
    m.check('no answer' not in m.wait(PROMPT, 20), 'q ends it, the shell is back')
    m.check(b'EXCEPTION' not in m.log, 'no kernel exception')
finally:
    m.qemu.kill(); shutil.rmtree(tmp)
print('\n'.join(m.lines))
print('links test: %s' % ('all passed' if not m.fails else '%d FAILED' % m.fails))
sys.exit(1 if m.fails else 0)
