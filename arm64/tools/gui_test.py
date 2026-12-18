#!/usr/bin/env python3
"""The window server (chapter "The Window Server", lit/winsrv.nw; issues #85, #86, #87; first part of #174) on qemu's virt machine with a screen (ramfb), a USB keyboard and a USB mouse.

usage (in arm64/): python3 tools/gui_test.py ulix-shell.bin disk.img      (serial port QEMU_PORT, default 47800; the monitor takes the next one)

winsrv and two LVGL clients (/musl/wintest) are started as daemons from the login shell on the serial line; the clients write what happens to them into log files, which the test reads
with "cat". The mouse and the keyboard are the USB devices, driven through the monitor (mouse_move, mouse_button, sendkey). The screen is looked at with screen dumps: the test
samples pixels and counts, it does not compare whole pictures. What is checked:
  1. winsrv takes the screen (the wallpaper replaces the console) and draws the cursor
  2. a window: frame, title bar in the colour of the focused window, the LVGL button in its client area
  3. drag the title bar with the mouse: the window moves by the distance of the drag
  4. click the button: the label changes (log line and pixels), the text field takes typed keys with German umlauts
  5. a second window: it takes the focus, a click on the first one gives it back and raises it; keys go to the focused window only; Alt+Tab switches
  6. resize by the corner (outline, then a new size and a new buffer); minimise and restore through the keys of the server's frames (Alt+F4 asks to close)
  7. Alt+F4 closes the window; killing winsrv gives the console back and the clients end
RAMFB_PNG=prefix keeps the screen dumps of the steps as prefix-NAME.png.
"""
import os, re, socket, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import screendump

kernel, disk = sys.argv[1:3]
PORT = int(os.environ.get('QEMU_PORT', 47800))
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

