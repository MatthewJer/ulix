#!/usr/bin/env python3
"""Mozilla's own tests of its JavaScript engine (js/src/jit-test) on Ulix in qemu. What a test needs and whether it passed is decided by Mozilla's
rules (js/src/tests/lib/jittests.py, only read); tools/firefox/jitrun.c starts the tests on Ulix. Several machines share the work, each with a private view of one disk image.
usage: jit_tests.py ulix-shell.bin disk.img js [--every=N] [--machines=N] [--seconds=N] [--cpus=N] [--ram=MBYTE] [--save=FILE | --load=FILE] [TEXT ...]
       --every=N: only each Nth test; TEXT: only tests with TEXT in their path; --seconds: the time limit of one test;
       --save: keep the raw results, --load: judge the results of such a file again, without a machine"""
import collections, json, os, re, shutil, socket, subprocess, sys, tempfile, threading, time
sys.dont_write_bytecode = True                                    # (the submodule stays clean)
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, '../../third_party/firefox/js/src')
sys.path[:0] = [HERE, os.path.join(SRC, 'tests')]
import minix_add
from lib import jittests

opts = dict(o[2:].split('=') for o in sys.argv[1:] if o.startswith('--'))
kernel, disk, js, *texts = [a for a in sys.argv[1:] if not a.startswith('--')]
machines, limit = int(opts.get('machines', 5)), int(opts.get('seconds', 60))
port = int(os.environ.get('QEMU_PORT', 48020))
class Options: valgrind = valgrind_all = False; test_reflect_stringify = None; ignore_timeouts = set(); unusable_error_status = False

root = os.path.realpath(os.path.join(SRC, 'jit-test'))
long_names = {f for _, _, files in os.walk(root) for f in files if len(f.encode()) > 60}
paths = [p for p in jittests.find_tests() if os.path.basename(p) not in long_names and (not texts or any(t in p for t in texts))]
tests = [jittests.JitTest.from_file(p, Options) for p in paths[::int(opts.get('every', 1))]]
tmp, image = tempfile.mkdtemp(), None
results, kernel_lines = {}, []

def command(test):
    c = test.command(['/musl/js', '-p', '/jit-test/lib/prologue.js'], '/jit-test/lib/', '/jit-test/modules/', '/tmp')
    return [a.replace(os.path.realpath(jittests.TEST_DIR), '/jit-test/tests').replace(jittests.TEST_DIR.rstrip('/'), '/jit-test/tests').replace("platform='darwin'", "platform='linux'") for a in c]

done = [0] * machines
def machine(n):
    qemu = subprocess.Popen(['qemu-system-aarch64', '-M', 'virt', '-cpu', 'cortex-a72', '-m', opts.get('ram', '1024'), '-smp', opts.get('cpus', '2'), '-display', 'none', '-monitor', 'none', '-kernel', kernel,
        '-drive', 'file=%s,format=raw,if=none,id=hd0,snapshot=on' % image, '-device', 'virtio-blk-device,drive=hd0', '-device', 'virtio-rng-device',
        '-serial', 'tcp:127.0.0.1:%d,server=on,wait=on' % (port + n)], stderr=subprocess.DEVNULL)
    log, last = b'', time.time()
    try:
        for _ in range(100):
            try: serial = socket.create_connection(('127.0.0.1', port + n)); break
            except OSError: time.sleep(0.1)
        serial.settimeout(0.5)
        started = False
        while b'\n@@DONE' not in log and time.time() - last < limit + 60:            # (a machine that says nothing for so long hangs)
            try: data = serial.recv(65536)
            except socket.timeout: data = b''
            if data:
                log += data; last = time.time()
                before, done[n] = sum(done), done[n] + data.count(b'@@END')
                if sum(done) // 500 > before // 500: print('  %d of %d tests' % (sum(done), len(tests)), flush=True)
            if not started and re.search(rb'[$#] $', log):
                started = True
                for c in b'/musl/jitrun /list%d %d\r' % (n, limit): serial.send(bytes([c])); time.sleep(0.03)
    finally:
        qemu.kill(); qemu.wait()
    text = log.decode('utf8', 'replace').replace('\r', '')
    kernel_lines.extend(l for l in text.split('\n') if '[kernel]' in l or 'EXCEPTION' in l)
    for m in re.finditer(r'\n@@BEGIN (\d+)\n(.*?)\n@@END \1 (-?\d+) (\d) (\d+)\n', text, re.S):
        results[int(m[1])] = (re.sub(r'\\(.)', lambda e: '\n' if e[1] == 'n' else e[1], m[2].replace('\n', '')), int(m[3]), m[4] == '1', int(m[5]))
    if '\n@@DONE' not in text: print('machine %d stopped; its last lines:\n%s' % (n, text[-1500:]))

