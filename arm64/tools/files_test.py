#!/usr/bin/env python3
"""The file manager /musl/files (chapter "The File Manager", lit/files.nw; issue #90) on qemu's virt machine with a screen, a USB keyboard, a USB mouse and a USB stick.

usage (in arm64/): python3 tools/files_test.py ulix-shell.bin disk.img      (serial port QEMU_PORT, default 47860; the monitor takes the next one; needs mtools)

winsrv and files run as daemons started from the login shell on the serial line; files writes what happens into a log file (-l), which the test reads with "cat".
The mouse and keyboard are USB devices driven through the monitor; the layout is checked with pixels of screen dumps. What is checked:
  1. the window: sidebar, toolbar, listing of a folder, icons in colour, selection highlight
  2. click selects, double click enters a folder, back
  3. new folder with the toolbar button and a typed name (and "ls" on the console confirms it)
  4. copy and paste into another folder, paste of an existing name is an error message, delete with confirmation
  5. a stick plugged in (device_add): entry in the sidebar, a file copied onto it (Minix to FAT), a folder of 300 files (End key), eject with the button
  6. a stick pulled out while it is shown: the window goes back to the root
(path bar, up/forward, arrows, F2, menu, openwith, move and cancel are checked by the file operations on the host: tools/files_test.c)
RAMFB_PNG=prefix keeps the screen dumps as prefix-NAME.png.
"""
import os, re, shutil, socket, subprocess, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import screendump

kernel, disk = sys.argv[1:3]
PORT = int(os.environ.get('QEMU_PORT', 47860))
PROMPT = rb'ulix\[\d+\]:[/\w]*\$ '
STATUS = re.compile(rb'\x1b7\x1b\[25;1H\x1b\[0;97;4[14]m.{80}\x1b\[0m\x1b8', re.S)
WALLPAPER, ACTIVE = (0x2b, 0x4c, 0x6f), (0x2d, 0x6c, 0xdf)
PANEL, BG = (0x2b, 0x2d, 0x31), (0x1e, 0x1f, 0x22)
fails = 0

tmp = tempfile.mkdtemp(prefix='ulixfiles')
stick = os.path.join(tmp, 'stick.img')
with open(stick, 'wb') as f: f.truncate(48 * 1024 * 1024)
subprocess.run(['mformat', '-i', stick, '-F', '-v', 'FILESTICK', '::'], check=True)
os.mkdir(os.path.join(tmp, 'BIG'))
for i in range(300): open(os.path.join(tmp, 'BIG', 'f%03d.txt' % i), 'w').write('file %d\n' % i)
open(os.path.join(tmp, 'stick.txt'), 'w').write('on the stick\n')
subprocess.run(['mcopy', '-i', stick, '-s', os.path.join(tmp, 'BIG'), os.path.join(tmp, 'stick.txt'), '::'], check=True)

