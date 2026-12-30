#!/usr/bin/env python3
"""try-firefox.py KERNEL DISK [ADDRESS]: Firefox under Ulix in a window of qemu on a Mac, for a person to use (window_test.py is the test).

The machine has network, sound, keyboard and mouse. The disk is not changed (-snapshot): what Firefox stores, cookies of a login too, is gone when the
window is closed. The mouse belongs to the window after a click into it; ctrl+alt+g gives it back."""
import re, signal, socket, subprocess, sys, time

kernel, disk = sys.argv[1:3]
address = sys.argv[3] if len(sys.argv) > 3 else 'file:///firefox/test-page.html'
if not re.fullmatch(r'[\w:/.?=%~#@+,-]+', address, re.ASCII): sys.exit('this address cannot be typed into the shell of Ulix, which has no quotes')
port = 47970
serial = socket.create_server(('127.0.0.1', port))
serial.settimeout(20)
qemu = subprocess.Popen(['nice', 'qemu-system-aarch64', '-M', 'virt', '-accel', 'hvf', '-cpu', 'host', '-m', '3072', '-smp', '2', '-kernel', kernel,
    '-snapshot', '-drive', 'file=%s,format=raw,if=none,id=hd0' % disk, '-device', 'virtio-blk-device,drive=hd0', '-device', 'virtio-rng-device',
    '-netdev', 'user,id=n0', '-device', 'virtio-net-device,netdev=n0', '-display', 'cocoa,zoom-to-fit=on', '-device', 'ramfb',
    '-device', 'qemu-xhci', '-device', 'usb-kbd', '-device', 'usb-mouse', '-audiodev', 'coreaudio,id=snd1', '-device', 'usb-audio,audiodev=snd1',
    '-chardev', 'socket,id=s,host=127.0.0.1,port=%d' % port, '-serial', 'chardev:s'])
signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))       # (qemu must not stay behind)
line, _ = serial.accept()
line.settimeout(0.5)
seen = b''

def listen(seconds, until=None):                        # shows what Ulix writes to the serial line
    global seen
    end = time.time() + seconds
    while time.time() < end and qemu.poll() is None:
        try: data = line.recv(65536)
        except socket.timeout: continue
        if not data: break
        seen = (seen + data)[-4096:]
        sys.stdout.buffer.write(re.sub(rb'\x1b[78]|\x1b\[[\d;?]*[a-zA-Z]', b'', data)); sys.stdout.flush()
        if until and until in seen: return True
    return until is None

def enter(command, wait):                               # slowly: a serial line has no buffer to speak of
    for c in command.encode() + b'\r':
        line.send(bytes([c])); time.sleep(0.02)
    listen(wait)

try:
    if not listen(90, b'home/esser'): sys.exit('Ulix does not start')
    enter('/bin/sh', 1)
    enter('mkdir /tmp/profile', 1)
    enter('daemon /musl/startx', 5)
    enter("/musl/firefox --no-remote --profile /tmp/profile %s" % address, 0)
    while qemu.poll() is None: listen(3600)
except KeyboardInterrupt: pass
finally: qemu.terminate()
