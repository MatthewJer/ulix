#!/usr/bin/env python3
"""SpiderMonkey, the JavaScript engine of Firefox, on qemu's virt machine (chapter "What Firefox Needs", lit/firefox.nw; ARM64-PORT.md, section 97.8).
The root disk is copied into a bigger image with the shell js and the test script; the originals are not changed.
usage: js_test.py ulix-shell.bin disk.img js [SCRIPT [OPTIONS OF js]]      without a script: libc/jstest.js, with each of the compilers of the engine"""
import os, re, shutil, socket, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
kernel, disk, js = sys.argv[1:4]
script = sys.argv[4] if len(sys.argv) > 4 else os.path.join(HERE, '../libc/jstest.js')
MODES = [' '.join(sys.argv[5:])] if len(sys.argv) > 4 else ['', '--no-ion', '--no-baseline --no-ion --no-blinterp']
port = int(os.environ.get('QEMU_PORT', 48010))
tmp = tempfile.mkdtemp()
root, prog = os.path.join(tmp, 'root.img'), os.path.join(tmp, 'js')
def tool(name, *args): subprocess.run([sys.executable, os.path.join(HERE, name), *args], check=True, stdout=subprocess.DEVNULL)

qemu, outputs, log = None, [], b''
def wait(expr, seconds):
    global log
    end = time.time() + seconds
    while time.time() < end:
        try: log += serial.recv(4096)
        except socket.timeout: pass
        m = re.search(expr, log)
        if m: text, log = log[:m.end()], log[m.end():]; return text.decode('latin1').replace('\r', '')
    return log.decode('latin1').replace('\r', '') + '\n[no answer after %d s]' % seconds
def type_line(line):
    for c in line.encode() + b'\r': serial.send(bytes([c])); time.sleep(0.03)

try:
    subprocess.run(['aarch64-elf-strip', '-o', prog, js], check=True)
    tool('mark_musl.py', prog)
    tool('minix_mkfs.py', root, '262144', '--inodes=8000')
    tool('minix_copy.py', disk, root)
    tool('minix_add.py', root, '/musl/js=' + prog, '/jstest.js=' + script)
    qemu = subprocess.Popen(['qemu-system-aarch64', '-M', 'virt', '-cpu', 'cortex-a72', '-m', os.environ.get('RAM', '512'), '-smp', '4', '-display', 'none', '-monitor', 'none', '-kernel', kernel,
        '-drive', 'file=%s,format=raw,if=none,id=hd0' % root, '-device', 'virtio-blk-device,drive=hd0', '-device', 'virtio-rng-device', '-serial', 'tcp:127.0.0.1:%d,server=on,wait=on' % port])
    for _ in range(100):
        try: serial = socket.create_connection(('127.0.0.1', port)); break
        except OSError: time.sleep(0.1)
    serial.settimeout(0.2)
    wait(rb'[$#] ', 120)
    for mode in MODES:
        type_line(('/musl/js %s /jstest.js' % mode).replace('  ', ' '))
        wait(rb'jstest.js\r?\n', 10)
        outputs.append((mode, wait(rb'\n[^\n]*[$#] $', 120)))
finally:
    if qemu: qemu.kill(); qemu.wait()
    shutil.rmtree(tmp)
bad = 0
for mode, out in outputs:
    good = 'jstest: all checks passed' in out and 'KERNEL EXCEPTION' not in out
    print('  %s js %s: %d checks' % ('ok:  ' if good else 'FAIL:', mode or '(all compilers)', out.count('ok: ')))
    if not good or len(sys.argv) > 4: print(out[-5000:])
    bad += not good
print('js test: ' + ('%d FAILED' % bad if bad else 'all passed'))
sys.exit(bad != 0)
