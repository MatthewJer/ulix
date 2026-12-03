#!/usr/bin/env python3
"""USB hot plug: boots with an empty xHCI controller and plugs devices in and out through qemu's monitor (device_add, device_del):
a hub, behind it a keyboard, a mouse and a stick, and a keyboard directly on a port. Serial line and monitor are Unix sockets
in a temporary directory, so no TCP port can collide with another test.

usage: usb_hotplug_test.py KERNEL.bin DISK.img        (needs mtools)
"""
import os, re, socket, subprocess, sys, tempfile, time

kernel, disk = sys.argv[1:3]
tmp = tempfile.mkdtemp(prefix='ulixusb')
stick = os.path.join(tmp, 'stick.img')
with open(stick, 'wb') as f: f.truncate(48 * 1024 * 1024)
subprocess.run(['mformat', '-i', stick, '-F', '-v', 'HOTSTICK', '::'], check=True)

cmd = ['qemu-system-aarch64', '-M', 'virt', '-cpu', 'cortex-a72', '-m', '128', '-display', 'none', '-kernel', kernel, '-snapshot',
       '-append', 'debug=usb',
       '-drive', 'file=%s,format=raw,if=none,id=hd0' % disk, '-device', 'virtio-blk-device,drive=hd0',
       '-device', 'qemu-xhci,id=xhci',
       '-blockdev', 'driver=raw,node-name=stick,file.driver=file,file.filename=%s' % stick,
       '-serial', 'unix:%s/serial,server=on,wait=on' % tmp, '-monitor', 'unix:%s/monitor,server=on,wait=off' % tmp]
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

def expect(pattern, what, timeout=25.0):
    global log, fails
    start = time.time()
    while time.time() - start < timeout:
        pump(0.1)
        m = re.search(pattern.encode(), log)
        if m:
            log = log[m.end():]; print('  ok:   ' + what); return True
    print('  FAIL: %s (no %r; got %r)' % (what, pattern, log[-600:])); fails += 1
    return False

def hmp(command):
    monitor.send((command + '\n').encode()); pump(0.3)

def serial_send(text):
    for b in text.encode():
        serial.send(bytes([b])); pump(0.1)

def usb_type(keys):                       # keys of the USB keyboard (qemu's names)
    for k in keys:
        hmp('sendkey ' + k)

PROMPT = r'ulix\[\d+\]'
try:
    expect(r'usb: xHCI controller', 'the controller is found')
    expect(PROMPT, 'shell prompt (init logs in by itself)', 60)

    for round in (1, 2):
        print('round %d: hub, keyboard, mouse and stick are plugged in' % round)
        hmp('device_add usb-hub,id=hub,bus=xhci.0,port=1')
        expect(r'hub with 8 ports', 'the hub is found without any command')
        hmp('device_add usb-kbd,id=kbd,bus=xhci.0,port=1.1')
        expect(r'port \d\.1: keyboard', 'keyboard behind the hub')
        expect(r'keyboard LEDs 0x1 \(completion code 1\)', 'Num Lock LED is set on the new keyboard')
        hmp('device_add usb-mouse,id=mouse,bus=xhci.0,port=1.2')
        expect(r'port \d\.2: mouse', 'mouse behind the hub')
        hmp('device_add usb-storage,id=stk,drive=stick,removable=on,bus=xhci.0,port=1.3')
        expect(r'disk usb0 ', 'stick behind the hub, again as usb0')
        expect(r'mount: usb0\S* \(HOTSTICK\) on /Volumes/HOTSTICK', 'the stick is mounted by itself', 40)
        pump(1)
        usb_type(['p', 'w', 'd', 'ret'])
        expect(r'\n/home/esser', 'a command typed on the USB keyboard runs')
        hmp('mouse_move 5 3')
        expect(r'mouse: move 5 3', 'the mouse moves')
        hmp('sendkey caps_lock')
        expect(r'keyboard LEDs 0x3 \(completion code 1\)', 'Caps Lock LED on')
        hmp('sendkey caps_lock')
        expect(r'keyboard LEDs 0x1 \(completion code 1\)', 'Caps Lock LED off')
        serial_send('ls /Volumes\r'); expect(r'HOTSTICK', 'ls shows the volume'); expect(PROMPT, 'prompt')
        hmp('device_del stk')
        expect(r'disk usb0 removed', 'the stick is pulled')
        expect(r'/Volumes/HOTSTICK/? was taken out', 'its volume goes away')
        hmp('device_del mouse')
        expect(r'port \d\.2: device removed', 'the mouse is pulled')
        print('round %d: the hub is pulled with the keyboard still on it' % round)
        hmp('device_del hub')
        expect(r'port \d\.1: device removed', 'the keyboard behind it is removed')
        expect(r'port \d: device removed', 'the hub is removed')
        pump(1)

    print('keyboard directly on a port, plugged in more often than there are slots')
    for i in range(10):
        hmp('device_add usb-kbd,id=k%d,bus=xhci.0,port=2' % i)
        if not expect(r'port \d: keyboard', 'plug %d' % (i + 1)): break
        pump(0.5)
        hmp('device_del k%d' % i)
        if not expect(r'port \d: device removed', 'pull %d' % (i + 1)): break
        pump(0.5)
    serial_send('pwd\r'); expect(r'\n/home/esser', 'the system still answers')
finally:
    qemu.kill()
    for name in ('serial', 'monitor', 'stick.img'):
        try: os.unlink(os.path.join(tmp, name))
        except OSError: pass
    os.rmdir(tmp)

print('RESULT: %s' % ('all checks passed' if not fails else '%d checks FAILED' % fails))
sys.exit(1 if fails else 0)
