#!/usr/bin/env python3
"""The terminal window winterm (chapter "The Terminal Window", lit/winterm.nw; issue #89) on qemu's virt machine with ramfb, a USB keyboard and a USB mouse.

usage (in arm64/): python3 tools/winterm_test.py ulix-shell.bin disk.img      (serial port QEMU_PORT, default 47840; the monitor takes the next one)

winsrv and winterm are started as daemons from the login shell on the serial line. Keys go through the monitor (sendkey, the guest has the German layout: y and z are
swapped), the mouse too. The test READS THE TEXT OFF THE SCREEN DUMP: it knows the Terminus 8x16 bitmaps and finds the character of every 8x16 cell of the window.
What is checked: prompt; ls; Ctrl+C; cursor up (history); the size of the window (/musl/winsize), a new size after dragging the corner (100 x 30) and ls in it;
nano (if built) with cursor keys; scroll-back (Shift+PgUp); a second window with its own shell; closing a window ends its shell.
RAMFB_PNG=prefix keeps the screen dumps.
"""
import os, re, socket, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import screendump

kernel, disk = sys.argv[1:3]
PORT = int(os.environ.get('QEMU_PORT', 47840))
PROMPT = rb'ulix\[\d+\]:[/\w]*\$ '
STATUS = re.compile(rb'\x1b7\x1b\[25;1H\x1b\[0;97;4[14]m.{80}\x1b\[0m\x1b8', re.S)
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

def run (line):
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

# ------------------------------------------------------------------------------------------------------------------ reading text off the screen
def load_font ():
    """the Terminus 8x16 glyphs of ASCII: 16 bytes (one per line) -> character"""
    here = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(here, '..', '..', 'third_party', 'terminus', 'ter-u16n.bdf')
    glyphs, cp, rows, inbits = {}, None, [], False
    for line in open(path):
        t = line.split()
        if not t: continue
        if t[0] == 'ENCODING': cp = int(t[1])
        elif t[0] == 'BITMAP': rows, inbits = [], True
        elif t[0] == 'ENDCHAR':
            inbits = False
            if cp is not None and 0x20 <= cp < 0x7f: glyphs[bytes(rows)] = chr(cp)
        elif inbits: rows.append(int(t[0], 16))
    return glyphs
GLYPHS = load_font()

def dump (name=None):
    w, h, px = screendump.dump(m)
    if name and os.environ.get('RAMFB_PNG'): screendump.write_png('%s-%s.png' % (os.environ['RAMFB_PNG'], name), w, h, px)
    return w, h, px
def at (d, x, y): w, h, px = d; return tuple(px[3 * (y * w + x):3 * (y * w + x) + 3])

def text_of (d, ox, oy, cols, rows):
    """the characters of the cells (ox, oy = the top left pixel of the grid): a pixel is "set" if it is bright. Cells that are inverse (the cursor) are read as inverse."""
    w, h, px = d
    lines = []
    for r in range(rows):
        out = ''
        for c in range(cols):
            bits = []
            for y in range(16):
                b = 0
                for x in range(8):
                    p = 3 * ((oy + r * 16 + y) * w + ox + c * 8 + x)
                    b = b * 2 + (1 if px[p] + px[p + 1] + px[p + 2] > 300 else 0)
                bits.append(b)
            ch = GLYPHS.get(bytes(bits))
            if ch is None: ch = GLYPHS.get(bytes(255 - b for b in bits), '#') if sum(bits) > 16 * 128 else '?'   # the cursor block: swapped colours
            out += ch
        lines.append(out.rstrip())
    return lines

def screen (win, name=None, cols=80, rows=24):
    d = dump(name)
    return text_of(d, win[0] + BORDER, win[1] + TITLE, cols, rows)

def wait_text (win, pattern, what, cols=80, rows=24, seconds=40, name=None):
    end = time.time() + seconds
    while time.time() < end:
        lines = screen(win, None, cols, rows)
        if re.search(pattern, '\n'.join(lines)): screen(win, name, cols, rows); return check(True, what) and lines
        time.sleep(1)
    lines = screen(win, name, cols, rows)
    check(False, '%s -- screen was %r' % (what, [l for l in lines if l][-8:])); return None

# ------------------------------------------------------------------------------------------------------------------ keyboard and mouse
# The guest has the German layout; the monitor names the physical (US) keys.
SPECIAL = {' ': 'spc', '/': 'shift-7', '-': 'slash', '.': 'dot', '\n': 'ret', '=': 'shift-0', '_': 'shift-slash'}
def key (name, pause=0.3): mon('sendkey %s' % name, pause)
def type_text (text, pause=0.25):
    for c in text:
        if c in SPECIAL: k = SPECIAL[c]
        elif c == 'y': k = 'z'
        elif c == 'z': k = 'y'
        else: k = c
        key(k, pause)
def line (text): type_text(text); key('ret', 0.5)

pos = [512, 384]
def goto (x, y):
    dx, dy = x - pos[0], y - pos[1]
    while dx or dy:
        sx, sy = max(-100, min(100, dx)), max(-100, min(100, dy))
        mon('mouse_move %d %d' % (sx, sy), 0.12); dx -= sx; dy -= sy
    pos[0], pos[1] = x, y
    time.sleep(0.5)
