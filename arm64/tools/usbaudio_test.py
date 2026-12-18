#!/usr/bin/env python3
"""Sound from a USB device (chapters "USB" and "Sound"): qemu's usb-audio is plugged in and pulled out through the monitor, and qemu's
"wav" audio backend writes every frame that the device receives into a file, which is compared with what the program played.

  1. no device: /dev/audio uses the null driver
  2. device plugged in: /musl/play (sine tones, 3 s at 48 kHz) goes to the device; the WAV file of qemu holds exactly the frames that play
     wrote (left only, right only, both). qemu's device has a volume control that is not at its maximum (about 0.94), so the comparison is made
     after scaling by the gain that fits best; what is left is at most 4 (the host's sin() differs from musl's in the last bit, and rounding)
  3. device pulled out: the next sound falls back to the null driver
  4. a 44100 Hz file on a device that has 48000 Hz only: the driver repeats frames; length and pitch of the four notes are checked
  5. device pulled out during a sound: the rest goes to the null driver, what arrived at the device is the beginning of the sound

Serial line and monitor are Unix sockets in a temporary directory (no TCP port can collide with another test).
usage: usbaudio_test.py KERNEL.bin DISK.img        (needs numpy)
"""
import os, re, socket, subprocess, sys, tempfile, time
import numpy as np

kernel, disk = sys.argv[1:3]
tmp = tempfile.mkdtemp(prefix='ulixusbaudio')
wav = [os.path.join(tmp, 'out%d.wav' % i) for i in (1, 2, 3)]

cmd = ['qemu-system-aarch64', '-M', 'virt', '-cpu', 'cortex-a72', '-m', '128', '-display', 'none', '-kernel', kernel, '-snapshot',
       '-append', 'debug=usb',
       '-drive', 'file=%s,format=raw,if=none,id=hd0' % disk, '-device', 'virtio-blk-device,drive=hd0',
       '-device', 'qemu-xhci,id=xhci']
for i in range(3):     # one file for every time the device is plugged in (qemu starts a file anew when the voice is opened)
    cmd += ['-audiodev', 'wav,id=snd%d,path=%s,out.frequency=48000,out.channels=2,out.format=s16' % (i + 1, wav[i])]
cmd += ['-serial', 'unix:%s/serial,server=on,wait=on' % tmp, '-monitor', 'unix:%s/monitor,server=on,wait=off' % tmp]
qemu = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def connect(name):
    for _ in range(100):
        try:
            s = socket.socket(socket.AF_UNIX); s.connect(os.path.join(tmp, name)); s.settimeout(0.1); return s
        except OSError:
            s.close(); time.sleep(0.1)
    qemu.kill(); sys.exit('cannot connect to qemu')

serial = connect('serial')
monitor = connect('monitor')
log = b''
history = b''                                       # everything that expect() has used up
fails = 0

def pump(seconds):
    global log
    end = time.time() + seconds
    while True:
        for s in (serial, monitor):
            try:
                data = s.recv(4096)
                if s is serial: log += data
            except socket.timeout:
                pass
        if time.time() >= end: return

def check(cond, what):
    global fails
    print('  %s %s' % ('ok:  ' if cond else 'FAIL:', what))
    if not cond: fails += 1
    return cond

def expect(pattern, what, timeout=25.0):
    global log, history
    start = time.time()
    while time.time() - start < timeout:
        pump(0.1)
        m = re.search(pattern.encode(), log)
        if m:
            history += log[:m.end()]; log = log[m.end():]; print('  ok:   ' + what); return m
    print('  FAIL: %s (no %r; got %r)' % (what, pattern, log[-600:]))
    global fails
    fails += 1
    return None

def hmp(command):
    monitor.send((command + '\n').encode()); pump(0.3)

def serial_send(text):
    for b in text.encode():
        serial.send(bytes([b])); pump(0.03)

DONE = r'play: done, (\d+) Hz, (\d+) frames since boot, (\d+) underruns, (USB|null driver)'

