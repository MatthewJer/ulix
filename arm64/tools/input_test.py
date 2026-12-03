#!/usr/bin/env python3
"""Proves that keys and mouse of USB devices reach a program through /dev/input (blocking read, poll, select, non-blocking),
and that the USB keyboard still types into the terminal. qemu's monitor presses the keys and moves the mouse.

usage: input_test.py ulix-shell.bin disk.img
"""
import os, re, socket, subprocess, sys, tempfile, time

kernel, disk = sys.argv[1:3]
tmp = tempfile.mkdtemp(prefix='ulix-input-')                 # unix sockets: no host ports that could collide
ser_path, mon_path = tmp + '/serial', tmp + '/monitor'
qemu = subprocess.Popen(['qemu-system-aarch64', '-M', 'virt', '-cpu', 'cortex-a72', '-m', '128', '-display', 'none', '-kernel', kernel, '-snapshot',
    '-drive', 'file=%s,format=raw,if=none,id=hd0' % disk, '-device', 'virtio-blk-device,drive=hd0',
    '-device', 'qemu-xhci', '-device', 'usb-kbd', '-device', 'usb-mouse',
    '-serial', 'unix:%s,server=on,wait=on' % ser_path, '-monitor', 'unix:%s,server=on,wait=off' % mon_path],
    stdout=subprocess.DEVNULL)

def connect(path):
    for _ in range(100):
        try:
            s = socket.socket(socket.AF_UNIX); s.connect(path); s.settimeout(0.1); return s
        except OSError: s.close(); time.sleep(0.1)
    qemu.kill(); sys.exit('cannot connect to qemu')

ser = connect(ser_path); mon = connect(mon_path)
log, fails = b'', 0

def pump(seconds):
    global log
    end = time.time() + seconds
    while time.time() < end:
        for s in (ser, mon):
            try:
                data = s.recv(4096)
                if s is ser: log += data
            except socket.timeout: pass

def expect(pattern, what, timeout=30.0):
    global log, fails
    end = time.time() + timeout
    while True:
        m = re.search(pattern.encode(), log)
        if m: log = log[m.end():]; print('  ok:   ' + what); return True
        if time.time() > end: break
        pump(0.1)
    print('  FAIL: %s -- got %r' % (what, log[-600:])); fails += 1
    if fails > 2: raise SystemExit('input test: giving up after %d failures' % fails)
    return False

def monitor(cmd): mon.send((cmd + '\n').encode()); pump(0.4)
def serial(text):
    for b in text.encode(): ser.send(bytes([b])); pump(0.05)

PROMPT = r'esser@ulix\[\d+\]:/[\w/]*\$ '
try:
    expect(PROMPT, 'boot, login and shell', 60)
    for k in ['l', 's', 'ret']: monitor('sendkey ' + k)
    expect(r'testdir', 'the USB keyboard types into the terminal ("ls")')
    expect(PROMPT, 'prompt')
    for how in ['read', 'poll', 'select']:
        serial('/musl/evtest %s\r' % how)
        expect(r'nonblock: EAGAIN', how + ': non-blocking read of an empty queue fails with EAGAIN')
        expect(r'poll: 0\r?\nselect: 0', how + ': poll and select time out on an empty queue')
        expect(r'ready \(%s\)' % how, how + ': waiting')
        pump(0.5)
        monitor('sendkey a')
        expect(r'key 4 down\r?\nkey 4 up', how + ': key A pressed and released')
        monitor('sendkey shift-b')
        expect(r'(?s)key 225 down.*key 5 down.*key (5|225) up', how + ': Shift is a key of its own')
        monitor('mouse_move 7 -3')
        expect(r'move 7 -3', how + ': mouse movement')
        monitor('mouse_button 1')
        expect(r'button 0 down', how + ': left button down')
        monitor('mouse_button 0')
        expect(r'button 0 up', how + ': left button up')
        monitor('mouse_move 0 0 1')
        expect(r'wheel -?\d+', how + ': wheel')
        monitor('sendkey esc')
        expect(r'evtest: end', how + ': Escape ends the program')
        expect(PROMPT, 'prompt')
        serial('\x15\r')                      # the keys went to the terminal, too: throw that line away
        expect(PROMPT, how + ': prompt after clearing the typed line')
finally:
    qemu.kill()
print('input test: %s' % ('all checks passed' if not fails else '%d FAILED' % fails))
sys.exit(1 if fails else 0)
