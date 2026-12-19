#!/usr/bin/env python3
"""The desktop (chapter "The Desktop", lit/desktop.nw; issues #171, #172, #173) on qemu's virt machine with ramfb, a USB keyboard and a USB mouse.

usage (in arm64/): python3 tools/desktop_test.py ulix-shell.bin disk.img      (serial port QEMU_PORT, default 47820; the monitor takes the next one)

The test types "startx" on the serial console as a person would. What is checked: the panel at the bottom (start button, clock, tray), the wallpaper gradient, the desktop icons and their
selection; the start menu (popup) and its entries; /musl/winterm (a copy of wintest: there is no terminal window in this branch) started from the menu and by a double click, and the task button that
appears and goes; Log out ends startx; then a second session under daemon: a crashed panel is started again, a killed winsrv ends the session and gives the console back.
RAMFB_PNG=prefix keeps the screen dumps as prefix-NAME.png.
"""
import os, re, socket, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import screendump

kernel, disk = sys.argv[1:3]
PORT = int(os.environ.get('QEMU_PORT', 47820))
PROMPT = rb'ulix\[\d+\]:[/\w]*\$ '
STATUS = re.compile(rb'\x1b7\x1b\[25;1H\x1b\[0;97;4[14]m.{80}\x1b\[0m\x1b8', re.S)
WALLPAPER, ACTIVE, INACTIVE = (0x2b, 0x4c, 0x6f), (0x2d, 0x6c, 0xdf), (0x6b, 0x72, 0x80)
BORDER, TITLE = 4, 26
fails = 0

cmd = ['qemu-system-aarch64', '-M', 'virt,gic-version=3', '-cpu', 'cortex-a72', '-m', '256', '-display', 'none', '-kernel', kernel, '-snapshot',
       '-drive', 'file=%s,format=raw,if=none,id=hd0' % disk, '-device', 'virtio-blk-device,drive=hd0',
       '-device', 'ramfb', '-device', 'qemu-xhci', '-device', 'usb-kbd', '-device', 'usb-mouse',
       '-serial', 'tcp:127.0.0.1:%d,server=on,wait=on' % PORT, '-monitor', 'tcp:127.0.0.1:%d,server=on,wait=off' % (PORT + 1)]
qemu = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def connect (port):
    for _ in range(100):
        try: return socket.create_connection(('127.0.0.1', port))
        except OSError: time.sleep(0.1)
    qemu.kill(); sys.exit('cannot connect to qemu')

def check (ok, what):
    global fails
    print('  %s %s' % ('ok:  ' if ok else 'FAIL:', what)); fails += not ok
    return ok

s = connect(PORT); s.settimeout(0.2)
m = connect(PORT + 1); m.settimeout(0.2)
log, carry = b'', b''

def pump (seconds):
    global log, carry
    end = time.time() + seconds
    while time.time() < end:
        try: data = s.recv(4096)
        except socket.timeout: continue
        data = STATUS.sub(b'', carry + data); carry = b''
        i = data.rfind(b'\x1b7')
        if i >= 0 and len(data) - i < 110 and b'\x1b8' not in data[i:]: carry = data[i:]; data = data[:i]
        log += data

def expect (pattern, what, seconds=60):
    global log
    end = time.time() + seconds
    while time.time() < end:
        pump(0.1)
        mt = re.search(pattern, log, re.S)
        if mt: log = log[mt.end():]; check(True, what); return mt
    check(False, '%s -- did not see %r, got %r' % (what, pattern, log[-600:])); return None

def run (line, wait=None):
    """types a command line on the serial console and waits for the next prompt; returns the output"""
    global log
    log = b''
    for c in line.encode() + b'\r': s.send(bytes([c])); time.sleep(0.03)
    end = time.time() + 40
    while time.time() < end:
        pump(0.1)
        mt = re.search(PROMPT, log)
        if mt: return log[:mt.start()].decode('latin1')
    return log.decode('latin1')

def mon (text, pause=0.15):
    m.send((text + '\n').encode()); time.sleep(pause)
    try: m.recv(4096)
    except socket.timeout: pass

def dump (name=None):
    w, h, px = screendump.dump(m)
    if name and os.environ.get('RAMFB_PNG'): screendump.write_png('%s-%s.png' % (os.environ['RAMFB_PNG'], name), w, h, px)
    return w, h, px
def at (d, x, y): w, h, px = d; return tuple(px[3 * (y * w + x):3 * (y * w + x) + 3])
def near (a, b, t=6): return all(abs(p - q) <= t for p, q in zip(a, b))
def count_diff (d1, d2, x0, y0, x1, y1):
    n = 0
    for y in range(y0, y1):
        for x in range(x0, x1):
            if at(d1, x, y) != at(d2, x, y): n += 1
    return n
def count_colour (d, x0, y0, x1, y1, col):
    return sum(1 for y in range(y0, y1) for x in range(x0, x1) if near(at(d, x, y), col, 4))

# The mouse is relative (usb-mouse). The server starts it in the middle of the screen; "pos" is where we think it is.
pos = [512, 384]
def goto (x, y):
    dx, dy = x - pos[0], y - pos[1]
    while dx or dy:
        step_x, step_y = max(-100, min(100, dx)), max(-100, min(100, dy))
        mon('mouse_move %d %d' % (step_x, step_y), 0.12); dx -= step_x; dy -= step_y
    pos[0], pos[1] = x, y
    time.sleep(0.5)
def press (): mon('mouse_button 1', 0.4)
def release (): mon('mouse_button 0', 0.4)
def click (x, y): goto(x, y); press(); release(); time.sleep(0.3)
def double_click (x, y):                          # two presses within 400 ms
    goto(x, y)
    for _ in range(2): mon('mouse_button 1', 0.06); mon('mouse_button 0', 0.06)
    time.sleep(0.3)
def drag (x, y, dx, dy):
    goto(x, y); press()
    for i in range(1, 6):
        mon('mouse_move %d %d' % (dx // 5, dy // 5), 0.2)
    pos[0], pos[1] = x + dx // 5 * 5, y + dy // 5 * 5
    time.sleep(0.5); release()
def key (name, pause=0.4): mon('sendkey %s' % name, pause)
def logfile (path): return run('cat %s' % path)
