#!/usr/bin/env python3
"""A model of the Bluetooth half of the CYW43455, for tools/bt_test.py: it sits at the other end of the serial port that qemu's Raspberry Pi gives to Bluetooth
(H4 packets on a TCP connection) and has some devices around it. Written from the Bluetooth core specification, independently of libc/btd.c: the pairing is computed
with the AES below, keys are compared, and every step that comes in the wrong order is noted in Chip.errors.

The test drives the devices: chip.typed (the digits that the "person" types on the new keyboard), chip.report (dev, bytes), chip.sleep (dev), chip.wake (dev), chip.stranger ().
"""
import random, socket, struct, threading, time


# ---- AES-128, straight from FIPS 197, working on a 4x4 matrix
def _mul(a, b):
    r = 0
    while b:
        if b & 1: r ^= a
        a = (a << 1) ^ (0x11b if a & 0x80 else 0)
        b >>= 1
    return r

def _box():
    inv = [0] + [next(b for b in range(1, 256) if _mul(a, b) == 1) for a in range(1, 256)]
    return [x ^ (x << 1 | x >> 7) & 255 ^ (x << 2 | x >> 6) & 255 ^ (x << 3 | x >> 5) & 255 ^ (x << 4 | x >> 4) & 255 ^ 0x63 for x in inv]

SBOX = _box()

def aes(key, data):
    w = [list(key[i:i + 4]) for i in range(0, 16, 4)]
    rc = 1
    for i in range(4, 44):
        t = w[i - 1]
        if i % 4 == 0:
            t = [SBOX[x] for x in t[1:] + t[:1]]; t[0] ^= rc; rc = _mul(rc, 2)
        w.append([a ^ b for a, b in zip(w[i - 4], t)])
    s = [[data[4 * c + r] ^ w[c][r] for c in range(4)] for r in range(4)]
    for n in range(1, 11):
        s = [[SBOX[x] for x in row[r:] + row[:r]] for r, row in enumerate(s)]
        if n < 10:
            m = ((2, 3, 1, 1), (1, 2, 3, 1), (1, 1, 2, 3), (3, 1, 1, 2))
            s = [[_mul(m[r][0], s[0][c]) ^ _mul(m[r][1], s[1][c]) ^ _mul(m[r][2], s[2][c]) ^ _mul(m[r][3], s[3][c]) for c in range(4)] for r in range(4)]
        s = [[s[r][c] ^ w[4 * n + c][r] for c in range(4)] for r in range(4)]
    return bytes(s[r][c] for c in range(4) for r in range(4))

def e(k, d): return aes(k[::-1], d[::-1])[::-1]                     # with the order of the air
def xor(a, b): return bytes(x ^ y for x, y in zip(a, b))
def c1(k, r, preq, pres, iat, ia, rat, ra): return e(k, xor(e(k, xor(r, bytes([iat, rat]) + preq + pres)), ra + ia + bytes(4)))
def s1(k, r1, r2): return e(k, r2[:8] + r1[:8])


KEYBOARD_MAP = bytes.fromhex('05010906a1018501050719e029e71500250175019508810295017508810195057501050819012905910295017503910195067508150025650507190029658100c0')
MOUSE_MAP = bytes.fromhex('05010902a10185020901a1000509190129051500250195057501810295017503810105010930093116'
                          '01f826ff07750c95028106093815' '81257f750895018106c0c0')


