#!/usr/bin/env python3
"""Firefox in a window of the desktop, on qemu's virt machine with a screen, a USB keyboard and a USB mouse. The colours on the screen say whether a step
worked: a page with a script, a menu, a new tab and an address from the keyboard, the preview of a tab, a smaller window, the end of the program.
usage: window_test.py ulix-shell.bin firefox.img [PICTURE-PREFIX]     (the disk of make-disk.py; QEMU_FAST=1: on the processor of a Mac, else very slow)"""
import os, re, socket, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import screendump

kernel, disk = sys.argv[1:3]
prefix = sys.argv[3] if len(sys.argv) > 3 else None
PORT = int(os.environ.get('QEMU_PORT', 47972))
FAST = os.environ.get('QEMU_FAST') == '1'
PATIENCE = 1 if FAST else 10
BLUE = (0, 90, 160)                                          # the colour of the page
fails = 0

qemu = subprocess.Popen(['nice', 'qemu-system-aarch64', '-M', 'virt', *(['-accel', 'hvf', '-cpu', 'host'] if FAST else ['-cpu', 'cortex-a72']), '-m', '3072', '-smp', '2',
    '-display', 'none', '-kernel', kernel, '-snapshot', '-drive', 'file=%s,format=raw,if=none,id=hd0' % disk, '-device', 'virtio-blk-device,drive=hd0',
    '-device', 'virtio-rng-device', '-device', 'ramfb', '-device', 'qemu-xhci', '-device', 'usb-kbd', '-device', 'usb-mouse',
    '-serial', 'tcp:127.0.0.1:%d,server=on,wait=on' % PORT, '-monitor', 'tcp:127.0.0.1:%d,server=on,wait=off' % (PORT + 1)])

def connect(port):
    for _ in range(100):
        try: s = socket.create_connection(('127.0.0.1', port)); s.settimeout(0.1); return s
        except OSError: time.sleep(0.1)
    sys.exit('cannot connect to qemu')

log = b''
def read(seconds):
    global log
    end = time.time() + seconds
    while time.time() < end:
        try: log += serial.recv(65536)
        except socket.timeout: pass

def check(what, seconds, test):
    """repeats the test until it is true or the time is over"""
    global fails
    end = time.time() + seconds * PATIENCE
    while not (ok := test()) and time.time() < end: read(1)
    print('  %s %s' % ('ok:  ' if ok else 'FAIL:', what), flush=True)
    fails += not ok
    if prefix: screendump.write_png('%s-%s.png' % (prefix, re.sub(r'\W+', '-', what)[:40]), *screendump.dump(monitor))
    return ok

def text():
    """what the console has shown, without colours and without the status line that the kernel draws again and again"""
    return re.sub(rb'\x1b7.*?\x1b8|\x1b\[[\d;?]*[a-zA-Z]|\r', b'', log, flags=re.S)
def type_line(line):                                         # on the serial console
    for c in line.encode() + b'\r': serial.send(bytes([c])); read(0.03)
    read(1)
def mon(line, pause=0.12):
    monitor.send(line.encode() + b'\n'); time.sleep(pause)
def keys(*names):
    for name in names: mon('sendkey ' + name, 0.15)
place = [512, 384]                                           # the server starts the pointer in the middle
def move(x, y):
    while place != [x, y]:
        step = [max(-100, min(100, to - at)) for to, at in zip((x, y), place)]
        mon('mouse_move %d %d' % tuple(step))
        place[0] += step[0]; place[1] += step[1]
def click(x, y): move(x, y); time.sleep(0.3); mon('mouse_button 1'); mon('mouse_button 0')

def share(colour, x0, y0, x1, y1):
    """which part of a rectangle of the screen has this colour (every fourth point is looked at)"""
    w, h, px = screendump.dump(monitor)
    points = [px[3 * (y * w + x):3 * (y * w + x) + 3] for y in range(y0, y1, 4) for x in range(x0, x1, 4)]
    return sum(all(abs(a - b) < 6 for a, b in zip(p, colour)) for p in points) / len(points)

try:
    serial, monitor = connect(PORT), connect(PORT + 1)
    check('Ulix starts', 60, lambda: re.search(rb'[$#] $', log))
    type_line('/bin/sh')
    type_line('mkdir /tmp/profile')
    type_line('daemon /musl/startx')
    read(5)
    log = b''
    type_line('/musl/firefox --no-remote --profile /tmp/profile file:///firefox/test-page.html')
    if check('the page, coloured by its script', 240, lambda: share(BLUE, 100, 200, 900, 700) > 0.95):
        read(10)
        click(996, 90)
        check('the menu opens', 20, lambda: share((255, 255, 255), 720, 180, 960, 700) > 0.6)
        keys('esc')
        check('and closes', 20, lambda: share(BLUE, 100, 200, 900, 700) > 0.95)
        keys('ctrl-t')
        read(4)
        keys(*'about', 'shift-dot', *'license', 'ret')       # (Ulix has the German layout of the keys)
        check('a new tab with a page of Firefox', 40, lambda: share(BLUE, 100, 200, 900, 700) == 0 and share((255, 255, 255), 100, 200, 900, 700) > 0.5)
        move(150, 48)
        check('the preview of the first tab shows its page', 20, lambda: share(BLUE, 70, 130, 300, 240) > 0.5)
        click(978, 12)
        check('a smaller window', 20, lambda: share((255, 255, 255), 980, 100, 1020, 700) == 0 and share((255, 255, 255), 100, 300, 900, 650) > 0.5)
        click(951, 42)
        check('closing the window ends the program', 60, lambda: re.search(rb'home/esser\$ $', text()))
        check('without a crash', 0, lambda: not re.search(rb'Killed|Rust panic|\[kernel\][^\n]*(killed|fault)', text()))
finally:
    qemu.kill()
if fails: print(text()[-3000:].decode('latin1'))
print('%d FAILED' % fails if fails else 'all passed')
sys.exit(fails != 0)
