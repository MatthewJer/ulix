#!/usr/bin/env python3
"""Tests btsetup and btd (chapter "Bluetooth") on qemu's Raspberry Pi 4 with a model of the Bluetooth chip (tools/btmodel.py) on the second serial port, the mini UART.

The test drives a login session on the console as a person would, and plays the devices: it presses keys on the wireless keyboard and looks whether the letters arrive in the
shell. See the section "Tests" of the chapter for the list of what is checked. Three parts, each with its own machine, run at the same time.

usage: bt_test.py KERNEL8.img [classic|le|list]       (QEMU_PORT: the first console, default 47560; the chip is on the next port)
The card image is not changed; a made-up firmware file is put into a temporary copy of the root disk (disk.img).
"""
import os, random, re, shutil, subprocess, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import socket
from btmodel import Chip, Device, KEYBOARD_MAP, MOUSE_MAP

kernel = sys.argv[1]
parts = ['classic', 'le', 'list']
part = sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] in parts else None
PORT = int(os.environ.get('QEMU_PORT', 47560))
PROMPT = r'esser@ulix\[\d+\]:(/[\w/]*)\$ '
ROOT = r'root@ulix\[\d+\]:(/[\w/]*)# '
STATUS = re.compile(rb'\x1b7\x1b\[25;1H\x1b\[0;97;4[14]m.{80}\x1b\[0m\x1b8', re.S)
ANSI = re.compile(r'\x1b\[[0-9;?]*[A-Za-z]')
fails = 0


def check(cond, what):
    global fails
    print('  %s %s' % ('ok:  ' if cond else 'FAIL:', what), flush=True)
    if not cond: fails += 1


def plain(text): return ANSI.sub('', text).replace('\r', '')