fast = ['-accel', 'hvf', '-cpu', 'host'] if os.environ.get('QEMU_FAST') else ['-cpu', 'cortex-a72']      # QEMU_FAST=1: hardware acceleration, for quick runs while debugging
cmd = ['qemu-system-aarch64', '-M', 'virt,gic-version=3'] + fast + ['-m', '256', '-display', 'none', '-kernel', kernel, '-snapshot',
       '-drive', 'file=%s,format=raw,if=none,id=hd0' % disk, '-device', 'virtio-blk-device,drive=hd0',
       '-device', 'ramfb', '-device', 'qemu-xhci,id=xhci', '-device', 'usb-kbd', '-device', 'usb-mouse',
       '-blockdev', 'driver=raw,node-name=stick,file.driver=file,file.filename=%s' % stick,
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

def run (line):
    """types a command line on the serial console and waits for the next prompt; returns the output"""
    global log
    log = b''
    for c in line.encode() + b'\r': s.send(bytes([c])); time.sleep(0.03)
    end = time.time() + 60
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
def count_diff (d1, d2, x0, y0, x1, y1): return sum(1 for y in range(y0, y1) for x in range(x0, x1) if at(d1, x, y) != at(d2, x, y))
def count_if (d, x0, y0, x1, y1, f): return sum(1 for y in range(y0, y1) for x in range(x0, x1) if f(at(d, x, y)))
def yellow (c): return c[0] > 200 and c[1] > 150 and c[2] < 120
def blueish (c): return c[2] > 200 and c[0] < 140
def selected (c): return c[2] > c[0] + 50 and c[2] < 200

pos = [512, 384]
def goto (x, y):
    dx, dy = x - pos[0], y - pos[1]
    while dx or dy:
        sx, sy = max(-100, min(100, dx)), max(-100, min(100, dy))
        mon('mouse_move %d %d' % (sx, sy), 0.12); dx -= sx; dy -= sy
    pos[0], pos[1] = x, y
    time.sleep(0.25)
def click (x, y): goto(x, y); mon('mouse_button 1', 0.2); mon('mouse_button 0', 0.2); time.sleep(0.2)
def double_click (x, y):
    goto(x, y)
    for _ in range(2): mon('mouse_button 1', 0.06); mon('mouse_button 0', 0.06)
    time.sleep(0.6)
def right_click (x, y): goto(x, y); mon('mouse_button 2', 0.3); mon('mouse_button 0', 0.3); time.sleep(0.5)
def key (name, pause=0.4): mon('sendkey %s' % name, pause)
KEYNAMES = {'/': 'shift-7', ' ': 'spc', '.': 'dot', '-': 'slash'}      # (the German layout: / is Shift+7, - is the key where the US layout has /)
def typed (text):
    for c in text: key(KEYNAMES.get(c, c), 0.2)

# geometry of the window (client area origin) and of its parts, see section "The window" of lit/files.nw
CX, CY = 44, 56                                   # the first window is cascaded to 40, 30; border 4, title bar 26
TB_BACK, TB_FWD, TB_UP, TB_HOME = (CX + 25, CY + 22), (CX + 63, CY + 22), (CX + 101, CY + 22), (CX + 139, CY + 22)
TB_VIEW, TB_NEW, TB_DEL = (CX + 719, CY + 22), (CX + 757, CY + 22), (CX + 795, CY + 22)
STICK_ROW = (CX + 70, CY + 221)                  # the first row below DEVICES (Home, Root, Temp are 34 apart, from y = 88)
STICK_EJECT = (CX + 156, CY + 221)
def row_xy (i, x=120): return CX + 180 + x, CY + 44 + 24 + 28 * i + 14      # list view: header 24 high, rows 28
def sidebar_xy (i): return CX + 90, CY + 44 + 6 + 20 + 34 * i + 16

def flog (path='/tmp/f.log'): return run('cat %s' % path)
def wait_flog (pattern, what, seconds=25, path='/tmp/f.log'):
    end = time.time() + seconds; out = ''
    while time.time() < end:
        out = flog(path)
        if re.search(pattern, out): return check(True, what)
        time.sleep(0.5)
    return check(False, '%s -- not in the log: %s' % (what, out[-400:].replace('\r\n', ' | ')))

try:
    expect(rb'Screen: 1024x768', 'the kernel found ramfb')
    expect(PROMPT, 'a shell prompt', 240)
    run('mkdir /tmp/ft'); run('mkdir /tmp/ft/alpha'); run('mkdir /tmp/ft/beta')
    run('cp /etc/hosts /tmp/ft/hosts.txt'); run('cp /etc/hosts /tmp/ft/pic.ppm'); run('cp /etc/hosts /tmp/ft/zeta.bin')
    run('daemon /musl/winsrv -l /tmp/winsrv.log')
    for _ in range(30):
        time.sleep(1); d = dump()
        if near(at(d, 900, 700), WALLPAPER): break
    check(near(at(d, 900, 700), WALLPAPER), 'winsrv owns the screen')
    run('daemon /musl/files -l /tmp/f.log /tmp/ft')

    # ---- 1. layout and listing
    wait_flog(r'dir /tmp/ft 5', 'files shows /tmp/ft: 5 entries (folders first)')
    check('openwith 13 rules' in flog(), 'the program read /etc/openwith.conf (13 rules)')
    time.sleep(2)
    d = dump('1-window')
    check(near(at(d, CX + 400, CY + 22), PANEL, 4) and near(at(d, CX + 10, CY + 300), PANEL, 4), 'toolbar and sidebar are dark flat panels')
    check(near(at(d, CX + 600, CY + 400), BG, 4) and near(at(d, CX + 400, CY + 549), PANEL, 4), 'listing area darker, status bar at the bottom')
    check(count_if(d, CX + 190, CY + 70, CX + 220, CY + 130, yellow) > 30, 'the folders have yellow folder icons')

    # ---- 2. select, enter a folder, back
    click(*row_xy(1))
    wait_flog(r'select beta', 'a click selects "beta"')
    d = dump('2-selected')
    check(count_if(d, CX + 400, CY + 96 + 4, CX + 600, CY + 96 + 12, selected) > 1000, 'the selected row is highlighted')
    double_click(*row_xy(1))
    wait_flog(r'dir /tmp/ft/beta 0', 'a double click enters the folder beta')
    click(*TB_BACK)
    wait_flog(r'dir /tmp/ft/beta 0(?s:.*)dir /tmp/ft 5', 'the back button returns to /tmp/ft')

    # ---- 2b. the path bar: a click into it, then with Ctrl+L (issue #176)
    click(CX + 430, CY + 22)
    time.sleep(0.5)
    dump('2b-pathbar')
    typed('/tmp/ft/beta'); key('ret', 0.6)
    wait_flog(r'dir /tmp/ft 5(?s:.*)dir /tmp/ft 5(?s:.*)pathbar focus\s+files: dir /tmp/ft/beta 0', 'a click into the path bar, a path, Return: the folder beta')
    key('ctrl-l', 0.5)
    typed('/tmp/ft'); key('ret', 0.6)
    wait_flog(r'(?:pathbar focus(?s:.*)){2}dir /tmp/ft 5', 'Ctrl+L, a new path, Return: /tmp/ft')
    click(CX + 430, CY + 22); time.sleep(0.3); key('esc', 0.4)
    click(*row_xy(1))
    wait_flog(r'(?:pathbar focus(?s:.*)){3}select beta', 'a click into the path bar, Escape: the listing takes the mouse again')

    # ---- 3. new folder with the toolbar button, typed name
    click(*TB_NEW)
    time.sleep(1)
    typed('docs'); key('ret', 0.6)
    wait_flog(r'mkdir New folder docs', 'new folder button, name typed, Return: "docs" was made')
    check('docs' in run('ls /tmp/ft'), 'the console confirms: ls shows docs')

    # ---- 4. copy, paste, error, delete with confirmation (sorted: alpha, beta, docs, hosts.txt, pic.ppm, zeta.bin)
    click(*row_xy(3))
    key('ctrl-c', 0.4)
    double_click(*row_xy(1))
    wait_flog(r'copy 1(?s:.*)dir /tmp/ft/beta 0', 'Ctrl+C on hosts.txt, then into beta')
    key('ctrl-v', 0.8)
    wait_flog(r'job Copying done', 'Ctrl+V pastes the file')
    check('hosts.txt' in run('ls /tmp/ft/beta'), 'ls /tmp/ft/beta shows the copy')
    key('ctrl-v', 0.8)
    wait_flog(r'message hosts.txt: A file with this name already exists', 'pasting the same name again is an error message')
    d = dump('4-error')
    check(count_if(d, CX + 220, CY + 200, CX + 620, CY + 340, lambda c: c[0] < 70) > 3000, 'the message box is on the screen')
    key('ret', 0.6)
    click(*row_xy(0))
    key('delete', 0.6)
    wait_flog(r'ask Delete', 'the Delete key asks first')
    key('ret', 0.8)
    wait_flog(r'job Deleting done', 'confirmed: the file is deleted')
    check('hosts.txt' not in run('ls /tmp/ft/beta'), 'ls confirms: gone')
    click(*TB_UP)
    wait_flog(r'dir /tmp/ft 6', 'up: /tmp/ft again with 6 entries')

    # ---- 5. a stick: plug, show, copy to it (another file system), 300 files, eject
    mon('device_add usb-storage,id=stk,drive=stick,removable=on,bus=xhci.0', 0.5)
    wait_flog(r'volume added FILESTICK', 'a stick plugged in: /Volumes/FILESTICK is seen', 60)
    time.sleep(1.5)
    d = dump('5-stick')
    check(count_if(d, CX + 10, CY + 200, CX + 40, CY + 245, blueish) > 20, 'the sidebar has an entry with the blue USB icon')
    click(*STICK_ROW)
    wait_flog(r'dir /Volumes/FILESTICK 2', 'a click on the stick shows its content (BIG, stick.txt)')
    key('ctrl-v', 1.5)
    wait_flog(r'dir /Volumes/FILESTICK 2(?s:.*)paste 1(?s:.*)job Copying done', 'Ctrl+V: hosts.txt is copied from the Minix disk onto the stick', 40)
    check('hosts.txt' in run('ls /Volumes/FILESTICK'), 'ls /Volumes/FILESTICK shows the copied file')
    double_click(*row_xy(0))
    wait_flog(r'dir /Volumes/FILESTICK/BIG 300', 'the folder BIG has 300 entries')
    key('end', 1.0)
    wait_flog(r'select f299.txt', 'End selects the last of 300 and scrolls to it')
    d = dump('5-big')
    check(count_if(d, CX + 190, CY + 400, CX + 600, CY + 480, lambda c: c[0] > 200 and c[1] > 200) > 100, 'the last entries are drawn')
    click(*STICK_EJECT)
    wait_flog(r'eject FILESTICK ok(?s:.*)dir / (?s:.*)volume removed FILESTICK', 'the eject button: ejected, the entry is gone, the window went to /')
    mon('device_del stk', 1.0)

    # ---- 6. a stick pulled out while it is shown
    time.sleep(2)
    mon('device_add usb-storage,id=stk2,drive=stick,removable=on,bus=xhci.0', 0.5)
    wait_flog(r'volume added FILESTICK(?s:.*)volume removed FILESTICK(?s:.*)volume added FILESTICK', 'the stick plugged in again', 60)
    time.sleep(1.5)
    click(*STICK_ROW)
    wait_flog(r'dir /Volumes/FILESTICK \d+(?s:.*)dir /Volumes/FILESTICK \d+', 'and shown')
    mon('device_del stk2', 1.0)
    wait_flog(r'vanished /Volumes/FILESTICK(?s:.*)dir / ', 'pulled out: the window goes back to /', 60)
    wait_flog(r'message The folder ./Volumes/FILESTICK. is not available any more', 'and a message says so')
    d = dump('6-vanished')
    key('alt-f4', 1.0); time.sleep(1.0)
    check('closed' in flog(), 'Alt+F4 closes the window')
finally:
    qemu.kill(); qemu.wait()
    shutil.rmtree(tmp, ignore_errors=True)
print('files test: %s' % ('%d FAILED' % fails if fails else 'passed'))
sys.exit(1 if fails else 0)
