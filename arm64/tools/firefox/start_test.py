#!/usr/bin/env python3
"""Starts the browser on qemu's virt machine and lets it make a picture of a page without a window (--headless --screenshot). The page is a file with a
script, so that the engine, the layout, the fonts and the drawing must all work. The picture is taken from the disk image afterwards.
usage: start_test.py ulix-shell.bin firefox.img [--ram=MBYTE] [--seconds=N] [--picture=FILE] [--command=LINE]"""
import os, re, socket, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from minix_check import Minix

opts = dict(a[2:].split('=', 1) for a in sys.argv[3:])
kernel, disk = sys.argv[1:3]
port = int(os.environ.get('QEMU_PORT', 47970))
page = "data:text/html,<body style='background:rgb(0,90,160);color:white;font-size:60px'><p id=p>no script</p><script>p.textContent='Ulix '+6*7</script>"
command = opts.get('command', 'cd /firefox; MOZ_CRASHREPORTER_DISABLE=1 ./firefox --headless --no-remote --profile /tmp/profile --screenshot /root-shot.png "%s"' % page)
qemu = subprocess.Popen(['nice', 'qemu-system-aarch64', '-M', 'virt', '-cpu', 'cortex-a72', '-m', opts.get('ram', '3072'), '-smp', '2', '-display', 'none', '-monitor', 'none', '-kernel', kernel,
    '-drive', 'file=%s,format=raw,if=none,id=hd0' % disk, '-device', 'virtio-blk-device,drive=hd0', '-device', 'virtio-rng-device', '-serial', 'tcp:127.0.0.1:%d,server=on,wait=on' % port])
log = b''
def wait(pattern, seconds):
    global log
    end, start = time.time() + seconds, len(log)
    while time.time() < end:
        try: log += serial.recv(65536)
        except socket.timeout: pass
        if re.search(pattern, log[start:]): return True
    return False
def type_line(line):
    for c in line.encode() + b'\r': serial.send(bytes([c])); time.sleep(0.02)
try:
    for _ in range(100):
        try: serial = socket.create_connection(('127.0.0.1', port)); break
        except OSError: time.sleep(0.1)
    serial.settimeout(0.2)
    up = wait(rb'[$#] ', 120)
    begin = len(log)
    type_line('mkdir -p /tmp/profile')
    wait(rb'[$#] ', 10)
    type_line(command + '; echo end=$?.; sync')
    ended = wait(rb'end=\d+\.', int(opts.get('seconds', 600)))
    wait(rb'[$#] ', 20)
finally:
    qemu.kill()
print(log[begin:].decode('latin1').replace('\r', ''))
print('ended' if ended else 'did NOT end in time' if up else 'Ulix did not start')
if 'picture' in opts:
    m = Minix(disk)
    nr = m.lookup('/root-shot.png')
    if nr: open(opts['picture'], 'wb').write(m.read(nr)); print('picture: ' + opts['picture'])
    sys.exit(0 if nr and ended else 1)