try:
    expect(rb'Screen: 1024x768', 'the kernel found ramfb')
    expect(PROMPT, 'a shell prompt', 240)
    before = dump('0-console')
    check(near(at(before, 900, 700), WALLPAPER) is False, 'before winsrv the screen is the console, not the wallpaper')

    # ---------------------------------------------------------------------------------------------------------------- 1. the server takes the screen
    run('daemon -p /var/run/winsrv.pid /musl/winsrv -v -l /tmp/winsrv.log')
    t0 = time.time(); d = None
    while time.time() - t0 < 30:
        time.sleep(1); d = dump('1-server')
        if near(at(d, 900, 700), WALLPAPER): break
    check(near(at(d, 900, 700), WALLPAPER) and near(at(d, 10, 10), WALLPAPER), 'winsrv owns the screen: the wallpaper %s replaces the console' % (at(d, 900, 700),))
    check(count_colour(d, 505, 378, 535, 410, (0, 0, 0)) > 20 and count_colour(d, 505, 378, 535, 410, (255, 255, 255)) > 20, 'the mouse cursor (black arrow with a white inside) is in the middle of the screen')
    out = logfile('/tmp/winsrv.log')
    check('winsrv: 1024 x 768' in out, 'winsrv.log: 1024 x 768 (%s)' % out.strip().replace('\r\n', ' | ')[:100])
    winsrv_pid = int(re.search(r'\n(\d+)\s', run('cat /var/run/winsrv.pid')).group(1))

    # ---------------------------------------------------------------------------------------------------------------- 2. a window
    run('daemon /musl/wintest -l /tmp/w1.log -s Alpha')
    for _ in range(60):
        out = logfile('/tmp/w1.log')
        if 'created 400 x 300' in out: break
        time.sleep(1)
    check('created 400 x 300' in out, 'wintest Alpha made its window (400 x 300 client area)')
    time.sleep(3)
    d = dump('2-window')
    X1, Y1 = 40, 30                                   # the first window is cascaded to 40, 30
    check(near(at(d, X1 + 150, Y1 + 8), ACTIVE), 'the title bar of the focused window is blue at %s' % (at(d, X1 + 150, Y1 + 8),))
    check(near(at(d, X1 + 2, Y1 + 150), ACTIVE) and near(at(d, X1 + 204, Y1 + 330 - 2), ACTIVE), 'the left and bottom border are drawn')
    check(count_colour(d, X1 + 8, Y1 + 5, X1 + 100, Y1 + 21, (255, 255, 255)) > 30, 'the title "Alpha" is in the title bar (white pixels)')
    cx, cy = X1 + BORDER, Y1 + TITLE
    b = at(d, cx + 30, cy + 70)
    check(b[2] > 180 and b[0] < 100, 'the LVGL button is blue in the client area at %s' % (b,))
    check(at(d, cx + 300, cy + 20)[0] > 220 and at(d, cx + 300, cy + 20)[2] > 220, 'the rest of the client area is light (LVGL theme)')
    out = logfile('/tmp/w1.log')
    check('focus 1' in out, 'the client was told that it has the focus')

    # ---------------------------------------------------------------------------------------------------------------- 3. move the window by its title bar
    drag(X1 + 200, Y1 + 12, 100, 60)
    d = dump('3-moved')
    nx, ny = X1 + 100, Y1 + 60
    check(near(at(d, nx + 300, ny + 12), ACTIVE) and near(at(d, nx + 2, ny + 100), ACTIVE), 'after the drag the window is 100 and 60 pixels further (%d, %d)' % (nx, ny))
    check(near(at(d, X1 + 20, Y1 + 12), WALLPAPER) and near(at(d, X1 + 150, Y1 + 12), WALLPAPER), 'and the place where it was shows the wallpaper again')
    X1, Y1 = nx, ny
    cx, cy = X1 + BORDER, Y1 + TITLE

    # ---------------------------------------------------------------------------------------------------------------- 4. the button and the text field
    d0 = dump()
    click(cx + 100, cy + 80)
    time.sleep(1.5)
    out = logfile('/tmp/w1.log')
    check('clicked 1' in out, 'a click on the button reaches the client: "clicked 1"')
    d1 = dump('4-clicked')
    check(count_diff(d0, d1, cx + 20, cy + 112, cx + 200, cy + 135) > 60, 'the label changed: %d pixels differ' % count_diff(d0, d1, cx + 20, cy + 112, cx + 200, cy + 135))
    click(cx + 200, cy + 210)                         # into the text field
    pump(0.5); log = b''
    for k in ['a', 'bracket_left', 'semicolon', 'apostrophe', 'minus', 'y']:       # a, then u-, o- and a-umlaut and sz of the German layout, then z (the key y)
        key(k, 0.5)
    pump(1)
    echoed = log                                      # what the console printed meanwhile: a key that reached the terminal would be echoed
    out = logfile('/tmp/w1.log')
    ok = "text 'a\u00fc\u00f6\u00e4\u00dfz'" in out.encode('latin1').decode('utf8', 'replace')
    check(ok, 'the text field has what was typed, with umlauts: %r' % re.findall(r"text '[^']*'", out.encode('latin1').decode('utf8', 'replace'))[-1:])
    check(b'\xc3\xb6' not in echoed and b'\xf6' not in echoed, 'the console behind did not get the keys (nothing was echoed)')
    d2 = dump('4-typed')
    check(count_diff(d1, d2, cx + 20, cy + 160, cx + 380, cy + 260) > 60, 'the typed text is visible in the text field')

    # ---------------------------------------------------------------------------------------------------------------- 5. two windows
    run('daemon /musl/wintest -l /tmp/w2.log Beta')
    for _ in range(60):
        out2 = logfile('/tmp/w2.log')
        if 'created 400 x 300' in out2: break
        time.sleep(1)
    check('created 400 x 300' in out2, 'wintest Beta made its window')
    time.sleep(3)
    X2, Y2 = 68, 58                                   # the second window of the cascade
    click(X2 + BORDER + 200, Y2 + TITLE + 210)        # into the text field of Beta (so that its keys can be seen later)
    d = dump('5-two')
    check(near(at(d, X2 + 300, Y2 + 12), ACTIVE), 'the new window (Beta) is on top and focused')
    TOP = (X1 + 340, Y1 + 3)                          # a pixel of Alpha's title bar that Beta does not cover and no button or letter is on
    check(near(at(d, *TOP), INACTIVE), 'Alpha is not focused any more: its title bar is grey %s' % (at(d, *TOP),))
    out = logfile('/tmp/w1.log')
    check(out.rstrip().rsplit('\n', 1)[-1].find('focus 0') >= 0 or 'focus 0' in out, 'Alpha was told that it lost the focus')
    click(X1 + BORDER + 350, Y1 + TITLE + 20)         # into the part of Alpha's client area that Beta does not cover
    time.sleep(1)
    d = dump('5-raised')
    check(near(at(d, *TOP), ACTIVE), 'a click on Alpha gives it the focus again')
    check(near(at(d, X1 + 150, Y1 + 12), ACTIVE), 'and raises it above Beta (its title bar is now over Beta, where the two overlap)')
    out = logfile('/tmp/w1.log')
    out2 = logfile('/tmp/w2.log')
    n1, n2 = out.count("text '"), out2.count("text '")
    key('x', 0.6); time.sleep(0.5)
    out = logfile('/tmp/w1.log'); out2 = logfile('/tmp/w2.log')
    check(out.count("text '") == n1 + 1 and out2.count("text '") == n2, 'a key goes to the focused window (Alpha) and not to Beta')
    key('alt-tab', 0.8); time.sleep(0.5)
    d = dump('5-alttab')
    out2 = logfile('/tmp/w2.log')
    check(out2.rstrip().count('focus 1') >= 2 or near(at(d, X2 + 300, Y2 + 12), ACTIVE), 'Alt+Tab: the window below (Beta) comes to the top and gets the focus')
    key('y', 0.6); time.sleep(0.5)
    out = logfile('/tmp/w1.log'); out2 = logfile('/tmp/w2.log')
    check(out2.count("text '") == n2 + 1 and out.count("text '") == n1 + 1, 'and now the keys go to Beta')

    # ---------------------------------------------------------------------------------------------------------------- 6. resize by the corner
    bx, by = X2 + 408 - 3, Y2 + 330 - 3               # the lower right corner of Beta (outer size 408 x 330)
    goto(bx, by)
    press()
    for i in range(5): mon('mouse_move 20 10', 0.2)
    pos[0], pos[1] = bx + 100, by + 50
    time.sleep(0.5)
    d = dump('6-rubber')
    check(count_colour(d, bx + 90, by + 40, bx + 104, by + 54, (255, 255, 255)) > 10, 'while the button is down, a white outline shows the new size')
    release()
    time.sleep(3)
    out2 = logfile('/tmp/w2.log')
    check('configure 500 x 350' in out2, 'the client was told: configure 500 x 350 (%s)' % re.findall(r'configure \d+ x \d+', out2)[-1:])
    d = dump('6-resized')
    check(near(at(d, X2 + 450, Y2 + 12), ACTIVE) and near(at(d, X2 + 500, Y2 + 380 - 2), ACTIVE), 'the frame has the new size, 508 x 380')
    check(at(d, X2 + BORDER + 20, Y2 + TITLE + 340)[0] > 200, 'and the client drew into the new buffer (light, not grey)')

    # ---------------------------------------------------------------------------------------------------------------- 7. maximise, minimise, and the shell requests (Alpha plays the panel)
    out = logfile('/tmp/w1.log')
    check("shell: added 1 'Alpha'" in out and "shell: added 2 'Beta'" in out, 'the shell events: Alpha listed itself (LIST) and heard that Beta was added (SUBSCRIBE)')
    double_click(X2 + 100, Y2 + 12)                                             # two clicks on the title bar: maximise
    time.sleep(5)
    out2 = logfile('/tmp/w2.log')
    check('configure 1016 x 738 state 2' in out2, 'a double click on the title maximises: the client got the work area (1016 x 738)')
    d = dump('7-maximised')
    check(near(at(d, 700, 12), ACTIVE) and near(at(d, 2, 400), ACTIVE) and at(d, 600, 400)[0] > 200, 'the frame fills the screen and the client drew into the big buffer')
    double_click(300, 12)                                                       # and restores
    time.sleep(5)
    out2 = logfile('/tmp/w2.log')
    check(out2.rstrip().count('configure 500 x 350 state 0') >= 2, 'a second double click restores the size (500 x 350)')
    goto(X2 + 420 + 14, Y2 + 12); press(); release()                            # the minimise button of Beta
    time.sleep(2)
    d = dump('7-minimised')
    check(near(at(d, X2 + 300, Y2 + 12), WALLPAPER) and near(at(d, *TOP), ACTIVE), 'the minimise button hides Beta; Alpha gets the focus (its title bar is blue again)')
    out = logfile('/tmp/w1.log')
    check("shell: changed 2 'Beta' state 1" in out, 'the panel (Alpha) was told: Beta is minimised')
    click(X1 + BORDER + 100, Y1 + TITLE + 80)                                   # Alpha's button: the panel brings Beta back (WP_ACTIVATE)
    time.sleep(2)
    out = logfile('/tmp/w1.log'); out2 = logfile('/tmp/w2.log')
    d = dump('7-activated')
    check('activate 2' in out and near(at(d, X2 + 200, Y2 + 12), ACTIVE), 'WP_ACTIVATE: Beta is back on the screen, on top and focused')

    # ---------------------------------------------------------------------------------------------------------------- 8. close, and the end of the server
    key('alt-f4', 1.0); time.sleep(1.5)
    out2 = logfile('/tmp/w2.log')
    check('close request' in out2 and 'closed' in out2, 'Alt+F4: Beta got the close request and ended')
    d = dump('7-closed')
    check(near(at(d, X2 + 450, Y2 + 12), WALLPAPER), 'its window is gone from the screen')
    check(near(at(d, *TOP), ACTIVE) or near(at(d, *TOP), INACTIVE), 'Alpha is still there')
    srv = logfile('/tmp/winsrv.log')
    out = logfile('/tmp/w1.log')
    check("shell: removed 2 'Beta'" in out, 'the panel was told that Beta is gone')
    check('Beta' in srv and 'is gone' in srv, 'winsrv.log: Beta was created and has gone (%d lines)' % srv.count('\n'))
    run('kill %d' % winsrv_pid)
    time.sleep(3)
    d = dump('8-console')
    check(not near(at(d, 900, 700), WALLPAPER) and not near(at(d, *TOP), ACTIVE) and not near(at(d, *TOP), INACTIVE), 'winsrv ended: the wallpaper and the windows are gone')
    lit = sum(1 for i in range(0, 3 * d[0] * 16 * 8 * 3, 3) if d[2][i:i + 3] != b'\0\0\0')
    check(lit > 200, 'the console is back (%d lit pixels in the first lines)' % lit)
    out = logfile('/tmp/w1.log')
    check('closed (-1)' in out, 'Alpha saw the end of the server and ended')
    log = b''
    for c in ['l', 's', 'ret']: key(c, 0.3)
    expect(rb'testdir', 'the USB keyboard types into the console again ("ls")')
    expect(PROMPT, 'and the shell answers')
    out = run('ps')
    check('wintest' not in out and 'winsrv' not in out, 'no client and no server is left')
finally:
    qemu.kill(); qemu.wait()
print('gui test: %s' % ('%d FAILED' % fails if fails else 'passed'))
sys.exit(1 if fails else 0)
