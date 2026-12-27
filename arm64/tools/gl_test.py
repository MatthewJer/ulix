#!/usr/bin/env python3
"""3D graphics (chapters "3D Graphics: Mesa", lit/mesa.nw, and "The V3D GPU", lit/v3d.nw; issues #92 to #96) on qemu's virt machine.

usage (in arm64/): python3 tools/gl_test.py ulix-shell.bin disk.img [PART...]        (serial port QEMU_PORT, default 47920; each part takes two ports)

There is no Raspberry Pi GPU in qemu. What can be tested without one, in three parts that run at the same time, each on its own machine:
  soft    /musl/gltest: Mesa draws with the CPU (softpipe), all checks: shaders, textures, depth, blending. Then the cube on the whole screen, looked at with a screen dump
  model   the kernel's driver with the model of a GPU (kernel command line v3d=fake): /musl/v3dtest calls it directly, with all the mistakes; Mesa's OpenGL and Vulkan
          drivers clear and copy pictures with it (the model knows memory, control lists and tiles, but runs no shaders)
  window  the window server, and three programs in it: OpenGL (CPU), Vulkan on the model with a swapchain into its window, Vulkan on the whole screen is refused meanwhile
What it does not show: that the real GPU draws a triangle. That needs the board.
RAMFB_PNG=prefix keeps the screen dumps as prefix-NAME.png.
"""
import os, re, socket, subprocess, sys, threading, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import screendump

kernel, disk = sys.argv[1:3]
PORT = int(os.environ.get('QEMU_PORT', 47920))
PROMPT = rb'ulix\[\d+\]:[/\w]*\$ '
STATUS = re.compile(rb'\x1b7\x1b\[25;1H\x1b\[0;97;4[14]m.{80}\x1b\[0m\x1b8', re.S)
WALLPAPER, BACKGROUND = (0x2b, 0x4c, 0x6f), (0x1a, 0x1a, 0x33)          # of winsrv; of the cube's picture
FACES = [(255, 51, 51), (51, 255, 51), (77, 102, 255), (255, 255, 51), (255, 77, 255), (51, 255, 255)]

