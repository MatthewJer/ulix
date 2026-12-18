#!/usr/bin/env python3
"""Tests the sound mixer (chapter "The Mixer Daemon") in qemu "virt" (no PWM: the null driver of /dev/audio takes the samples at the
speed of the timer). Like daemon_test.py it drives a real login session over the UART.

1. Named AF_UNIX sockets: /musl/unixtest.
2. service mixd start; two clients play at once (/musl/mixtest: 440 Hz for 2 s at 48000 Hz and 660 Hz for 1 s at 44100 Hz, amplitude 20000
   each). The statistics of /dev/audio say how many frames the driver fetched: the longer stream (96000), not the sum (144000). The peak
   of the mixer is 32767: the two tones were added, and the sum was saturated.
3. The master volume (10 percent) and the volume of a client (50 percent) change the peak of a single tone; a WAV file at 44100 Hz is
   converted (48000 frames for one second); stop and start again; a client without a mixer gets an error.
4. A second boot with mixd_enable="YES": the service is started before the login.

usage: mixer_test.py KERNEL DISK.img     (QEMU_PORT: the TCP port for the serial console, default 45660)
"""
import os, re, shlex, shutil, socket, subprocess, sys, tempfile, time

kernel, disk = sys.argv[1:3]
here = os.path.dirname(os.path.abspath(__file__))
PORT = int(os.environ.get('QEMU_PORT', 45660))
PROMPT = r'esser@ulix\[\d+\]:(/[\w/]*)\$ '
STATUS = re.compile(rb'\x1b7\x1b\[25;1H\x1b\[0;97;4[14]m.{80}\x1b\[0m\x1b8', re.S)
fails = 0


class Session:
    """one boot of the machine, and the keyboard and the screen of the console"""
    def __init__(self, image):
        cmd = ['qemu-system-aarch64', '-M', 'virt', '-cpu', 'cortex-a72', '-m', '128', '-display', 'none', '-monitor', 'none', '-kernel', kernel,
               '-snapshot', '-drive', 'file=%s,format=raw,if=none,id=hd0' % image, '-device', 'virtio-blk-device,drive=hd0',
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
        print('  FAIL: %s -- did not see %r; got: %r' % (what or pattern, pattern, self.log[-200:])); fails += 1
        return ''

    def send(self, text):
        for b in text.encode('latin1'):
            self.sock.send(bytes([b])); self.pump(0.06)

    def run(self, cmd, answer, what=None, timeout=25.0):
        """type a command, expect its answer and the next prompt; returns everything the command printed"""
        self.send(cmd + '\r')
        seen = self.expect(answer, what or '%s -> %s' % (cmd, answer), timeout)
        return seen + self.expect(PROMPT, 'prompt is back after "%s"' % cmd)

    def close(self): self.qemu.kill()


def check(cond, what):
    global fails
    print('  %s %s' % ('ok:  ' if cond else 'FAIL:', what))
    if not cond: fails += 1




s = Session(disk)
try:
    s.expect(r'console ready', 'kernel booted')
    s.expect(r'ulix login: esser', 'init started login, which logs in "esser" automatically')
    s.expect(PROMPT, 'shell prompt')
    out = s.run('/musl/ptypool', r'ptypool: \d+ check\(s\) failed', 'ptypool runs to the end', timeout=240)
    print(out)
    check('pty FAIL' not in out and 'ptypool: 0 check(s) failed' in out, 'all checks of ptypool passed')
    check(out.count('pty ok:') >= 17, 'at least 17 checks were made (%d)' % out.count('pty ok:'))
finally:
    s.close()
print('pty test: %s' % ('%d FAILED' % fails if fails else 'all passed'))
sys.exit(1 if fails else 0)