class Device:
    def __init__(self, addr, kind, name, cod=0, eir=False, addr_type=None, appearance=0, hidmap=b'', rid=1, rssi=-50, digits=True):
        self.addr = bytes.fromhex(addr.replace(':', ''))[::-1]
        self.text, self.kind, self.name, self.cod, self.eir, self.addr_type = addr, kind, name.encode(), cod, eir, addr_type
        self.appearance, self.hidmap, self.rid, self.rssi, self.digits = appearance, hidmap, rid, rssi, digits
        self.awake, self.pairing_mode, self.key, self.ediv, self.rand = True, True, None, None, None
        self.reset()
        self.table = self.attributes() if addr_type is not None else {}

    def reset(self):
        self.handle, self.encrypted, self.boot, self.chans, self.smp, self.notify, self.buf = None, False, False, {}, {}, set(), b''

    def attributes(self):
        """the attribute table: handle -> (type, value)"""
        t, h = {}, 1
        def add(kind, value):
            nonlocal h
            t[h] = (kind, value); h += 1
            return h - 1
        def char(uuid, props, value):
            add(0x2803, struct.pack('<BHH', props, h + 1, uuid)); return add(uuid, value)
        add(0x2800, struct.pack('<H', 0x1800)); char(0x2a00, 2, self.name)
        self.hid = add(0x2800, struct.pack('<H', 0x1812))
        char(0x2a4a, 2, bytes(4)); char(0x2a4e, 6, b'\1')
        char(0x2a4b, 2, self.hidmap)
        self.vendor = char(0x2a4d, 0x12, b''); self.vendor_ccc = add(0x2902, b'\0\0'); add(0x2908, bytes([9, 1]))         # a report that means nothing to Ulix
        self.input = char(0x2a4d, 0x12, b''); add(0x2901, b'x'); add(0x2908, bytes([self.rid, 1])); self.ccc = add(0x2902, b'\0\0')
        char(0x2a4d, 0x0e, b''); add(0x2908, bytes([self.rid, 2]))                                                     # an output report (the lamps)
        self.hid_end = h - 1
        add(0x2800, struct.pack('<H', 0x180f)); char(0x2a19, 2, b'\x64')
        return t