def play(args, what, timeout=40.0):                  # runs /musl/play and returns the match of its last line
    serial_send('/musl/play %s\r' % args)
    return expect(DONE, what, timeout)

def frames(path):                                    # what qemu wrote: 16 bit stereo after a 44 byte header (the sizes in it are filled in when the file is closed)
    raw = open(path, 'rb').read()
    n = (len(raw) - 44) // 4
    return np.frombuffer(raw[44:44 + 4 * n], dtype='<i2').reshape(-1, 2).astype(np.int32)

def first_active(d, limit=100):
    idx = np.nonzero(np.abs(d).max(axis=1) > limit)[0]
    return int(idx[0]) if len(idx) else -1

def last_active(d, limit=100):
    idx = np.nonzero(np.abs(d).max(axis=1) > limit)[0]
    return int(idx[-1]) if len(idx) else -1

def tones(n_total=144000):                           # what /musl/play writes (libc/play.c, function tone): a second left, a second right, a second on both
    i = np.arange(48000)
    v440 = np.trunc(8000 * np.sin(2 * np.pi * 440 * i / 48000)).astype(np.int32)
    v880 = np.trunc(8000 * np.sin(2 * np.pi * 880 * i / 48000)).astype(np.int32)
    z = np.zeros(48000, dtype=np.int32)
    return np.concatenate([np.stack([v440, z], 1), np.stack([z, v440], 1), np.stack([v880, v880], 1)])[:n_total]

def gain(d, exp):                                    # the factor by which the device turned the samples down (least squares over all of them)
    return float((d * exp).sum() / (exp * exp).sum())

