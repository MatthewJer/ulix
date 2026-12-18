#!/usr/bin/env python3
"""The kernel parts of the window server (chapter "Kernel Support for a Window Server", issues #165 to #168):

  1. qemu virt (like input_test.py): named shared memory between two unrelated programs (/musl/shmtest), the table of 64 sockets
     (/musl/gktest socks), and the owner of the keyboard (/musl/gktest keys): no key reaches the terminal, key repeat arrives as an event,
     the layout turns keys into characters, Ctrl+Alt+Backspace kills the owner and the terminal types again.
  2. qemu raspi4b (like fbmap_test.py): the owner of the screen (/musl/gktest screen and kill): the screen is blue while the owner has it,
     and the text console is on the screen again after the owner ended, and after it was killed.

usage (in arm64/): python3 tools/gui_kernel_test.py ulix-shell.bin disk.img kernel8-shell.img sd.img
"""
import os, re, socket, subprocess, sys, tempfile, time

kernel, disk, pi_kernel, sd = sys.argv[1:5]
parts = sys.argv[5] if len(sys.argv) > 5 else 'virt,pi'          # (a fifth argument runs one part: virt or pi)
fails = 0

def check(ok, what):
    global fails
    print('  %s %s' % ('ok:  ' if ok else 'FAIL:', what)); fails += not ok
    return ok