class Machine:
    """one qemu with Ulix, a login session on its serial line, and what the checks have said so far"""
    def __init__(self, name, port, arguments):
        self.name, self.fails, self.lines, self.log = name, 0, [], b''
        accel = ['-accel', 'hvf', '-cpu', 'host'] if os.environ.get('QEMU_FAST') == '1' else ['-cpu', 'cortex-a72']
        self.qemu = subprocess.Popen(['qemu-system-aarch64', '-M', 'virt', *accel, '-m', '256', '-display', 'none', '-kernel', kernel, '-append', arguments, '-snapshot',
            '-drive', 'file=%s,format=raw,if=none,id=hd0' % disk, '-device', 'virtio-blk-device,drive=hd0', '-device', 'ramfb', '-smp', '2',
            '-serial', 'tcp:127.0.0.1:%d,server=on,wait=on' % port, '-monitor', 'tcp:127.0.0.1:%d,server=on,wait=off' % (port + 1)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.serial, self.monitor = self.connect(port), self.connect(port + 1)
        self.wait(PROMPT, 120)

    def connect(self, port):
        for _ in range(100):
            try: s = socket.create_connection(('127.0.0.1', port)); s.settimeout(0.2); return s
            except OSError: time.sleep(0.1)
        raise RuntimeError('cannot connect to qemu')

    def wait(self, pattern, seconds):
        """reads until the pattern comes; returns what stood before it"""
        end = time.time() + seconds
        while time.time() < end:
            try: self.log = STATUS.sub(b'', self.log + self.serial.recv(4096))
            except socket.timeout: pass
            m = re.search(pattern, self.log)
            if m: out, self.log = self.log[:m.end()], self.log[m.end():]; return out.decode('latin1').replace('\r', '')
        out, self.log = self.log, b''
        return out.decode('latin1').replace('\r', '') + '\n[no answer after %d s]' % seconds

    def type(self, line):
        for c in line.encode() + b'\r': self.serial.send(bytes([c])); time.sleep(0.03)
    def run(self, line, seconds=100): self.type(line); return self.wait(PROMPT, seconds)

    def check(self, ok, what, output=''):
        self.lines.append('  %s %s: %s' % ('ok:  ' if ok else 'FAIL:', self.name, what)); self.fails += not ok
        if not ok and output: self.lines += ['        | ' + l for l in output.strip().split('\n')[-25:]]

    def program(self, line, checks, what):
        """runs one of our test programs, which count their checks themselves"""
        out = self.run(line)
        self.check('%d checks, 0 failed' % checks in out, '%s (%d checks)' % (what, checks), out)
        return out

    def dump(self, name):
        w, h, px = screendump.dump(self.monitor)
        if os.environ.get('RAMFB_PNG'): screendump.write_png('%s-%s.png' % (os.environ['RAMFB_PNG'], name), w, h, px)
        return w, h, px

def near(a, b): return all(abs(p - q) <= 3 for p, q in zip(a, b))
def count(d, colour):                                              # pixels of a colour (every second one of every second line is enough)
    w, h, px = d
    return sum(4 for y in range(0, h, 2) for x in range(0, w, 2) if near(px[3 * (y * w + x):3 * (y * w + x) + 3], colour))
def faces(d): return [n for n in (count(d, f) for f in FACES) if n > 200]

def soft(m):
    out = m.program('/musl/gltest', 9, 'OpenGL with the CPU: all drawing checks')
    m.check('softpipe' in out, 'the renderer is softpipe', out)
    m.type('/musl/cube gl screen -n 40')
    out = m.wait(rb'cube: 40 pictures|\$ ', 100)
    d = m.dump('soft-screen')                                      # (it leaves the last one on the screen for two seconds)
    seen = faces(d)
    m.check(1 <= len(seen) <= 3 and sum(seen) > 20000 and count(d, BACKGROUND) > 100000, 'the cube on the whole screen: %d faces, %d pixels' % (len(seen), sum(seen)))
    m.check('cube: 40 pictures' in out, 'and it ends after 40 pictures', out)

def model(m):
    out = m.program('/musl/v3dtest', 18, 'the driver, called directly: memory, addresses that are refused, a job without end, killed programs')
    out = m.program('/musl/gltest clear', 3, 'OpenGL through the driver: clear and read back')
    m.check('V3D 4.2' in out, 'the renderer is V3D 4.2', out)
    out = m.program('/musl/vktest', 2, 'Vulkan through the driver: clear, copy, fence')
    m.check('V3D 4.2' in out and 'Vulkan 1.' in out, 'the Vulkan device is V3D 4.2', out)
    m.type('/musl/vktest screen')
    out = m.wait(rb'showing the last picture|\$ ', 60)
    d = m.dump('vulkan-screen')
    m.check(count(d, (0, 0, 255)) > 0.99 * d[0] * d[1], 'Vulkan on the whole screen: six pictures through a swapchain, the last one is blue', out)
    m.wait(PROMPT, 30)
    out = m.run('/musl/cube vk screen -n 10')                      # (the model does not run the shaders; the whole way there does work: pipeline, shader compiler, binning)
    m.check('cube: Vulkan' in out and 'cube: 10 pictures' in out, 'the cube with Vulkan: shaders are compiled and ten jobs run', out)
    out = m.run('/musl/cube gl screen -n 10')
    m.check('V3D 4.2' in out and 'cube: 10 pictures' in out, 'the cube with OpenGL: shaders are compiled and ten jobs run', out)
    out = m.run('/musl/v3dtest')
    m.check('18 checks, 0 failed' in out and 'v3dmodel: ERROR: the control' not in out, 'after all that the driver is in order', out)

def window(m):
    m.run('daemon -p /var/run/winsrv.pid /musl/winsrv -l /tmp/winsrv.log')
    time.sleep(2)
    m.check(count(m.dump('window-empty'), WALLPAPER) > 400000, 'the window server has the screen')
    out = m.run('/musl/cube vk screen -n 5')
    m.check('5 pictures' not in out, 'Vulkan does not take the screen away from it', out)
    m.type('/musl/vktest window')
    out = m.wait(rb'showing the last picture|\$ ', 60)
    time.sleep(0.5)
    d = m.dump('vulkan-window')
    n = count(d, (0, 0, 255))
    m.check(75000 < n < 78500, 'Vulkan in a window of 320 x 240: %d blue pixels' % n, out)
    out = m.wait(PROMPT, 30)
    m.check(re.search(r'vktest: \d+ checks, 0 failed', out) is not None, 'vktest agrees', out)
    out = m.run('/musl/cube gl -n 30')
    m.check('cube: OpenGL' in out and '320 x 240' in out and 'cube: 30 pictures' in out, 'the cube with OpenGL in a window', out)

PARTS = {'soft': (soft, ''), 'model': (model, 'v3d=fake'), 'window': (window, 'v3d=fake')}
results = {}
def part(i, name):
    m = None
    try:
        m = Machine(name, PORT + 2 * i, PARTS[name][1])
        PARTS[name][0](m)
        results[name] = (m.fails, m.lines)
    except Exception as e: results[name] = (1, (m.lines if m else []) + ['  FAIL: %s: %r' % (name, e)])
    finally:
        if m: m.qemu.kill()

names = sys.argv[3:] or list(PARTS)
threads = [threading.Thread(target=part, args=(i, n)) for i, n in enumerate(names)]
for t in threads: t.start()
for t in threads: t.join()
for n in names: print('\n'.join(results[n][1]))
fails = sum(results[n][0] for n in names)
print('gl_test: %s' % ('all ok' if not fails else '%d FAILED' % fails))
sys.exit(fails != 0)