class Chip:
    def __init__(self, port, devices, firmware):
        self.devices, self.firmware = devices, firmware
        self.errors, self.log, self.typed, self.ask = [], [], None, None
        self.lock = threading.RLock()
        self.records, self.loaded, self.addr = [], False, bytes.fromhex('ac1f00c04543')
        self.scan_enable, self.calling, self.accept_list, self.next_handle, self.stranger_dev = 0, None, [], 0x0b, None
        self.sock, self.port, self.stop = None, port, False
        self.refused_calls = 0
        self.start()

    def start(self): threading.Thread(target=self.run, daemon=True).start()       # (again after the machine was switched off)

    # ---- the line
    def run(self):
        while not self.stop:
            try: self.sock = socket.create_connection(('127.0.0.1', self.port)); break
            except OSError: time.sleep(0.1)
        buf = b''
        while not self.stop:
            try: d = self.sock.recv(4096)
            except OSError: return
            if not d: return
            buf += d
            while True:
                n = self.length(buf)
                if n is None or len(buf) < n: break
                p, buf = buf[:n], buf[n:]
                with self.lock:
                    try: self.command(p) if p[0] == 1 else self.data(p)
                    except Exception as x: self.error('the model failed at %s: %r' % (p.hex(), x))

    def length(self, b):
        if not b: return None
        if b[0] == 1: return 4 + b[3] if len(b) >= 4 else None
        if b[0] == 2: return 5 + b[3] + 256 * b[4] if len(b) >= 5 else None
        self.error('no packet kind: %02x' % b[0]); return 1

    def error(self, text): self.errors.append(text); print('  model: ' + text)
    def send(self, b):
        try: self.sock.sendall(b)
        except OSError: pass
    def event(self, code, data): self.send(bytes([4, code, len(data)]) + data)
    def complete(self, op, data=b'\0'): self.event(0x0e, b'\1' + struct.pack('<H', op) + data)
    def status(self, op, st=0): self.event(0x0f, bytes([st, 1]) + struct.pack('<H', op))
    def later(self, seconds, f, *args):
        def go():
            with self.lock: f(*args)
        t = threading.Timer(seconds, go); t.daemon = True; t.start()

    def by_addr(self, a):
        if self.stranger_dev and self.stranger_dev.addr == a and self.stranger_dev.handle is not None: return self.stranger_dev
        return next((d for d in self.devices if d.addr == a), None)
    def by_handle(self, h): return next((d for d in self.devices + [self.stranger_dev] if d and d.handle == h), None)

    # ---- commands
    def command(self, p):
        op, a = p[1] | p[2] << 8, p[4:]
        self.log.append(op)
        if op == 0x0c03:                                              # reset
            for d in self.devices: d.reset()
            self.calling, self.scan_enable = None, 0
            self.complete(op)
        elif op == 0xfc2e: self.records = []; self.complete(op)
        elif op in (0xfc4c, 0xfc4e):
            self.records.append(p[1:]); self.complete(op)
            if op == 0xfc4e:
                self.loaded = b''.join(self.records) == self.firmware
                if not self.loaded: self.error('the firmware has arrived damaged')
        elif op == 0x0c14: self.complete(op, b'\0' + b'BCM4345C0'.ljust(248, b'\0'))
        elif op == 0x1001: self.complete(op, b'\0' + struct.pack('<BHBHH', 9, 1, 9, 15, 0x6119))
        elif op == 0x1009: self.complete(op, b'\0' + self.addr)
        elif op == 0x2018: self.complete(op, b'\0' + random.randbytes(8))
        elif op == 0xfc01: self.addr = a; self.complete(op)
        elif op == 0x0c1a: self.scan_enable = a[0]; self.complete(op)
        elif op in (0x0c01, 0x2001, 0x0c13, 0x0c24, 0x0c56, 0x0c45, 0x0c6d, 0x080f, 0x200b): self.complete(op)
        elif op == 0x200c:
            self.complete(op)
            if a[0]: self.later(0.3, self.advertise)
        elif op == 0x0401: self.status(op); self.later(0.5, self.inquiry)
        elif op == 0x0419:
            d = self.by_addr(a[:6]); self.status(op)
            self.later(0.2, lambda: self.event(7, b'\0' + d.addr + d.name.ljust(248, b'\0')))
        elif op == 0x0405:
            d = self.by_addr(a[:6]); self.status(op)
            if d and d.awake: self.later(0.2, self.connected, d)
            else: self.later(1.0, lambda: self.event(3, b'\4' + struct.pack('<H', 0) + a[:6] + b'\1\0'))         # page timeout
        elif op == 0x0406:
            d = self.by_handle(a[0] | a[1] << 8); self.status(op)
            if d: self.lost(d, 0x16)
        elif op == 0x0409:
            d = self.by_addr(a[:6]) if not self.stranger_dev or self.stranger_dev.addr != a[:6] else self.stranger_dev
            self.status(op); self.connected(d, called=True)
        elif op == 0x040a: self.refused_calls += 1; self.status(op)
        elif 0x040b <= op <= 0x0434: self.classic_security(op, a)
        elif op == 0x2010: self.accept_list = []; self.complete(op)
        elif op == 0x2011: self.accept_list.append((a[0], a[1:7])); self.complete(op)
        elif op == 0x200d:
            if self.calling: self.error('a second LE connection is started'); self.status(op, 0x0c); return
            self.calling = ('list', None) if a[4] else ('one', (a[5], a[6:12]))
            self.status(op); self.later(0.2, self.le_look)
        elif op == 0x200e:
            if not self.calling: self.complete(op, b'\x0c'); return
            self.calling = None; self.complete(op); self.event(0x3e, b'\1\2' + bytes(17))
        elif op == 0x2013: self.status(op)
        elif op == 0x2019: self.le_encryption(op, a)
        else: self.error('unknown command %04x' % op); self.complete(op, b'\1')

    def advertise(self):
        for d in self.devices:
            if d.addr_type is None or not d.awake or d.handle is not None: continue
            ad = b'\2\1\6' + b'\3\3\x12\x18' + b'\3\x19' + struct.pack('<H', d.appearance)
            self.event(0x3e, b'\2\1\0' + bytes([d.addr_type]) + d.addr + bytes([len(ad)]) + ad + struct.pack('b', d.rssi))
            sr = bytes([1 + len(d.name), 9]) + d.name
            self.event(0x3e, b'\2\1\4' + bytes([d.addr_type]) + d.addr + bytes([len(sr)]) + sr + struct.pack('b', d.rssi))
        self.event(0x3e, b'\2\1\3\1' + b'\1\2\3\4\5\xc6' + b'\0' + struct.pack('b', -90))         # somebody without a name: must not be listed

    def inquiry(self):
        for d in self.devices:
            if d.addr_type is not None or not d.awake or d.handle is not None: continue
            cod, clk = struct.pack('<I', d.cod)[:3], b'\x34\x12'
            if d.eir:
                r = bytes([1 + len(d.name), 9]) + d.name
                self.event(0x2f, b'\1' + d.addr + b'\1\0' + cod + clk + struct.pack('b', d.rssi) + r.ljust(240, b'\0'))
            else: self.event(0x22, b'\1' + d.addr + b'\1\0' + cod + clk + struct.pack('b', d.rssi))
        self.event(1, b'\0')

    def connected(self, d, called=False):
        d.reset(); d.handle = self.next_handle; self.next_handle += 1
        if d.addr_type is None: self.event(3, b'\0' + struct.pack('<H', d.handle) + d.addr + b'\1\0')
        else: self.event(0x3e, b'\1\0' + struct.pack('<HBB', d.handle, 0, d.addr_type) + d.addr + struct.pack('<HHHB', 12, 0, 300, 0))
        if called: self.open(d, 0x11)                                 # an impatient keyboard: it does not wait for the encryption

    def lost(self, d, reason):
        h = d.handle; d.reset()
        self.event(5, b'\0' + struct.pack('<HB', h, reason))

    # ---- classic: keys and encryption
    def classic_security(self, op, a):
        if op in (0x0411, 0x0413):
            d = self.by_handle(a[0] | a[1] << 8); self.status(op)
            if op == 0x0411: self.event(0x17, d.addr)
            else:
                if not getattr(d, 'proved', False): self.error('encryption without authentication')
                d.encrypted = True; self.event(8, b'\0' + struct.pack('<HB', d.handle, 1))
            return
        d = self.by_addr(a[:6])
        self.complete(op, b'\0' + a[:6])
        if op == 0x040b:
            d.proved = a[6:22] == d.key
            self.event(6, (b'\0' if d.proved else b'\5') + struct.pack('<H', d.handle))
        elif op == 0x040c:
            if d.pairing_mode: self.event(0x31, d.addr)
            else: self.event(6, b'\6' + struct.pack('<H', d.handle))
        elif op == 0x0434: self.event(0x36, b'\x18' + d.addr); self.event(6, b'\x18' + struct.pack('<H', d.handle))
        elif op == 0x042b:
            self.event(0x32, d.addr + (b'\2\0\3' if d.digits else b'\3\0\2'))
            if d.digits:
                if a[6] != 1 or not a[8] & 1: self.error('a keyboard is paired without digits')
                n = random.randrange(1000000); self.typed = None
                self.event(0x3b, d.addr + struct.pack('<I', n)); self.wait_typed(d, n)
            else: self.event(0x33, d.addr + struct.pack('<I', 424242))
        elif op == 0x042c: self.paired(d, 4)
        elif op == 0x042d: self.event(0x36, b'\5' + d.addr); self.event(6, b'\5' + struct.pack('<H', d.handle))
        else: self.error('unexpected answer %04x' % op)

    def wait_typed(self, d, n, tries=600):
        if d.handle is None: return
        if self.typed is None: self.later(0.1, self.wait_typed, d, n, tries - 1); return
        if self.typed == '%06d' % n: self.paired(d, 5)
        else: self.event(0x36, b'\5' + d.addr); self.event(6, b'\5' + struct.pack('<H', d.handle))

    def paired(self, d, kind):
        d.key = random.randbytes(16); d.proved = True
        self.event(0x36, b'\0' + d.addr); self.event(0x18, d.addr + d.key + bytes([kind])); self.event(6, b'\0' + struct.pack('<H', d.handle))

    # ---- data
    def l2cap(self, d, cid, data):
        """in two pieces, as a small radio packet makes them"""
        p = struct.pack('<HH', len(data), cid) + data
        for i, part in enumerate((p[:6], p[6:])):
            if part: self.send(b'\2' + struct.pack('<HH', d.handle | (0x2000 if i == 0 else 0x1000), len(part)) + part)

    def data(self, p):
        h, n = struct.unpack('<HH', p[1:5]); d = self.by_handle(h & 0xfff)
        self.event(0x13, b'\1' + struct.pack('<HH', h & 0xfff, 1))
        if not d: return
        size, cid = struct.unpack('<HH', p[5:9]); b = p[9:]
        if len(b) != size: self.error('L2CAP length'); return
        if d.addr_type is None:
            if cid == 1: self.signal(d, b)
            else: self.hid_command(d, cid, b)
        elif cid == 4: self.att(d, b)
        elif cid == 6: self.pairing(d, b)
        elif cid == 5:
            if b[0] != 0x13 or b[4:6] != b'\0\0': self.error('LE parameter answer')
        else: self.error('LE channel %d' % cid)

    def open(self, d, psm):
        cid = 0x70 + psm; d.chans[cid] = {'psm': psm, 'remote': None, 'ours': False, 'theirs': False}
        self.l2cap(d, 1, struct.pack('<BBHHH', 2, 7, 4, psm, cid))

    def signal(self, d, b):
        code, ident, n = struct.unpack('<BBH', b[:4]); a = b[4:]
        if code == 2:
            psm, scid = struct.unpack('<HH', a)
            if not d.encrypted: self.error('the computer opens a channel without encryption')
            cid = 0x70 + psm; d.chans[cid] = {'psm': psm, 'remote': scid, 'ours': False, 'theirs': False}
            self.l2cap(d, 1, struct.pack('<BBHHHHH', 3, ident, 8, cid, scid, 0, 0))
            self.l2cap(d, 1, struct.pack('<BBHHH', 10, 9, 2, 2, 0)[:6])                          # "which features do you have?" in between
            self.l2cap(d, 1, struct.pack('<BBHHHBBH', 4, 8, 8, scid, 0, 1, 2, 185))
        elif code == 3:
            dcid, scid, result, st = struct.unpack('<HHHH', a)
            if result == 1: d.pending = True
            elif result == 0:
                if not d.encrypted: self.error('a channel is accepted without encryption')
                d.chans[scid]['remote'] = dcid
                self.l2cap(d, 1, struct.pack('<BBHHH', 4, 8, 4, dcid, 0))
            else: self.error('the computer refuses the channel (%d)' % result)
        elif code == 4:
            c = d.chans[a[0] | a[1] << 8]; c['theirs'] = True
            self.l2cap(d, 1, struct.pack('<BBHHHH', 5, ident, 6, c['remote'], 0, 0)); self.settled(d, c)
        elif code == 5:
            c = d.chans[a[0] | a[1] << 8]; c['ours'] = True; self.settled(d, c)
        elif code != 11: self.error('signal %d' % code)

    def settled(self, d, c):
        if c['ours'] and c['theirs'] and c['psm'] == 0x11 and d.key and getattr(d, 'pending', False): d.pending = False; self.open(d, 0x13)

    def hid_command(self, d, cid, b):
        c = d.chans.get(cid)
        if not c or c['psm'] != 0x11: self.error('data on channel %x' % cid); return
        if b == b'\x70': d.boot = True; self.l2cap(d, c['remote'], b'\0')
        else: self.l2cap(d, c['remote'], b'\3')

    # ---- LE
    def le_look(self):
        if not self.calling: return
        for d in self.devices:
            if d.addr_type is None or not d.awake or d.handle is not None: continue
            who = (d.addr_type, d.addr)
            if who == self.calling[1] or (self.calling[0] == 'list' and who in self.accept_list): self.calling = None; self.connected(d); return

    def pairing(self, d, b):
        s = d.smp
        if b[0] == 1:
            if not d.pairing_mode: self.l2cap(d, 6, b'\5\5'); return
            s['preq'] = b; s['pres'] = bytes([2, 2 if d.digits else 3, 0, 5 if d.digits else 1, 16, 0, 1])
            s['rand'] = random.randbytes(16); self.typed = None
            self.l2cap(d, 6, s['pres'])
            self.l2cap(d, 4, b'\2\x00\x02')                           # "how long may a message be?" in the middle of the pairing
        elif b[0] == 3:
            s['confirm'] = b[1:]
            if d.digits: self.wait_digits(d)
            else: self.confirm(d, bytes(16))
        elif b[0] == 4:
            args = (s['preq'], s['pres'], 0, self.addr, d.addr_type, d.addr)
            if c1(s['tk'], b[1:], *args) != s['confirm']: self.l2cap(d, 6, b'\5\4'); return
            s['stk'] = s1(s['tk'], s['rand'], b[1:]); self.l2cap(d, 6, b'\4' + s['rand'])
        elif b[0] != 5: self.error('SMP %d' % b[0])

    def wait_digits(self, d):
        if d.handle is None: return
        if self.typed is None: self.later(0.1, self.wait_digits, d); return
        self.confirm(d, int(self.typed).to_bytes(16, 'little'))

    def confirm(self, d, tk):
        s = d.smp; s['tk'] = tk
        self.l2cap(d, 6, b'\3' + c1(tk, s['rand'], s['preq'], s['pres'], 0, self.addr, d.addr_type, d.addr))

    def le_encryption(self, op, a):
        d = self.by_handle(a[0] | a[1] << 8); rand, ediv, key = a[2:10], a[10:12], a[12:28]
        self.status(op)
        stk = d.smp.get('stk')
        if rand == bytes(8) and ediv == b'\0\0' and stk:
            good = key == stk
        else: good = d.key is not None and (rand, ediv, key) == (d.rand, d.ediv, d.key)
        if not good: self.event(8, b'\6' + struct.pack('<HB', d.handle, 0)); return
        d.encrypted = True; self.event(8, b'\0' + struct.pack('<HB', d.handle, 1))
        if stk:
            d.key, d.rand, d.ediv = random.randbytes(16), random.randbytes(8), random.randbytes(2)
            self.l2cap(d, 6, b'\6' + d.key); self.l2cap(d, 6, b'\7' + d.ediv + d.rand); d.smp = {}
        self.l2cap(d, 5, struct.pack('<BBHHHHH', 0x12, 3, 8, 6, 12, 20, 300))
        if d.key and not stk: d.notify = getattr(d, 'saved_notify', set())       # a device remembers who has switched its reports on

    def att(self, d, b):
        op = b[0]; t = d.table
        def err(h, why=0x0a): self.l2cap(d, 4, struct.pack('<BBHB', 1, op, h, why))
        if op == 1 or op == 3: return
        if not d.encrypted: err(b[1] | b[2] << 8 if len(b) > 2 else 0, 0x0f); self.error('attributes are read without encryption'); return
        if op == 6:
            lo, hi, kind = struct.unpack('<HHH', b[1:7])
            if kind == 0x2800 and b[7:] == b'\x12\x18' and lo <= d.hid <= hi: self.l2cap(d, 4, b'\7' + struct.pack('<HH', d.hid, d.hid_end))
            else: err(lo)
        elif op == 8:
            lo, hi, kind = struct.unpack('<HHH', b[1:7])
            hits = [(h, t[h][1]) for h in sorted(t) if lo <= h <= hi and t[h][0] == kind][:3]
            if not hits: err(lo); return
            self.l2cap(d, 4, bytes([9, 2 + len(hits[0][1])]) + b''.join(struct.pack('<H', h) + v for h, v in hits))
        elif op == 4:
            lo, hi = struct.unpack('<HH', b[1:5])
            hits = [h for h in sorted(t) if lo <= h <= hi][:5]
            if not hits: err(lo); return
            self.l2cap(d, 4, b'\5\1' + b''.join(struct.pack('<HH', h, t[h][0]) for h in hits))
        elif op in (0x0a, 0x0c):
            h = b[1] | b[2] << 8; off = b[3] | b[4] << 8 if op == 0x0c else 0
            if h not in t: err(h, 1); return
            if off > len(t[h][1]): err(h, 7); return
            self.l2cap(d, 4, bytes([op + 1]) + t[h][1][off:off + 22])
        elif op == 0x12:
            h = b[1] | b[2] << 8
            if h not in (d.ccc, d.vendor_ccc) or b[3:] != b'\1\0': err(h, 3); return
            d.notify.add(h); d.saved_notify = set(d.notify); self.l2cap(d, 4, b'\x13')
        else: err(0, 6)

    # ---- what the test does with the devices
    def report(self, d, data):
        with self.lock:
            if d.handle is None: self.error('%s is not connected' % d.text); return
            if d.addr_type is None:
                if not d.boot: self.error('%s was not told to use the boot protocol' % d.text)
                c = next((c for c in d.chans.values() if c['psm'] == 0x13), None)
                if not c or not c['remote']: self.error('%s has no report channel' % d.text); return
                self.l2cap(d, c['remote'], b'\xa1' + bytes([1 if d.kind == 'keyboard' else 2]) + data)
            else:
                if d.ccc not in d.notify: self.error('%s: the reports are not switched on' % d.text)
                self.l2cap(d, 4, b'\x1b' + struct.pack('<H', d.input) + data)

    def sleep(self, d):
        with self.lock:
            d.awake = False
            if d.handle is not None: self.lost(d, 0x13)

    def wake(self, d):
        with self.lock:
            d.awake = True
            if d.handle is not None: return
            if d.addr_type is not None: self.le_look()
            elif self.scan_enable & 2: self.event(4, d.addr + struct.pack('<I', d.cod)[:3] + b'\1')
            else: self.error('the computer does not listen for calls')

    def stranger(self, addr, key_report):
        """somebody calls with this address, has no key, and sends a key press at once"""
        with self.lock:
            s = self.stranger_dev = Device(addr, 'keyboard', 'Stranger', cod=0x2540); s.key = b'nokeynokeynokey!'; s.pairing_mode = False
            s.handle = None
            self.event(4, s.addr + b'\x40\x25\0' + b'\1')
        time.sleep(1.0)
        with self.lock:
            if s.handle is not None:
                for cid in (0x40, 0x41, 0x42, 0x43, 0x44, 0x45, 0x46, 0x47): self.l2cap(s, cid, b'\xa1\1' + key_report)
