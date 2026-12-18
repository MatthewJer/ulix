#!/usr/bin/env python3
"""Tests wifisetup and wifid (chapter "Setting up Wi-Fi") in qemu "virt" with the fake Wi-Fi driver (kernel command line "wifi=fake").

The machine has a network card (virtio, behind qemu's user-mode network) and the command line "wired=down ip=dhcp": the cable counts as unplugged,
so the fake Wi-Fi card becomes the active interface after a join, and DHCP runs through it (the fake borrows the frames of the virtio card; see section
"The fake driver" of the chapter). Like mixer_test.py this drives a real login session over the UART, as a person would.

First boot, as user esser and as root (su):
  - a user that is not root is refused (wifisetup -l), but may ask for the state (-i)
  - wifisetup -l lists the four made-up networks, strongest first, WPA3 as "not supported"
  - the interactive list: arrow keys and j/k move the selection, Enter on Ulix-Test asks for the key (it is not echoed), a wrong key fails after a
    short wait and nothing is written, the right key joins, writes /etc/wifi.conf with mode 0600, and an address comes from DHCP on fake0; ping works through it
  - wifisetup -s: an open network, WPA3 refused, a wrong key, a key of the wrong length, a hidden network that does not exist; the file has the lines of
    the networks that worked (a second join of the same name replaces its line)
Reboot (the same qemu, the same disk): without any input wifid joins the strongest network of the file; wifisetup -d makes the card leave, and wifid joins again.

usage: wifisetup_test.py KERNEL DISK.img     (QEMU_PORT: the TCP port for the serial console, default 47550)
"""
import os, re, socket, subprocess, sys, time

kernel, disk = sys.argv[1:3]
PORT = int(os.environ.get('QEMU_PORT', 47550))
PROMPT = r'esser@ulix\[\d+\]:(/[\w/]*)\$ '
ROOT = r'root@ulix\[\d+\]:(/[\w/]*)# '
STATUS = re.compile(rb'\x1b7\x1b\[25;1H\x1b\[0;97;4[14]m.{80}\x1b\[0m\x1b8', re.S)
ANSI = re.compile(r'\x1b\[[0-9;?]*[A-Za-z]')
UP, DOWN = '\x1b[A', '\x1b[B'
fails = 0


class Session:
    """one boot of the machine (it may reboot itself), the keyboard and the screen of the console"""
    def __init__(self, image):
        cmd = ['qemu-system-aarch64', '-M', 'virt', '-cpu', 'cortex-a72', '-m', '128', '-display', 'none', '-monitor', 'none', '-kernel', kernel,
               '-snapshot', '-drive', 'file=%s,format=raw,if=none,id=hd0' % image, '-device', 'virtio-blk-device,drive=hd0',
               '-netdev', 'user,id=n0', '-device', 'virtio-net-device,netdev=n0', '-append', 'wifi=fake wired=down ip=dhcp',
               '-serial', 'tcp:127.0.0.1:%d,server=on,wait=on' % PORT]
        self.qemu = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.sock = None
        for _ in range(100):
            try: self.sock = socket.create_connection(('127.0.0.1', PORT)); break
            except OSError: time.sleep(0.1)
        if not self.sock: self.qemu.kill(); sys.exit('cannot connect to qemu')
        self.sock.settimeout(0.2)
        self.log, self.carry = b'', b''

    def feed(self, data):                      # (the status line of the console is not part of the text that is checked)
        data = STATUS.sub(b'', self.carry + data); self.carry = b''
        i = data.rfind(b'\x1b7')
        if i >= 0 and len(data) - i < 110 and b'\x1b8' not in data[i:]: self.carry = data[i:]; data = data[:i]
        self.log += data

    def pump(self, seconds):
        end = time.time() + seconds
        while time.time() < end:
            try:
                data = self.sock.recv(4096)
                if data: self.feed(data)
            except socket.timeout: pass

    def expect(self, pattern, what=None, timeout=25.0):
        global fails
        start = time.time()
        while time.time() - start < timeout:
            self.pump(0.1)
            m = re.search(pattern.encode(), self.log, re.S)
            if m:
                seen = self.log[:m.end()]; self.log = self.log[m.end():]
                print('  ok:   %s' % (what or pattern)); return seen.decode('latin1')
        print('  FAIL: %s -- did not see %r; got: %r' % (what or pattern, pattern, self.log[-300:])); fails += 1
        return ''

    def send(self, text):
        for b in text.encode('latin1'):
            self.sock.send(bytes([b])); self.pump(0.06)

    def key(self, seq):
        """a key that sends an escape sequence: the terminal sends all its bytes at once (wifisetup tells a lone Esc from it by the next byte being there)"""
        self.sock.send(seq.encode('latin1')); self.pump(0.4)

    def run(self, cmd, answer, what=None, timeout=25.0, prompt=PROMPT):
        """type a command, expect its answer and the next prompt; returns everything the command printed"""
        self.send(cmd + '\r')
        seen = self.expect(answer, what or '%s -> %s' % (cmd, answer), timeout)
        return seen + self.expect(prompt, 'prompt is back after "%s"' % cmd)

    def close(self): self.qemu.kill()