def pitch(x, rate=48000):                            # Hz of a sine wave: rising zero crossings per second (the ends are left out)
    x = x[len(x) // 20: len(x) - len(x) // 20]
    up = np.count_nonzero((x[:-1] < 0) & (x[1:] >= 0))
    return up * rate / len(x)

PROMPT = r'esser@ulix\[\d+\]'
try:
    expect(r'usb: xHCI controller', 'the controller is found')
    expect(PROMPT, 'shell prompt', 60)

    print('1. no sound device: the null driver')
    m = play('-w /tmp/chord.wav', 'a sound plays without a device')
    check(m and m.group(4) == b'null driver', 'it went to the null driver')

    print('2. a device is plugged in: tones of 3 s')
    hmp('device_add usb-audio,id=dev1,audiodev=snd1,bus=xhci.0,port=1')
    expect(r'port \d: sound output \(46f4:0002, full speed, 48000 Hz\)', 'the device is set up as a sound output')
    t0 = time.time()
    m = play('', 'the tones were played')
    took = time.time() - t0
    check(m and m.group(4) == b'USB', 'the sound went to the USB device')
    check(3.0 < took < 12, 'it took real time (%.1f s for 3 s of sound)' % took)
    pump(0.5)
    hmp('device_del dev1')
    expect(r'port \d: device removed', 'the device is pulled out')
    pump(1)
    d = frames(wav[0])
    exp = tones()
    shift = first_active(d) - first_active(exp)
    check(0 <= shift < 1000, 'the first frame arrived at the device without delay (%d frames)' % shift)
    ok = 0 <= shift and len(d) >= shift + len(exp)
    g = gain(d[shift:shift + len(exp)], exp) if ok else 0
    err = float(np.abs(d[shift:shift + len(exp)] - g * exp).max()) if ok else -1
    check(ok and 0.8 < g <= 1.0 and err <= 4, 'all 144000 frames arrived, in order and unchanged (volume of the device %.3f, largest difference %.1f)' % (g, err))
    m = re.findall(rb'audio: usb: (\d+) packets sent, (\d+) underruns, (\d+) lost', history)
    sent, under, lost = [int(x) for x in m[-1]] if m else (0, 0, 1)
    check(sent >= 3000 and lost == 0, 'the controller reports %d packets sent for 3 s of sound, none lost (%d underruns)' % (sent, under))
    check(ok and last_active(d) - shift + 1 >= 143990, 'nothing is missing at the end (%d frames until the last sound)' % (last_active(d) - shift + 1))

    print('3. the device is gone: the null driver again')
    m = play('-w /tmp/chord.wav', 'a sound plays after the device was pulled')
    check(m and m.group(4) == b'null driver', 'it fell back to the null driver')

    print('4. 44100 Hz sound on a device that has 48000 Hz only')
    hmp('device_add usb-audio,id=dev2,audiodev=snd2,bus=xhci.0,port=1')
    expect(r'port \d: sound output', 'the device is plugged in again')
    m = play('/tmp/chord.wav', 'the file of 1 s at 44100 Hz was played')
    check(m and m.group(4) == b'USB' and m.group(1) == b'44100', 'it went to the USB device, the program ran at 44100 Hz')
    pump(0.5)
    hmp('device_del dev2')
    expect(r'port \d: device removed', 'the device is pulled out')
    pump(1)
    d = frames(wav[1])
    a, b = first_active(d), last_active(d)
    check(47500 <= b - a + 1 <= 48500, 'the device got about 48000 frames for 1 s (%d)' % (b - a + 1))
    check(np.array_equal(d[:, 0], d[:, 1]), 'both channels are the same (the file is mono)')
    notes = [523.25, 659.25, 783.99, 1046.5]
    for k, hz in enumerate(notes):
        seg = d[a + k * 12000: a + (k + 1) * 12000, 0]
        got = pitch(seg)
        check(abs(got - hz) / hz < 0.02, 'note %d: %.0f Hz (%.0f Hz played)' % (k + 1, got, hz))

    print('5. the device is pulled out during a sound')
    hmp('device_add usb-audio,id=dev3,audiodev=snd3,bus=xhci.0,port=1')
    expect(r'port \d: sound output', 'the device is plugged in a third time')
    serial_send('/musl/play\r')
    expect(r'audio: start, 48000 Hz', 'the sound starts')
    pump(1.2)
    hmp('device_del dev3')
    expect(r'audio: USB audio device was taken out, now null', 'the sound moves to the null driver')
    m = expect(DONE, 'play runs to its end', 40)
    check(m and m.group(4) == b'null driver', 'it finished on the null driver')
    pump(0.5)
    d = frames(wav[2])
    exp = tones()
    n = len(d) - 400                                   # (the last packets may be silence)
    shift = first_active(d) - first_active(exp)
    ok = 0 <= shift < 1000 and n > 0
    m_ = n - shift
    g = gain(d[shift:n], exp[:m_]) if ok else 0
    err = float(np.abs(d[shift:n] - g * exp[:m_]).max()) if ok else -1
    check(ok and 20000 < n < 120000, 'the device got the beginning of the sound, %d frames (%.1f s)' % (n, n / 48000))
    check(ok and 0.8 < g <= 1.0 and err <= 4, 'and it is the right sound (largest difference %.1f)' % err)

    print('the messages of the driver')
    serial_send('cat /dev/kmsg\r')
    expect(r'audio: driver null', 'the first sound used the null driver')
    expect(r'audio: driver USB audio device', 'the device became the output')
    expect(r'audio: USB audio device was taken out', 'the pulled device is in the log')
    serial.send(b'\x03'); pump(1)                       # (cat /dev/kmsg waits for more: Ctrl-C)
    serial_send('pwd\r'); expect(r'\n/home/esser', 'the system still answers')
finally:
    qemu.kill()
    for f in os.listdir(tmp):
        try: os.unlink(os.path.join(tmp, f))
        except OSError: pass
    os.rmdir(tmp)

if fails: print('--- the end of the console log ---\n' + log[-2000:].decode('latin1'))
print('RESULT: %s' % ('all checks passed' if not fails else '%d checks FAILED' % fails))
sys.exit(1 if fails else 0)
