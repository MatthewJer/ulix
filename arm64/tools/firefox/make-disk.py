#!/usr/bin/env python3
"""A root disk with Firefox: everything of disk.img and the packaged browser in /firefox, the C library as dynamic linker and fonts. The ordinary root
disk (128 MByte) is too small for it. usage: make-disk.py DISK.IMG PACKAGE-DIRECTORY RESULT.IMG [PATH=HOSTFILE ...]"""
import os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS, ARM64 = os.path.dirname(HERE), os.path.dirname(os.path.dirname(HERE))
FONTS = os.path.join(ARM64, '../third_party/opensans')
disk, package, result = sys.argv[1:4]

def tool(name, *args): subprocess.run([sys.executable, os.path.join(TOOLS, name), *args], check=True, stdout=subprocess.DEVNULL)

programs = [os.path.join(package, n) for n in ('firefox', 'firefox-bin', 'pingsender')]                    # they speak the system calls of Linux
subprocess.run([sys.executable, os.path.join(TOOLS, 'mark_musl.py'), *programs], check=True)
dirs, files = ['/firefox'], []
for top, subs, names in os.walk(package, followlinks=True):
    there = '/firefox' + top[len(package.rstrip('/')):]
    dirs += [there + '/' + d for d in sorted(subs)]
    files += [(there + '/' + n, os.path.join(top, n)) for n in sorted(names)]
dirs += ['/usr/share/fonts']
files += [('/usr/share/fonts/' + n, os.path.join(FONTS, n)) for n in ('OpenSans-Regular.ttf', 'OpenSans-Bold.ttf')]
paths = result + '.path'                                     # where musl's dynamic linker looks for libraries: Firefox loads its own by their names
open(paths, 'w').write('/lib\n/firefox\n')
rc = result + '.rc'                                          # the sound mixer runs from the start: Firefox has no other way to the loudspeaker
open(rc, 'w').write(open(os.path.join(ARM64, 'etc/rc.conf')).read().replace('mixd_enable="NO"', 'mixd_enable="YES"'))
starter = result + '.starter'                                # /musl/firefox
subprocess.run([os.path.join(ARM64, 'libc/musl-cc'), '-O1', '-o', starter, os.path.join(HERE, 'launch.c')], check=True,
               env=dict(os.environ, MUSL_LDSCRIPT=os.path.join(ARM64, 'libc/musl.ld')))
subprocess.run([sys.executable, os.path.join(TOOLS, 'mark_musl.py'), starter], check=True)
files += [('/etc/ld-musl-aarch64.path', paths), ('/etc/rc.conf', rc), ('/musl/firefox', starter),
          ('/firefox/test-page.html', os.path.join(HERE, 'test-page.html'))]     # for start_test.py and window_test.py
files += [tuple(a.split('=', 1)) for a in sys.argv[4:]]
size = sum(os.path.getsize(f) for _, f in files)
zones = (os.path.getsize(disk) + size * 101 // 100) // 1024 + 200 * 1024          # and 200 MByte for the profile and the cache
tool('minix_mkfs.py', result, str(zones), '--inodes=%d' % (8000 + len(files)))
tool('minix_copy.py', disk, result)
tool('minix_add.py', result, *['--mkdir=' + d for d in dirs], *['%s=%s' % f for f in files],
     *['--chmod=%s:755' % name for name, host in files if open(host, 'rb').read(4) == b'\x7fELF'])
os.remove(paths)
os.remove(rc)
os.remove(starter)
print('%s: %d MByte, %d files of Firefox with %d MByte' % (result, zones // 1024, len(files), size >> 20))