def press (): mon('mouse_button 1', 0.4)
def release (): mon('mouse_button 0', 0.4)
def click (x, y): goto(x, y); press(); release(); time.sleep(0.3)
def drag (x, y, dx, dy):
    goto(x, y); press()
    for i in range(1, 6): mon('mouse_move %d %d' % (dx // 5, dy // 5), 0.2)
    pos[0], pos[1] = x + dx // 5 * 5, y + dy // 5 * 5
    time.sleep(0.5); release()

def shells ():
    """the number of /bin/sh processes in the process list (the console's shell and one per window)"""
    return len(re.findall(r'/bin/sh|\bsh\b', run('ps')))

try:
    expect(rb'Screen: 1024x768', 'the kernel found ramfb')
    expect(PROMPT, 'a shell prompt', 240)
    etc = run('ls /etc')
    marker = [w for w in etc.split() if re.fullmatch(r'[a-z]{4,}', w)][0]     # some file name of /etc to look for in the window
    ps0 = run('ps'); print('--- ps before:', ps0.replace('\r\n', ' | ')[:300])
    sh0 = shells()

    run('daemon -p /var/run/winsrv.pid /musl/winsrv -l /tmp/winsrv.log')
    time.sleep(8)
    run('daemon /musl/winterm')
    W1 = (40, 30)
    wait_text(W1, r'\$', 'window 1: the shell prints its prompt in the terminal window', name='1-prompt', seconds=90)

    # ---- ls
    line('ls /etc')
    wait_text(W1, re.escape(marker), 'ls /etc: the name "%s" appears in the window' % marker, name='2-ls')
    # ---- Ctrl+C
    line('/musl/winsize -w')                                   # a program that waits for Return
    time.sleep(2); key('ctrl-c', 1.0)
    line('ls /')
    wait_text(W1, r'(?s)\n.*bin.*\n', 'after Ctrl+C the shell runs the next command (ls / shows bin)', name='3-ctrlc')
    # ---- cursor up: the history of the shell
    line('ls /etc')
    time.sleep(2)
    key('up', 0.5); key('ret', 1.5)
    time.sleep(3)
    after = '\n'.join(screen(W1, '4-history')).count(marker)
    check(after >= 2, 'cursor up and Return repeat "ls /etc": the name is on the screen twice (%d)' % after)
    # ---- the size
    line('/musl/winsize')
    wait_text(W1, r'winsize: 24 x 80', 'TIOCGWINSZ in the window says 24 x 80', name='5-size')

    # ---- resize by dragging the corner: 640x384 -> 800x480 = 100 x 30
    cx, cy = W1[0] + 648 - 4, W1[1] + 414 - 4
    drag(cx, cy, 165, 100)
    time.sleep(4)
    line('/musl/winsize')
    wait_text(W1, r'winsize: 30 x 100', 'after dragging the corner the program sees 30 x 100', cols=100, rows=30, name='6-resized')
    # ---- ls in the wide window: one line of 100 characters must not be broken at column 80
    line('ls /bin')
    time.sleep(4)
    lines = screen(W1, '7-lsbin', 100, 30)
    check(max(len(l) for l in lines) > 82, 'ls /bin in the wide window uses more than 80 columns (longest line %d)' % max(len(l) for l in lines))

    # ---- nano with cursor keys (only if the disk has it)
    if 'nano' in run('ls /bin'):
        line('nano /etc/hosts')
        wait_text(W1, r'GNU nano', 'nano draws its screen in the window of 100 x 30', cols=100, rows=30, name='8-nano')
        before = screen(W1, None, 100, 30)
        for _ in range(3): key('down', 0.4)
        key('right', 0.4); key('x', 0.4)
        after = screen(W1, '8-nano-typed', 100, 30)
        check(before != after, 'cursor keys and typing change the nano screen')
        key('ctrl-x', 1.0)
        key('n', 1.0)                                          # "Save modified buffer?" -> No (in the German layout n is n)
        wait_text(W1, r'\$', 'leaving nano gives the shell prompt back', cols=100, rows=30, name='8-nano-left')
    else:
        print('  skip: nano is not on the disk')

    # ---- scroll-back
    line('ls /bin')
    time.sleep(3)
    live = screen(W1, None, 100, 30)
    for _ in range(3): key('shift-pgup', 0.6)
    time.sleep(2)
    back = screen(W1, '9-scrollback', 100, 30)
    check(back != live, 'Shift+Page Up shows older lines (the screen differs)')
    key('shift-pgdn', 0.6); key('shift-pgdn', 0.6); key('shift-pgdn', 0.6); key('shift-pgdn', 0.6)
    time.sleep(2)
    check(screen(W1, None, 100, 30) == live, 'Shift+Page Down brings the live screen back')

    # ---- a second window with its own shell
    run('daemon /musl/winterm')
    W2 = (68, 58)
    wait_text(W2, r'\$', 'window 2: a second shell prints its prompt', name='10-second', seconds=60)
    line('cd /tmp')
    wait_text(W2, r':/tmp\$', 'window 2: cd /tmp changes the prompt of this shell', name='10-cd')
    check(sh0 + 2 <= shells(), 'two more shells are running (%d -> %d)' % (sh0, shells()))
    # ---- closing window 2 (the close button is at the right end of the title bar) ends its shell
    n2 = shells()
    cxb = W2[0] + 631
    click(cxb, W2[1] + 13)
    time.sleep(6)
    check(shells() == n2 - 1, 'closing window 2 ends its shell (%d -> %d)' % (n2, shells()))
    # ---- the shell ends by itself: exit closes window 1
    click(W1[0] + 300, W1[1] + 300)
    line('exit')
    time.sleep(6)
    check(shells() == sh0, 'exit in window 1 closes it: no shell is left (%d)' % shells())
    goto(800, 600)
    d = dump('11-closed')
    check(at(d, W1[0] + 300, W1[1] + 300) == at(d, 950, 740), 'the place of window 1 shows the wallpaper again')
finally:
    qemu.kill()
print('winterm-test: %d check(s) failed' % fails)
sys.exit(1 if fails else 0)