def check(cond, what):
    global fails
    print('  %s %s' % ('ok:  ' if cond else 'FAIL:', what))
    if not cond: fails += 1


def plain(text): return ANSI.sub('', text).replace('\r', '')


def wait_status(s, pattern, what, tries=12, prompt=ROOT):
    """ask wifisetup -i until the answer matches (the daemon and the network thread work in the background)"""
    for _ in range(tries):
        s.send('/musl/wifisetup -i\r')
        out = s.expect(prompt, 'the answer of wifisetup -i', 25)
        if re.search(pattern, out, re.S):
            print('  ok:   %s' % what); return out
        s.pump(3)
    print('  FAIL: %s -- last answer: %r' % (what, out[-300:])); global fails; fails += 1
    return out


def login_root(s):
    s.expect(PROMPT, 'shell prompt')
    s.send('su\r')
    s.expect('Enter root password: ', 'su asks for the root password')
    s.send('xyz\r')
    s.expect(ROOT, 'a root shell')


# ---- first boot
s = Session(disk)
try:
    s.expect(r'wifi: the fake Wi-Fi driver is on', 'the kernel registered the fake driver (wifi=fake)')
    s.expect(r'ulix login: esser', 'init started login, which logs in "esser" automatically', timeout=60)
    s.expect(PROMPT, 'shell prompt')

    s.run('/musl/wifisetup -l', r'only root may set up Wi-Fi', 'a user that is not root may not scan')
    out = s.run('/musl/wifisetup -i', r'address:', 'a user may ask for the state')
    check('joined: no (fake0)' in out and 'country: DE' in out, 'the state: not joined, the driver is fake0, the country is DE (rc.conf)')

    s.send('su\r')
    s.expect('Enter root password: ', 'su asks for the root password')
    s.send('xyz\r')
    s.expect(ROOT, 'a root shell')

    out = s.run('/musl/wifisetup -l', r'4 networks', 'wifisetup -l: four networks', timeout=40, prompt=ROOT)
    lines = [l for l in plain(out).split('\n') if 'dBm' in l]
    check(len(lines) == 4 and 'Ulix-Test' in lines[0] and 'Cafe-Open' in lines[1] and 'Nachbar' in lines[2] and 'Buero-WPA3' in lines[3], 'sorted by signal, the strongest first')
    check('-48 dBm' in lines[0] and 'WPA2' in lines[0] and 'open' in lines[1] and 'not supported' in lines[3], 'signal, protection, WPA3 is "not supported"')
    out = s.run('/musl/wifisetup -i', r'address:', 'the state before the join', prompt=ROOT)
    check('joined: no' in out and 'traffic: vioif0' in out, 'not joined, the traffic goes through the card with the "cable"')

    # ---- the list, as a person uses it
    s.send('/musl/wifisetup\r')
    out = s.expect(r'needs a key', 'the list appears', timeout=40)
    text = plain(out)
    check('Wi-Fi setup (country DE)  4 networks found' in text, 'the title says the country and the number')
    check(re.search(r'> +1 \* +Ulix-Test +\[####\] +-48 dBm +ch +6 +WPA2', text) is not None, 'the first line is selected (>), with a lock mark, four bars, the signal and the channel')
    check('\x1b[7m' in out, 'the selected line is in reverse video')
    s.key(DOWN)
    out = plain(s.expect(r'needs a key', 'Down moves the selection'))
    check(re.search(r'> +2 +Cafe-Open', out) is not None and re.search(r'> +1 ', out) is None, 'the second line is selected now')
    s.send('j'); out = plain(s.expect(r'needs a key', 'j moves down'))
    check(re.search(r'> +3 \* +Nachbar', out) is not None, 'the third line (Nachbar) is selected')
    s.key(UP); s.expect(r'needs a key', 'Up')
    s.send('k'); out = plain(s.expect(r'needs a key', 'k moves up'))
    check(re.search(r'> +1 \* +Ulix-Test', out) is not None, 'back on the first line')
    s.send('4'); out = plain(s.expect(r'needs a key', 'the digit 4 selects the fourth line'))
    s.send('\r')
    out = plain(s.expect(r'Press a key', 'Enter on the WPA3 network'))
    check('cannot handle' in out, 'WPA3 is refused with a text')
    s.send(' ')
    s.expect(r'needs a key', 'the list is back')
    s.send('1')
    s.expect(r'needs a key', 'select the first line')
    s.send('\r')
    s.expect(r'Key for Ulix-Test \(nothing is shown, Esc: back\): ', 'Enter asks for the key')
    s.send('wrongkey1')
    s.pump(0.5)
    check(b'wrongkey1' not in s.log and b'wrongkey' not in s.log, 'the key is not shown while it is typed')
    s.send('\r')
    out = plain(s.expect(r'Could not join Ulix-Test: wrong key', 'a wrong key: the join fails (after two seconds)', timeout=30))
    s.expect(r'Press a key', 'asks for a key')
    s.send(' ')
    s.expect(r'needs a key', 'the list is back after the failure')
    s.send('\r')
    s.expect(r'Key for Ulix-Test', 'Enter on the first line again')
    s.send('secret123\r')
    out = plain(s.expect(r'Address [\d.]+ on fake0 \(from DHCP\)', 'the right key: joined, saved, an address from DHCP on fake0', timeout=60))
    check('Joined Ulix-Test.' in out and 'Saved in /etc/wifi.conf (mode 0600)' in out, 'the program says: joined, saved')
    s.expect(r'Press a key', 'asks for a key')
    s.send('x')
    s.expect(ROOT, 'the program ends, the shell is back')

    out = s.run('cat /etc/wifi.conf', r'psk', 'the file has the network', prompt=ROOT)
    check(out.count('network ssid=') == 1 and 'network ssid="Ulix-Test" psk="secret123"' in out, 'exactly one line: the network that worked (the wrong key was never written)')
    out = s.run('stat /etc/wifi.conf', r'uid/gid', 'stat of the file', prompt=ROOT)
    check(re.search(r'mode:\s+100600', out) is not None, 'mode 0600 (%s)' % re.sub(r'\s+', ' ', plain(out))[:160])
    out = s.run('/musl/wifisetup -i', r'address:', 'state after the join', prompt=ROOT)
    check('joined: Ulix-Test (-48 dBm, channel 6) on fake0' in out and 'traffic: fake0' in out and re.search(r'address: [\d.]+ \(DHCP\)', out) is not None,
          'joined, the traffic goes through fake0 (the active interface switched), the address came from DHCP')
    out = s.run('ifconfig', r'fake0', 'ifconfig shows the interface fake0', prompt=ROOT)
    out = s.run('ping -c 1 10.0.2.2', r'(bytes from|reply from|ttl|1 received|alive)', 'ping the router through the Wi-Fi interface', timeout=30, prompt=ROOT)

    # ---- the options (no list)
    out = s.run('/musl/wifisetup -s Cafe-Open', r'Address|The cable|No address', 'an open network: no key needed', timeout=60, prompt=ROOT)
    check('Joined Cafe-Open.' in out and 'Saved in /etc/wifi.conf' in out, 'joined and saved')
    out = s.run('cat /etc/wifi.conf', r'open', 'the file', prompt=ROOT)
    check(out.count('network ssid=') == 2 and 'network ssid="Cafe-Open" open' in out, 'two lines now, the second one is open')
    out = s.run('/musl/wifisetup -s Buero-WPA3 -k password123', r'cannot handle', 'WPA3 is refused', timeout=40, prompt=ROOT)
    out = s.run('/musl/wifisetup -s Nachbar -k wrongwrong', r'Could not join Nachbar: wrong key', 'wrong key for another network', timeout=40, prompt=ROOT)
    out = s.run('/musl/wifisetup -s Nachbar -k short', r'(wrong length|8 to 63)', 'a key of the wrong length is refused by the kernel', timeout=40, prompt=ROOT)
    out = s.run('/musl/wifisetup -s Nachbar', r'needs a key', 'a protected network without -k', timeout=40, prompt=ROOT)
    out = s.run('/musl/wifisetup -s Nowhere -k password123 -H', r'Could not join Nowhere', 'a hidden network that is not there', timeout=40, prompt=ROOT)
    out = s.run('cat /etc/wifi.conf', r'open', 'the file after the failures', prompt=ROOT)
    check(out.count('network ssid=') == 2 and 'Nachbar' not in out and 'Nowhere' not in out, 'still two lines: failures write nothing')
    out = s.run('/musl/wifisetup -s Nachbar -k nachbarschaft', r'Address|The cable|No address', 'the right key for Nachbar', timeout=60, prompt=ROOT)
    out = s.run('/musl/wifisetup -s Ulix-Test -k secret123', r'Address|The cable|No address', 'back to Ulix-Test (replaces its line)', timeout=60, prompt=ROOT)
    out = s.run('cat /etc/wifi.conf', r'Nachbar', 'the file', prompt=ROOT)
    check(out.count('network ssid=') == 3 and out.count('Ulix-Test') == 1, 'three networks, Ulix-Test once (its line was replaced, not added)')
    s.pump(0.5)
    check(b'EXCEPTION' not in s.log and b'killed:' not in s.log, 'no kernel exception, no process killed by a fault')

    # ---- reboot: the daemon joins by itself
    s.send('reboot\r')
    s.expect(r'Rebooting', 'reboot', timeout=30)
    s.expect(r'wifi: the fake Wi-Fi driver is on', 'the kernel is up again, no state is left in the card', timeout=60)
    s.expect(r'ulix login: esser', 'login again', timeout=60)
    s.expect(PROMPT, 'shell prompt')
    s.send('su\r')
    s.expect('Enter root password: ', 'su')
    s.send('xyz\r')
    s.expect(ROOT, 'a root shell')
    out = s.run('service wifid status', r'wifid is running', 'wifid was started by the boot (wifi_enable="YES" in rc.conf)', prompt=ROOT)
    out = wait_status(s, r'joined: Ulix-Test \(-48 dBm, channel 6\) on fake0', 'after the reboot wifid joined the strongest known network without being asked', tries=14)
    out = wait_status(s, r'traffic: fake0.*address: [\d.]+ \(DHCP\)', 'and the address came from DHCP on fake0', tries=10)

    # ---- the daemon can be stopped and started
    out = s.run('service wifid stop', r'Stopped wifid', 'service wifid stop', prompt=ROOT)
    out = s.run('/musl/wifisetup -d', r'left the network', 'wifisetup -d: the card leaves the network', prompt=ROOT)
    out = s.run('/musl/wifisetup -i', r'address:', 'the state', prompt=ROOT)
    check('joined: no' in out, 'not joined')
    s.pump(14)
    out = s.run('/musl/wifisetup -i', r'address:', 'the state, more than one interval later', prompt=ROOT)
    check('joined: no' in out, 'still not joined: nobody is there to join (the daemon is stopped)')
    out = s.run('service wifid start', r'Starting wifid', 'service wifid start', prompt=ROOT)
    out = wait_status(s, r'joined: Ulix-Test', 'the first round of the new daemon joins at once', tries=10)

    # ---- the connection is lost: wifid joins again
    out = s.run('/musl/wifisetup -d', r'left the network', 'wifisetup -d: the card leaves the network (like a lost access point)', prompt=ROOT)
    out = wait_status(s, r'joined: Ulix-Test', 'within the interval of wifid the connection is back (nobody else joins)', tries=14)
    out = wait_status(s, r'traffic: fake0.*address: [\d.]+ \(DHCP\)', 'and DHCP asked again on the interface', tries=10)
    s.pump(0.5)
    check(b'EXCEPTION' not in s.log and b'killed:' not in s.log, 'no kernel exception, no process killed by a fault')
finally:
    s.close()

print('wifisetup test: %s' % ('all passed' if not fails else '%d FAILED' % fails))
sys.exit(1 if fails else 0)