class Qemu:
    """qemu with a serial line and a monitor on unix sockets (no host ports that could collide)."""
    def __init__(self, args):
        self.tmp = tempfile.mkdtemp(prefix='ulix-gk-')
        ser, mon = self.tmp + '/serial', self.tmp + '/monitor'
        self.proc = subprocess.Popen(['qemu-system-aarch64'] + args + ['-display', 'none', '-serial', 'unix:%s,server=on,wait=on' % ser,
            '-monitor', 'unix:%s,server=on,wait=off' % mon], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.ser, self.mon = self.connect(ser), self.connect(mon)
        self.log = b''
    def connect(self, path):
        for _ in range(100):
            s = socket.socket(socket.AF_UNIX)
            try: s.connect(path); s.settimeout(0.1); return s
            except OSError: s.close(); time.sleep(0.1)
        self.proc.kill(); sys.exit('cannot connect to qemu')
    def pump(self, seconds):
        end = time.time() + seconds
        while time.time() < end:
            for s in (self.ser, self.mon):
                try:
                    data = s.recv(65536)
                    if s is self.ser: self.log += data
                except socket.timeout: pass
    def expect(self, pattern, what, timeout=30.0, consume=True):
        end = time.time() + timeout
        while True:
            m = re.search(pattern.encode(), self.log)
            if m:
                if consume: self.log = self.log[m.end():]
                return check(True, what)
            if time.time() > end: break
            self.pump(0.1)
        check(False, '%s -- got %r' % (what, self.log[-500:]))
        return False
    def monitor(self, cmd, wait=0.4): self.mon.send((cmd + '\n').encode()); self.pump(wait)
    def type(self, text):
        for b in text.encode(): self.ser.send(bytes([b])); self.pump(0.03)
    def screen(self):
        path = os.path.join(self.tmp, 'screen.ppm')
        self.monitor('screendump ' + path, 2.5)
        data = open(path, 'rb').read()
        magic, w, h, maxval, rest = data.split(maxsplit=4)
        w, h = int(w), int(h)
        return w, h, data[len(data) - w * h * 3:]
    def kill(self): self.proc.kill(); self.proc.wait()

PROMPT = r'esser@ulix\[\d+\]:/[\w/]*\$ '

if 'virt' in parts:
    # ---------------------------------------------------------------------------------------------------- 1. qemu virt
    print('virt: shared memory, sockets, keyboard')
    q = Qemu(['-M', 'virt', '-cpu', 'cortex-a72', '-m', '256', '-kernel', kernel, '-snapshot', '-drive', 'file=%s,format=raw,if=none,id=hd0' % disk,
              '-device', 'virtio-blk-device,drive=hd0', '-device', 'qemu-xhci', '-device', 'usb-kbd', '-device', 'usb-mouse'])
    try:
        q.expect(PROMPT, 'boot, login and shell', 90)
        q.type('/musl/shmtest\r')
        q.expect(r'shmtest: (all checks passed|FAILED)', 'shmtest ends', 120, consume=False)
        for l in q.log.decode(errors='replace').splitlines():
            if 'FAIL' in l: print('        ' + l.strip())
        check(b'shmtest: all checks passed' in q.log, 'named shared memory: every check of shmtest passed')
        q.expect(PROMPT, 'prompt')
        q.type('/musl/gktest socks\r')
        q.expect(r'gk: socks (all checks passed|FAILED)', 'gktest socks ends', 60, consume=False)
        for l in q.log.decode(errors='replace').splitlines():
            if 'FAIL' in l or ' polls ' in l or 'more sockets' in l: print('        ' + l.strip())
        check(b'gk: socks all checks passed' in q.log, '64 sockets: 41 connections at once, poll, the table ends with EMFILE')
        q.expect(PROMPT, 'prompt')

        # the keyboard of the owner
        q.type('/musl/gktest keys\r')
        q.expect(r'gk: keys ready', 'the program owns the keyboard')
        check(b'FAIL' not in q.log, 'INPUT_GETLAYOUT and the two takes (EBUSY for the second)')
        q.log = b''
        q.monitor('sendkey q'); q.monitor('sendkey j')
        q.expect(r'gk: key 20 down char q\r?\n(?s:.*)gk: key 13 down char j', 'keys q and j arrive as events, with their characters (German layout)')
        q.monitor('sendkey y')
        q.expect(r'gk: key 28 down char z', 'the key Y gives z on the German layout')
        q.monitor('sendkey shift-7')
        q.expect(r'gk: key 36 down char /', 'Shift 7 is a slash (German)')
        q.monitor('sendkey alt_r-q')
        q.expect(r'gk: key 20 down char @', 'AltGr q is @ (German)')
        q.log = b''
        q.monitor('sendkey a 1600', 2.2)
        n = len(re.findall(rb'gk: key 4 repeat char a', q.log))
        check(n >= 10, 'a key held for 1.6 s repeats as events marked "repeat" (%d of them)' % n)
        check(b'gk: key 4 up' in q.log, 'and its release comes after the repeats')
        check(not re.search(rb'qj|zz|aaa', q.log.replace(b'char', b'')), 'none of the keys reached the terminal as text')
        q.monitor('sendkey ctrl-alt-backspace', 1.0)
        q.expect(PROMPT, 'Ctrl+Alt+Backspace killed the owner: the shell is back', 20)
        q.log = b''
        for k in ['l', 's', 'ret']: q.monitor('sendkey ' + k, 0.3)
        q.expect(r'testdir', 'the USB keyboard types into the terminal again ("ls")')
        q.expect(PROMPT, 'prompt')
        # a normal end: Escape; the keys type again as well
        q.type('/musl/gktest keys\r')
        q.expect(r'gk: keys ready', 'second run: the keyboard can be taken again')
        q.monitor('sendkey esc')
        q.expect(r'gk: keys end', 'Escape ends the program')
        q.expect(PROMPT, 'prompt')
        for k in ['l', 's', 'ret']: q.monitor('sendkey ' + k, 0.3)
        q.expect(r'testdir', 'after a normal end the keys type again ("ls")')
        q.expect(PROMPT, 'prompt')
    finally:
        q.kill()


if 'pi' in parts:
    # ---------------------------------------------------------------------------------------------------- 2. qemu raspi4b
    print('raspi4b: the owner of the screen')
    def blue_share(w, h, px):                        # the share of the sample points (every 16th pixel) that are blue
        n = total = 0
        for y in range(0, h, 16):
            for x in range(0, w, 16):
                total += 1
                if px[3 * (y * w + x):3 * (y * w + x) + 3] == b'\x00\x00\xff': n += 1
        return n / total
    def bright(w, h, px):
        n = 0
        for y in range(0, min(h, 400)):
            row = px[3 * y * w:3 * y * w + 3 * min(w, 640)]
            n += sum(1 for i in range(0, len(row), 3) if row[i] > 180 and row[i + 1] > 180)
        return n

    q = Qemu(['-M', 'raspi4b', '-dtb', 'rpi4-qemu.dtb', '-kernel', pi_kernel, '-snapshot', '-drive', 'file=%s,if=sd,format=raw' % sd])
    try:
        q.expect(PROMPT, 'a shell prompt', 240)
        q.pump(1)
        q.type('/musl/ls /tmp\r')
        q.expect(r'swap', 'ls')
        q.expect(PROMPT, 'prompt')
        q.type('/musl/gktest screen 8\r')
        q.expect(r'gk: screen is blue', 'the program owns the screen and has painted it', 60)
        check(b'gk: FAIL' not in q.log, 'FBIOULIX_TAKE worked, the second one gave EBUSY')
        w, h, px = q.screen()
        share = blue_share(w, h, px)
        check(share > 0.99, 'the screen dump is blue (%.3f of the points; the console draws nothing over the program)' % share)
        q.expect(r'gk: screen program ends', 'the owner ends', 30)
        q.expect(PROMPT, 'prompt of the shell')
        q.pump(1.5)
        w, h, px = q.screen()
        share = blue_share(w, h, px)
        check(share < 0.01, 'after the owner ended the blue is gone (%.3f)' % share)
        b = bright(w, h, px)
        check(b > 500, 'the text console is on the screen again (%d bright pixels in the upper left)' % b)

        q.type('/musl/gktest kill\r')
        q.expect(r'gk: ok:   the other program owns the screen', 'a second program owns the screen', 60)
        q.pump(0.5)
        w, h, px = q.screen()
        share = blue_share(w, h, px)
        check(share > 0.99, 'the screen is blue while the other program owns it (%.3f)' % share)
        q.expect(r'gk: owner killed', 'the owner was killed with SIGKILL', 30)
        q.pump(1.0)
        w, h, px = q.screen()
        share = blue_share(w, h, px)
        check(share < 0.01, 'the blue is gone after the kill (%.3f)' % share)
        b = bright(w, h, px)
        check(b > 500, 'the console is back after a kill, drawn from its cells (%d bright pixels)' % b)
        q.expect(r'gk: kill test ends', 'the test program ends')
        check(b'gk: FAIL' not in q.log and b'BUG' not in q.log and b'xception' not in q.log, 'no complaint of the kernel')
        q.expect(PROMPT, 'prompt')
        q.type('/musl/ls /tmp\r')
        q.expect(r'swap', 'the terminal still works')
    finally:
        q.kill()


print('gui kernel test: %s' % ('%d FAILED' % fails if fails else 'all checks passed'))
sys.exit(1 if fails else 0)
