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

usage: mixer_test.py KERNEL DISK.img     (QEMU_PORT: the TCP port for the serial console, default 45240)
"""
import os, re, shlex, shutil, socket, subprocess, sys, tempfile, time

kernel, disk = sys.argv[1:3]
here = os.path.dirname(os.path.abspath(__file__))
PORT = int(os.environ.get('QEMU_PORT', 45240))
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




def number(text, pattern):
    m = re.search(pattern, text)
    return int(m.group(1)) if m else -1


def audio_frames(s):                           # frames that the driver has fetched since the boot (the statistics of /dev/audio)
    return number(s.run('/musl/mixctl audio', r'\d+ frames played since boot', 'mixctl audio'), r'(\d+) frames played since boot')


def look(s):                                   # the status of the mixer: frames mixed, peak (the peak is the maximum since the last look)
    out = s.run('/musl/mixctl', r'peak \d+', 'mixctl: the status of the mixer')
    return number(out, r'(\d+) frames mixed'), number(out, r'peak (\d+)'), out


# ---- first boot
s = Session(disk)
try:
    s.expect(r'console ready', 'kernel booted')
    s.expect(r'ulix login: esser', 'init started login, which logs in "esser" automatically')
    s.expect(PROMPT, 'shell prompt')

    out = s.run('/musl/unixtest', r'bound again after the close|user FAIL', 'unixtest runs', timeout=90)
    check(out.count('user ok:') == 21 and 'user FAIL' not in out, 'named AF_UNIX sockets: all 21 checks of unixtest passed')
    s.run('/musl/mixctl', r'the mixer does not run', 'without the daemon, mixctl says so')
    s.run('/musl/play -m -t 440 1', r'cannot play through the mixer', 'and so does play -m')

    s.run('service mixd status', r'mixd is not running', 'mixd is a service, and it is not running')
    out = s.run('service mixd start', r'Starting mixd \(pid \d+\)', 'service mixd start')
    s.pump(3)
    frames0, peak0, out = look(s)
    check('48000 Hz, master 100%' in out and frames0 == 0 and peak0 == 0, 'the mixer runs at 48000 Hz, nothing has been mixed')
    played0 = audio_frames(s)

    # two clients at once
    out = s.run('/musl/mixtest', r'after they have closed|user FAIL', 'mixtest: two clients at the same time, refusals, the places are free again', timeout=120)
    check(out.count('user ok:') == 7 and 'user FAIL' not in out, 'all 7 checks of mixtest passed')
    s.pump(3)
    frames1, peak1, out = look(s)
    played1 = audio_frames(s)
    print('  (mixed %d frames, the driver fetched %d, peak %d)' % (frames1, played1 - played0, peak1))
    check(96000 <= frames1 <= 97200, 'the mixer made as many frames as the longer stream (96000), not the sum (144000): %d' % frames1)
    check(96000 <= played1 - played0 <= 97200, '/dev/audio fetched exactly these frames, no silence was made up: %d' % (played1 - played0))
    check(peak1 == 32767, 'the two tones were added and the sum was saturated: peak %d' % peak1)

    # the volumes
    s.run('/musl/mixctl master 10', r'master 10%', 'master volume 10 percent')
    s.run('/musl/play -m -t 440 1', r'sent to the mixer', 'one tone (amplitude 8000) through the mixer')
    s.pump(2)
    frames2, peak2, out = look(s)
    check(700 <= peak2 <= 810, 'master 10 percent: the peak is 800, not 8000: %d' % peak2)
    check(47990 <= frames2 - frames1 <= 48010, 'one second at 48000 Hz is 48000 frames: %d' % (frames2 - frames1))
    s.run('/musl/mixctl master 100', r'master 100%', 'master volume back to 100 percent')
    s.run('/musl/play -m -v 50 -t 440 1', r'sent to the mixer', 'the same tone with the volume 50 percent of the client')
    s.pump(2)
    frames3, peak3, out = look(s)
    check(3900 <= peak3 <= 4010, 'client volume 50 percent: the peak is 4000: %d' % peak3)
    s.run('/musl/play -m -w /tmp/chord.wav', r'sent to the mixer', 'a WAV file of one second at 44100 Hz through the mixer')
    s.pump(2)
    frames4, peak4, out = look(s)
    check(47990 <= frames4 - frames3 <= 48010, 'the mixer converted 44100 frames to 48000: %d' % (frames4 - frames3))
    s.run('/musl/mixctl volume 77 50', r'refused', 'the volume of a client that does not exist is refused')

    # stop and start again
    s.run('service mixd stop', r'Stopped mixd', 'service mixd stop (SIGTERM)')
    s.run('/musl/play -m -t 440 1', r'cannot play through the mixer', 'no mixer: play -m gives the error')
    s.run('service mixd start', r'Starting mixd \(pid \d+\)', 'start again: the name of the socket was free again')
    s.pump(3)
    s.run('/musl/mixctl', r'mixd: 48000 Hz', 'the second mixer answers')
    s.run('service mixd stop', r'Stopped mixd', 'stop')
    s.pump(0.5)
    check(b'EXCEPTION' not in s.log and b'killed:' not in s.log, 'no kernel exception, no process killed by a fault')
finally:
    s.close()

# ---- second boot: rc.conf switches the mixer on
tmp = tempfile.mkdtemp()
on = os.path.join(tmp, 'on.img')
shutil.copy(disk, on)
conf = os.path.join(tmp, 'rc.conf')
open(conf, 'w').write('# mixd on\nmixd_enable="YES"\n')
subprocess.run([sys.executable, os.path.join(here, 'minix_add.py'), on, '/etc/rc.conf=' + conf], check=True, stdout=subprocess.DEVNULL)
s = Session(on)
try:
    s.expect(r'Starting mixd \(pid \d+\)', 'at boot the kernel ran "service -a start": mixd was started before login', timeout=60)
    s.expect(r'ulix login: esser', 'the login appears afterwards')
    s.expect(PROMPT, 'shell prompt')
    s.pump(2)
    s.run('/musl/mixctl', r'mixd: 48000 Hz', 'the mixer that the boot started answers')
    s.run('/musl/play -m -t 440 1', r'sent to the mixer', 'and plays a tone')
finally:
    s.close()
    shutil.rmtree(tmp, ignore_errors=True)

print('mixer test: %s' % ('all passed' if not fails else '%d FAILED' % fails))
sys.exit(1 if fails else 0)