def run_all():
    global image
    prog, run = os.path.join(tmp, 'js'), os.path.join(tmp, 'jitrun')
    subprocess.run(['aarch64-elf-strip', '-o', prog, js], check=True)
    subprocess.run([os.path.join(HERE, 'firefox/ulix-clang'), '-O1', '-o', run, os.path.join(HERE, 'firefox/jitrun.c')], check=True)
    for tool in (['mark_musl.py', prog, run], ['minix_mkfs.py', tmp + '/root.img', '400000', '--inodes=16000'], ['minix_copy.py', disk, tmp + '/root.img']):
        subprocess.run([sys.executable, os.path.join(HERE, tool[0]), *tool[1:]], check=True, stdout=subprocess.DEVNULL)
    fs = minix_add.Fs(tmp + '/root.img')
    stdout, sys.stdout = sys.stdout, open(os.devnull, 'w')
    fs.add_file('/musl/js', open(prog, 'rb').read()); fs.add_file('/musl/jitrun', open(run, 'rb').read())
    fs.add_tree('/jit-test', root, long_names, suffix='')
    for f in ('shell.js', 'Math/shell.js', 'reflect-parse/Match.js'):               # (files of another collection that some tests load)
        fs.mkdir_p(os.path.dirname('/tests/non262/' + f))
        fs.add_file('/tests/non262/' + f, open(os.path.join(SRC, 'tests/non262', f), 'rb').read())
    for n in range(machines):
        fs.add_file('/list%d' % n, ''.join('\1'.join([str(i)] + command(t)) + '\n' for i, t in enumerate(tests) if i % machines == n).encode())
    sys.stdout = stdout
    image = tmp + '/disk.img'
    fs.save(image)
    print('%d tests on %d machines' % (len(tests), machines), flush=True)
    threads = [threading.Thread(target=machine, args=(n,)) for n in range(machines)]
    for t in threads: t.start()
    for t in threads: t.join()

try:
    if 'load' in opts: saved, kernel_lines = json.load(open(opts['load']));  results = {i: saved[t.relpath_tests] for i, t in enumerate(tests) if t.relpath_tests in saved}
    else: run_all()
finally:
    shutil.rmtree(tmp)
if 'save' in opts: json.dump([{tests[i].relpath_tests: r for i, r in results.items()}, kernel_lines], open(opts['save'], 'w'))

count = collections.Counter()
for i, test in enumerate(tests):
    if i not in results: verdict = 'not run'
    else:
        out, rc, late, ms = results[i]
        ok = jittests.check_output(out, out, rc, late, test, Options)
        verdict = 'skipped' if ok == jittests.OutputStatus.SKIPPED else 'passed' if ok in (True, jittests.OutputStatus.OK) else 'FAILED'
    count[verdict] += 1
    if verdict in ('FAILED', 'not run'): print(verdict, test.relpath_tests) if i not in results else print('FAILED %s (exit %d%s, %d ms): %s' % (test.relpath_tests, rc, ', time limit' if late else '', ms, ' | '.join(out.strip().split('\n')[:3])[:400]))
for line, n in collections.Counter(re.sub(r'process \d+|CPU \d|0x[0-9a-f]+', '_', l) for l in kernel_lines).most_common(15): print('%5d x %s' % (n, line))
print('jit-test: ' + ', '.join('%d %s' % (n, v) for v, n in sorted(count.items())))
sys.exit(count['FAILED'] + count['not run'] != 0)
