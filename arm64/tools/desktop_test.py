#!/usr/bin/env python3
"""The desktop (chapter "The Desktop", lit/desktop.nw; issues #171, #172, #173) on qemu's virt machine with ramfb, a USB keyboard and a USB mouse.

usage (in arm64/): python3 tools/desktop_test.py ulix-shell.bin disk.img      (serial port QEMU_PORT, default 47820; the monitor takes the next one)

The test types "startx" on the serial console as a person would. What is checked: the panel at the bottom (start button, clock, tray), the wallpaper gradient, the desktop icons and their
selection; the start menu (popup) and its entries; /musl/winterm started from the menu and by a double click, and the task button that appears and goes; Log out ends startx; then a second session under daemon: a crashed panel is
started again, a killed winsrv ends the session and gives the console back.
The first session is the one of the normal user (esser, the login of the test system), the second one root's: the programs that the desktop starts have their standard streams in /dev/null and
in the log, and the terminal window must still give its shell the terminal (it did not once: the window closed at once). In the window of esser the test reads the TEXT off the screen: the prompt, ls,
typing; then the file manager opens a text file in a terminal window with nano; the menu entry Wi-Fi opens wifisetup in a window.
RAMFB_PNG=prefix keeps the screen dumps as prefix-NAME.png.
"""
import os, re, socket, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import screendump
GLYPHS, text_of = screendump.GLYPHS, screendump.text_of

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