class Session:
    def __init__(self): self.start()

    def start(self):
        self.qemu = subprocess.Popen(['qemu-system-aarch64', '-M', 'raspi4b', '-dtb', 'rpi4-qemu.dtb', '-display', 'none', '-monitor', 'none', '-kernel', kernel,
                                      '-drive', 'file=%s,if=sd,format=raw' % card, '-serial', 'tcp:127.0.0.1:%d,server=on,wait=on' % PORT,
                                      '-serial', 'tcp:127.0.0.1:%d,server=on,wait=on' % (PORT + 1)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.sock, self.log, self.carry = None, b'', b''
        for _ in range(100):
            try: self.sock = socket.create_connection(('127.0.0.1', PORT)); break
            except OSError: time.sleep(0.1)
        if not self.sock: self.qemu.kill(); sys.exit('cannot connect to qemu')
        self.sock.settimeout(0.1)

    def reboot(self):
        """qemu's Raspberry Pi has no reset, so Ulix writes everything to the card and stops; then the machine is switched on again with the same card"""
        self.send('reboot\r'); self.expect('cannot start itself again')
        self.qemu.kill(); self.qemu.wait(); self.sock.close()
        self.start(); chip.start()

    def pump(self, seconds):
        end = time.time() + seconds
        while time.time() < end:
            try: data = self.sock.recv(4096)
            except socket.timeout: continue
            data = STATUS.sub(b'', self.carry + data); self.carry = b''
            i = data.rfind(b'\x1b7')
            if i >= 0 and len(data) - i < 110 and b'\x1b8' not in data[i:]: self.carry = data[i:]; data = data[:i]
            self.log += data

    def expect(self, pattern, what=None, timeout=40.0):
        global fails
        start = time.time()
        while time.time() - start < timeout:
            self.pump(0.1)
            m = re.search(pattern.encode(), self.log, re.S)
            if m:
                seen = self.log[:m.end()]; self.log = self.log[m.end():]
                if what: print('  ok:   %s' % what, flush=True)
                return plain(seen.decode('latin1'))
        print('  FAIL: %s -- did not see %r; got: %r' % (what or pattern, pattern, self.log[-400:]), flush=True); fails += 1
        return ''

    def send(self, text):
        for b in text.encode('latin1'): self.sock.send(bytes([b])); self.pump(0.04)

    def run(self, cmd, prompt=ROOT, timeout=60.0):
        self.send(cmd + '\r')
        return self.expect(prompt, None, timeout)


def end_evtest(s, what=None):
    """after Escape; the shell has got the letters, too: throw them away"""
    s.expect(r'evtest: end', what); s.expect(ROOT); s.send('\r'); s.expect(ROOT)


def root(s):
    s.send('su\r'); s.expect('password: '); s.send('xyz\r'); s.expect(ROOT, 'a root shell')


def wait_state(s, pattern, what, tries=15):
    for _ in range(tries):
        out = s.run('/musl/btsetup -i')
        if re.search(pattern, out): check(True, what); return out
        s.pump(1)
    check(False, '%s; last answer: %r' % (what, out)); return out


KEYS = {c: 4 + i for i, c in enumerate('abcdefghijklmnopqrstuvwxyz')}
KEYS.update({' ': 0x2c, '\r': 0x28})

def press(dev, text):
    """type on the wireless keyboard (letters that are at the same place on the German and the US keyboard)"""
    for c in text:
        chip.report(dev, bytes([0, 0, KEYS[c], 0, 0, 0, 0, 0])); s.pump(0.05)
        chip.report(dev, bytes(8)); s.pump(0.05)


def pair(s, dev, wrong=False):
    """btsetup -s; the digits it shows are typed on the device"""
    s.send('/musl/btsetup -s %s\r' % dev.text)
    if dev.digits:
        out = s.expect(r'Type  (\d{6})  on the Bluetooth keyboard', None, 60)
        digits = re.search(r'Type  (\d{6})', out).group(1) if out else '000000'
        with chip.lock: chip.typed = '%06d' % ((int(digits) + 1) % 1000000) if wrong else digits
    return s.expect(ROOT, None, 60)


if not part:                                      # all parts at once, then their output one after the other
    runs = [subprocess.Popen([sys.executable, sys.argv[0], kernel, p], env=dict(os.environ, QEMU_PORT=str(PORT + 2 * i)), stdout=subprocess.PIPE, text=True) for i, p in enumerate(parts)]
    for p, run in zip(parts, runs): print('---- part %s' % p); print(run.communicate()[0], end='')
    sys.exit(any(run.returncode for run in runs))

# ---- the card with a firmware file (random bytes in the form of the real one)
tmp = tempfile.mkdtemp(prefix='ulix-bt-')
rng = random.Random(1)
records = [bytes([0x4c, 0xfc, 4 + n]) + rng.randbytes(4 + n) for n in [rng.randrange(1, 250) for _ in range(60)]] + [b'\x4e\xfc\x04\xff\xff\xff\xff']
firmware = b''.join(records)
open(tmp + '/fw.hcd', 'wb').write(firmware)
shutil.copyfile('disk.img', tmp + '/disk.img')
subprocess.run([sys.executable, 'tools/minix_add.py', tmp + '/disk.img', '--mkdir=/lib', '--mkdir=/lib/firmware', '--mkdir=/lib/firmware/brcm', '/lib/firmware/brcm/BCM4345C0.hcd=' + tmp + '/fw.hcd'],
               check=True, stdout=subprocess.DEVNULL)
card = tmp + '/sd.img'                            # (the test may write to it)
subprocess.run([sys.executable, 'tools/make_sdcard.py', card, tmp + '/disk.img', 'disk2.img', 'disk3.img'], check=True, stdout=subprocess.DEVNULL)

kbd = Device('DC:2C:26:11:22:33', 'keyboard', 'Ulix Keyboard', cod=0x2540, rssi=-48)
old = Device('00:1F:20:AA:BB:CC', 'mouse', 'Old Mouse', cod=0x2580, eir=True, rssi=-60, digits=False)
headset = Device('38:18:4C:00:00:01', 'other', 'Headset', cod=0x240404, eir=True, rssi=-70, digits=False)
travel = Device('C4:11:22:33:44:55', 'mouse', 'Travel Mouse', addr_type=1, appearance=0x3c2, hidmap=MOUSE_MAP, rid=2, rssi=-55, digits=False)
slim = Device('D0:C5:D3:01:02:03', 'keyboard', 'Slim Keys', addr_type=0, appearance=0x3c1, hidmap=KEYBOARD_MAP, rid=1, rssi=-52)
shy = Device('5A:01:02:03:04:05', 'mouse', 'Shy Mouse', addr_type=1, appearance=0x3c2, hidmap=MOUSE_MAP, rid=2, rssi=-80, digits=False)


def part_classic():
    out = s.run('/musl/btsetup -l', PROMPT)
    check('only root may set up Bluetooth' in out, 'a user who is not root may not search')
    out = s.run('/musl/btsetup -i', PROMPT)
    check('0 known devices' in out and re.search(r'chip: [0-9A-F:]{17}', out) is not None, 'but may ask for the state')
    check(chip.loaded and len(chip.records) == len(records), 'the chip got its firmware, all %d records' % len(records))
    s.send('su\r'); s.expect('password: '); s.send('xyz\r'); s.expect(ROOT, 'a root shell')
    out = pair(s, kbd, wrong=True)
    check('Could not pair with Ulix Keyboard: the digits were wrong' in out, 'keyboard, wrong digits')
    out = pair(s, kbd)
    check('Connected to Ulix Keyboard' in out and 'Saved in /etc/bt.conf' in out, 'keyboard, the right digits')
    press(kbd, 'ls\r')
    check(re.search(r'ls\n', s.expect(ROOT, 'the wireless keyboard types a command into the shell')) is not None, 'the letters arrived in order')
    out = pair(s, old); check('Connected to Old Mouse' in out, 'mouse (no digits)')
    s.send('/musl/evtest poll\r'); s.expect(r'ready \(poll\)')
    chip.report(old, bytes([2, 5, 0xfb])); chip.report(old, bytes([0, 0, 0]))
    s.expect(r'move 5 -5.*button 1 down.*button 1 up', 'mouse: right button and a movement by 5, -5')
    chip.report(kbd, bytes([0, 0, 5, 0, 0, 0, 0, 0])); s.expect('key 5 down'); chip.sleep(kbd)
    s.expect(r'key 5 up', 'the keyboard goes away with a key held down: the key is released')
    chip.wake(kbd); s.pump(2)
    chip.report(kbd, bytes([0, 0, 0x29, 0, 0, 0, 0, 0])); chip.report(kbd, bytes(8))
    end_evtest(s, 'the keyboard called, was let in with its key, and types Escape')
    out = s.run('/musl/btsetup -d %s' % old.text); check('disconnected' in out, 'btsetup -d: %r' % out[-200:]); wait_state(s, 'Old Mouse: known', 'the mouse is away')
    chip.wake(old); wait_state(s, 'Old Mouse: connected', 'and calls again')
    chip.sleep(kbd); s.pump(1)
    chip.stranger(kbd.text, bytes([0, 0, 0x1b, 0, 0, 0, 0, 0]))
    s.pump(3); check(b'x' not in s.log, 'somebody with the address of the keyboard, but without its key: nothing is typed')
    wait_state(s, 'Ulix Keyboard: known', 'and he is not connected')
    chip.stranger_dev = None
    n = chip.refused_calls; chip.stranger('66:66:66:66:66:66', bytes([0, 0, 0x1b, 0, 0, 0, 0, 0])); s.pump(1)
    check(chip.refused_calls == n + 1, 'an unknown address is not let in at all')
    chip.stranger_dev = None
    chip.wake(kbd); wait_state(s, 'Ulix Keyboard: connected', 'the real keyboard still can connect')
    kbd.key = None; kbd.pairing_mode = False; chip.sleep(kbd); chip.wake(kbd); s.pump(2)
    out = s.run('/musl/btsetup -i'); check('has forgotten this computer: pair it again' in out, 'a device that lost its key: the state says what to do')


def part_le():
    root(s)
    out = pair(s, slim, wrong=True); check('the digits were wrong' in out, 'keyboard, wrong digits')
    out = pair(s, slim); check('Connected to Slim Keys' in out, 'keyboard, the right digits')
    out = pair(s, travel); check('Connected to Travel Mouse' in out, 'mouse')
    s.send('/musl/evtest poll\r'); s.expect(r'ready \(poll\)')
    chip.report(slim, bytes([2, 0, 4, 0, 0, 0, 0, 0])); chip.report(slim, bytes(8))
    s.expect(r'key 225 down.*key 4 down.*key 225 up.*key 4 up', 'keyboard: Shift and A')
    chip.report(travel, bytes([1, 0xd4, 0x5e, 0xff, 0xff])); chip.report(travel, bytes(5))
    out = s.expect(r'button 0 up', 'mouse: button down and up')
    moves = [tuple(map(int, m)) for m in re.findall(r'move (-?\d+) (-?\d+)', out)]
    check((sum(x for x, _ in moves), sum(y for _, y in moves)) == (-300, -11) and 'wheel -1' in out, 'mouse: a movement by -300, -11 in steps %s, and the wheel' % moves)
    chip.report(slim, bytes([0, 0, 0x29, 0, 0, 0, 0, 0])); chip.report(slim, bytes(8)); end_evtest(s)
    chip.sleep(travel); chip.sleep(slim); s.pump(1)
    out = s.run('/musl/btsetup -i'); check('Travel Mouse: known' in out and 'Slim Keys: known' in out, 'both sleep: %r' % out[-300:])
    chip.wake(slim); s.pump(1.5); press(slim, 'ls\r'); s.expect(r'ls\r.*' + ROOT, 'the keyboard is back and types')
    chip.wake(travel); wait_state(s, 'Travel Mouse: connected', 'the mouse is back, too')
    slim.key = b'x' * 16; slim.pairing_mode = False; chip.sleep(slim); chip.wake(slim); s.pump(2)
    out = s.run('/musl/btsetup -i'); check('has forgotten this computer: pair it again' in out, 'a device that lost its key: the state says what to do')


def part_list():
    root(s)
    out = s.run('/musl/btsetup -l')
    names = re.findall(r'[0-9A-F:]{17}  (.*?) +-\d+ dBm', out)
    check(names == ['Ulix Keyboard', 'Slim Keys', 'Travel Mouse', 'Old Mouse', 'Headset', 'Shy Mouse'], 'six devices, the loudest first, the one without a name is left out: %s' % names)
    check(re.search(r'Headset.*not supported', out) is not None and re.search(r'Ulix Keyboard +-48 dBm +keyboard +new', out) is not None, 'signal, kind and state')
    for d, text in ((headset, 'not a keyboard or mouse'), (shy, 'changes its address')):
        check(text in ' '.join(pair(s, d).split()), '%s is refused with a reason' % d.name.decode())
    pair(s, kbd); pair(s, travel)
    out = s.run('cat /etc/bt.conf').replace('\n', '')
    check(out.count('device addr=') == 2 and kbd.key.hex() in out and travel.key.hex() in out and 'type=random kind=mouse name="Travel Mouse"' in out, 'two lines in /etc/bt.conf with the keys of the devices')
    check(re.search(r'mode:\s+100600', s.run('stat /etc/bt.conf')) is not None, 'mode 0600')
    s.send('/musl/btsetup\r')
    out = s.expect(r'\* = paired', 'the list appears', 60)
    check('Bluetooth setup  6 devices' in out and re.search(r'> +1 \* Ulix Keyboard .*keyboard +connected', out) is not None, 'title, selection, the mark for a paired device')
    s.send(re.search(r' (\d+) \* Travel Mouse', out).group(1)); s.expect(r'\* = paired')
    s.send('f'); s.expect(r'Travel Mouse is forgotten.*Press a key', 'f forgets the mouse')
    s.send(' '); out = s.expect(r'\* = paired', 'searches again', 60)
    s.send(re.search(r' (\d+)   Slim Keys', out).group(1)); s.expect(r'\* = paired'); s.send('\r')
    s.expect(r'Type  \d{6}  on the Bluetooth keyboard', 'Enter pairs the new keyboard: the digits are shown', 60)
    s.send('\x1b'); s.expect(r'Could not pair with Slim Keys: cancelled.*Press a key', 'Esc cancels')
    s.send(' '); out = s.expect(r'\* = paired', 'the list is back', 60)
    s.send(re.search(r' (\d+)   Travel Mouse', out).group(1)); s.expect(r'\* = paired'); s.send('\r')
    s.expect(r'Connected to Travel Mouse.*Press a key', 'Enter pairs the mouse again', 60); s.send(' '); s.expect(ROOT, 'the program ends')
    s.reboot(); chip.loaded = False
    s.expect(PROMPT, 'the shell again', 120); root(s)
    check(chip.loaded, 'reboot: the chip got its firmware again')
    wait_state(s, r'Ulix Keyboard: connected', 'btd has called the classic keyboard')
    out = wait_state(s, r'Travel Mouse: connected', 'and connected the LE mouse')
    check('Slim Keys' not in out, 'the keyboard that was not paired is unknown')
    press(kbd, 'ls\r'); s.expect(r'ls\r.*' + ROOT, 'the keyboard types')
    s.run('service btd stop'); s.pump(1)
    out = s.run('/musl/btsetup -i'); check('the Bluetooth service is not running' in ' '.join(out.split()), 'service btd stop: btsetup says that btd does not run')
    s.run('service btd start'); wait_state(s, r'Ulix Keyboard: connected', 'started again: the keyboard is connected', 25)


chip = Chip(PORT + 1, [kbd, old, headset, travel, slim, shy], firmware)
s = Session()
try:
    s.expect(PROMPT, 'the shell', 120)
    {'classic': part_classic, 'le': part_le, 'list': part_list}[part]()
    s.pump(0.5)
    check(b'EXCEPTION' not in s.log and b'killed' not in s.log, 'no kernel exception')
    check(not chip.errors, 'the model found no mistake in the protocol: %s' % chip.errors)
finally:
    chip.stop = True
    s.qemu.kill()
    shutil.rmtree(tmp)
print('bt test (%s): %s' % (part, 'all passed' if not fails else '%d FAILED' % fails))
sys.exit(1 if fails else 0)