PANEL, MENU, HOVER, ACCENT = (0x23, 0x26, 0x29), (0x31, 0x36, 0x3b), (0x3b, 0x40, 0x45), (0x3d, 0xae, 0xe9)
SW, SH, PH = 1024, 768, 40
START = (24, SH - PH // 2)
MENU_Y = SH - PH - (2 * 4 + 2 + 6 * 40 + 9)                      # the popup stands on the panel
def entry (i): return (125, MENU_Y + 1 + 4 + 40 * i + 20 + (9 if i >= 3 else 0))     # 0 Files, 1 Terminal, 2 Wi-Fi, 3 Log out, 4 Restart, 5 Shut down
def icon_cell (i): return (56, 12 + 96 * i + 44)
def bright (d, x0, y0, x1, y1, lim=150): return sum(1 for y in range(y0, y1) for x in range(x0, x1) if min(at(d, x, y)) > lim)
def wait_panel (seconds=40):
    d = None
    for _ in range(seconds):
        time.sleep(1); d = dump()
        if near(at(d, 500, SH - 20), PANEL, 3): return d
    return d
SPECIAL = {' ': 'spc', '/': 'shift-7', '-': 'slash', '.': 'dot', '\n': 'ret'}
def type_keys (text):                                              # keys through the monitor; the guest has the German layout: y and z are swapped
    for c in text: key(SPECIAL.get(c, {'y': 'z', 'z': 'y'}.get(c, c)), 0.25)
    key('ret', 0.5)
def window_text (pattern):
    """the text of a terminal window (80 x 24): the window can be at one of the places where the server puts a new window; returns the first text that matches"""
    d = dump()
    for ox, oy in ((40, 30), (68, 58), (96, 86), (124, 114)):
        lines = text_of(d, ox + BORDER, oy + TITLE, 80, 24)
        if re.search(pattern, '\n'.join(lines)): return lines
    return None
def wait_window_text (pattern, what, seconds=30):
    for _ in range(seconds):
        lines = window_text(pattern)
        if lines: return check(True, what)
        time.sleep(1)
    dump('failed-%d' % int(time.time()))
    return check(False, what)
def window_shift ():
    """how far the focused window is from the first place (40, 30): the server puts every new window a little lower and further right"""
    d = dump()
    for y in range(0, 300):
        for x in range(0, 400):
            if near(at(d, x, y), ACTIVE, 3) and near(at(d, x + 20, y + 4), ACTIVE, 3): return x - 40, y - 30
    return 0, 0
def type_line (line):
    for c in line.encode() + b'\r': s.send(bytes([c])); time.sleep(0.03)

try:
    expect(rb'Screen: 1024x768', 'the kernel found ramfb')
    expect(PROMPT, 'a shell prompt', 240)

    # ---------------------------------------------------------------------------------------------------------- 0. the normal user (esser): terminal, file manager, Wi-Fi
    run('cp /etc/hosts /tmp/a.txt')                                  # a text file in the folder "Temp" of the file manager
    type_line('startx')
    expect(rb'the session is running', 'esser: startx printed that the session is running', 60)
    wait_panel()
    double_click(*icon_cell(3)); time.sleep(4)
    wait_window_text(r'esser@ulix\[\d+\]:\S*\$', 'esser: the desktop icon Terminal opens a window that stays and shows the prompt of the shell')
    type_keys('ls /etc')
    wait_window_text(r'startx\.conf', 'esser: typing "ls /etc" in the window shows the file names')
    key('alt-f4', 1.0); time.sleep(2)
    double_click(*icon_cell(2)); time.sleep(5)                       # the file manager; its place "Temp" has the one file, and openwith.conf says: txt is opened with nano
    sx, sy = window_shift()
    click(105 + sx, 211 + sy); time.sleep(2)
    double_click(300 + sx, 137 + sy); time.sleep(6)
    wait_window_text(r'GNU nano', 'esser: the file manager opens a.txt in a terminal window with nano')
    key('alt-f4', 1.0); time.sleep(2); key('alt-f4', 1.0); time.sleep(2)     # the terminal window, then the file manager
    click(*START); time.sleep(1); click(*entry(2)); time.sleep(4)
    wait_window_text(r'wifisetup .*status \d+: press a key', 'esser: the menu entry Wi-Fi opens wifisetup in a window (it fails here, there is no card, and the window says so)')
    key('a', 1.0); time.sleep(1.5)
    click(*START); time.sleep(1); click(*entry(3))
    expect(rb'the session has ended', 'esser: Log out ended the session', 60)
    expect(PROMPT, 'esser: the shell prompt is back', 30)
    out = logfile('/var/log/startx.log')
    check('run /musl/winterm -e' in out and 'this needs a terminal' not in out and 'cannot' not in out, 'esser: startx.log has no complaint (no "needs a terminal", no "cannot")')

    pos[0], pos[1] = 512, 384                                        # (a new server puts the mouse in the middle again)
    for c in b'su\r': s.send(bytes([c])); time.sleep(0.03)             # /musl belongs to root: become root with the password of the test system
    expect(rb'Enter root password: ', 'su asks for the root password')
    for c in b'xyz\r': s.send(bytes([c])); time.sleep(0.03)
    PROMPT = rb'ulix\[\d+\]:[/\w]*# '
    expect(PROMPT, 'a root shell')
    check('autostart = panel' in run('cat /etc/startx.conf') and 'Failed' not in run('stat /bin/startx') and 'Failed' not in run('stat /musl/panel'), '/etc/startx.conf, /bin/startx and /musl/panel are on the disk')

    # ---------------------------------------------------------------------------------------------------------- 1. startx
    log = b''
    type_line('startx')
    expect(rb'the session is running', 'startx printed that the session is running', 60)
    d = wait_panel()
    dump('1-desktop')
    check(near(at(d, 500, SH - 20), PANEL, 3) and near(at(d, 900, SH - 5), PANEL, 3), 'the panel is at the bottom, in the dark panel colour %s' % (at(d, 500, SH - 20),))
    top, bot = at(d, 900, 100), at(d, 900, 600)
    check(not near(top, WALLPAPER) and not near(bot, WALLPAPER) and top != bot and bot[2] > top[2], 'the wallpaper is a gradient (top %s, lower %s), not the server colour' % (top, bot))
    check(count_colour(d, 0, SH - PH, 48, SH, ACCENT) > 30, 'the start button shows its icon in the accent colour')
    check(bright(d, 940, SH - PH + 2, SW, SH - 2) > 20, 'the clock text is drawn at the right end of the panel (%d bright pixels)' % bright(d, 940, SH - PH + 2, SW, SH - 2))
    check(bright(d, 880, SH - PH + 2, 940, SH - 2) > 20, 'the network and sound icons are drawn in the tray')
    check(all(bright(d, 12, 12 + 96 * i, 100, 12 + 96 * i + 84) > 60 for i in range(4)), 'four desktop icons with names are at the left')

    # ---------------------------------------------------------------------------------------------------------- 2. selecting icons
    d0 = dump()
    click(*icon_cell(2)); time.sleep(0.8)
    d1 = dump('2-selected')
    n = count_diff(d0, d1, 12, 12 + 96 * 2, 100, 12 + 96 * 2 + 88)
    check(n > 800, 'one click selects the icon "File Manager" (%d pixels changed)' % n)
    check(count_diff(d0, d1, 12, 12, 100, 100) < 200, 'and only that icon')
    click(600, 300); time.sleep(0.8)
    d2 = dump()
    check(count_diff(d0, d2, 12, 12 + 96 * 2, 100, 12 + 96 * 2 + 88) < 80, 'a click on the empty desktop selects nothing again')
    double_click(*icon_cell(2)); time.sleep(4)                    # the file manager
    key('alt-f4', 1.0); time.sleep(2)

    # ---------------------------------------------------------------------------------------------------------- 3. the start menu
    click(*START); time.sleep(1.2)
    d = dump('3-menu')
    check(near(at(d, 200, MENU_Y + 20), MENU, 3) and near(at(d, 240, SH - PH - 20), MENU, 3), 'the start button opens a menu above the panel (colour %s)' % (at(d, 200, MENU_Y + 20),))
    check(all(bright(d, 10, entry(i)[1] - 12, 240, entry(i)[1] + 12) > 40 for i in range(6)), 'six entries with icon and text')
    click(*START); time.sleep(1.2)
    d = dump()
    check(not near(at(d, 200, MENU_Y + 20), MENU, 3), 'a second click on the start button closes the menu (it toggles)')
    click(*START); time.sleep(1)
    click(*entry(1)); time.sleep(4)                                # Terminal = /musl/winterm
    d = dump('3-terminal')
    sx, sy = window_shift()                                        # new windows cascade: look for the title bar, not for a fixed pixel
    check(not near(at(d, 200, MENU_Y + 20), MENU, 3), 'the menu closed after the click')
    check(near(at(d, 190 + sx, 38 + sy), ACTIVE), 'the entry Terminal started a program: its window is there with the blue title bar of the focused window')
    check(count_colour(d, 52, SH - PH, 230, SH, HOVER) > 800 and count_colour(d, 52, SH - PH, 230, SH, ACCENT) > 100, 'the task list has a lit button with the blue line for it')
    wait_window_text(r'root@ulix\[\d+\]:\S*#', 'root: the window shows the prompt of root\'s shell')
    goto(600, 300)

    # ---------------------------------------------------------------------------------------------------------- 4. the task button
    click(100, SH - 20); goto(600, 300); time.sleep(1.5)
    d = dump('4-minimised')
    check(not near(at(d, 190 + sx, 38 + sy), ACTIVE) and not near(at(d, 190 + sx, 38 + sy), INACTIVE), 'a click on the button of the focused window minimises it')
    check(count_colour(d, 52, SH - PH, 230, SH, HOVER) < 300, 'its button is not lit any more')
    click(100, SH - 20); goto(600, 300); time.sleep(1.5)
    d = dump('4-restored')
    check(near(at(d, 190 + sx, 38 + sy), ACTIVE), 'a second click brings the window back, focused')
    key('alt-f4', 1.0); time.sleep(2.5)
    d = dump('4-closed')
    check(not near(at(d, 190 + sx, 38 + sy), ACTIVE) and count_colour(d, 52, SH - PH, 230, SH, HOVER) < 100, 'Alt+F4 closes the window and its task button goes')

    # ---------------------------------------------------------------------------------------------------------- 5. icon: Terminal; the clock popup
    double_click(*icon_cell(3)); time.sleep(4)
    sx, sy = window_shift()
    d = dump('5-icon-terminal')
    check(near(at(d, 190 + sx, 38 + sy), ACTIVE) or near(at(d, 218 + sx, 66 + sy), ACTIVE), 'a double click on the desktop icon Terminal starts the program too')
    key('alt-f4', 1.0); time.sleep(2.5)
    click(960, SH - 20); time.sleep(1.2)
    d = dump('5-clock')
    check(near(at(d, 900, SH - PH - 20), MENU, 3), 'a click on the clock opens a popup with the date')
    click(600, 300); time.sleep(1)
    click(*START); time.sleep(1)
    click(*entry(5)); time.sleep(1.5)
    d = dump('5-ask')
    check(near(at(d, 660, 420), MENU, 3) and near(at(d, 500, 250), WALLPAPER) is False, 'Shut down asks before it does anything (a popup in the middle of the screen)')
    click(600, 100); time.sleep(1)                                   # outside: cancels

    # ---------------------------------------------------------------------------------------------------------- 6. log out
    click(*START); time.sleep(1)
    click(*entry(3))
    expect(rb'the session has ended', 'Log out: startx ended the session and returned', 60)
    expect(PROMPT, 'the shell prompt is back', 30)
    time.sleep(2)
    d = dump('6-console')
    check(not near(at(d, 500, SH - 20), PANEL, 3), 'the panel is gone, the console is back')
    out = logfile('/var/log/startx.log')
    check(out.count('started /musl/winterm') >= 2, 'startx.log: /musl/winterm was started twice (menu and icon)')
    check('started /musl/files' in out and 'cannot' not in out, 'startx.log: the file manager was started, no complaint')
    check('panel: running: 1024 x 40' in out and 'desktop: running: 1024 x 768' in out, 'startx.log: panel and desktop are up')
    check('log out: SIGTERM to' in out, 'startx.log: the panel sent the signal')
    check('running /bin/poweroff' not in out, 'the cancelled question did not shut down')
    out = run('ps')
    check('panel' not in out and 'desktop' not in out and 'winsrv' not in out, 'no desktop program is left')

    # ---------------------------------------------------------------------------------------------------------- 7. supervision
    run('daemon /musl/startx')
    d = wait_panel()
    check(near(at(d, 500, SH - 20), PANEL, 3), 'a second session (startx as a daemon) comes up')
    out = logfile('/var/log/startx.log')
    pids = re.findall(r'/musl/panel started \(pid (\d+)\)', out)
    run('kill -9 %s' % pids[-1])
    time.sleep(5)
    d = wait_panel(10)
    out = logfile('/var/log/startx.log')
    check('/musl/panel ended (status 137), starting it again' in out and near(at(d, 500, SH - 20), PANEL, 3), 'a killed panel is started again and is back on the screen')
    spid = re.search(r'\n(\d+)\s', run('cat /var/run/winsrv.pid')).group(1)       # (not split()[-1]: that is the next prompt)
    run('kill -9 %s' % spid)
    time.sleep(5)
    d = dump('7-console')
    check(not near(at(d, 500, SH - 20), PANEL, 3), 'a killed server: the screen is the console again')
    out = logfile('/var/log/startx.log')
    check('the window server has ended' in out and 'the session has ended' in out, 'startx.log: the session ended by itself')
    out = run('ps')
    check('panel' not in out and 'desktop' not in out and 'winsrv' not in out and 'startx' not in out, 'no process of the session is left')
finally:
    qemu.kill(); qemu.wait()
print('desktop test: %s' % ('%d FAILED' % fails if fails else 'passed'))
sys.exit(1 if fails else 0)
