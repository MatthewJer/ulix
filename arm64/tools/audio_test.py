#!/usr/bin/env python3
"""Test of /dev/audio: usage: audio_test.py ulix-shell.bin DISK.img
       audio_test.py kernel8-shell.img sd.img raspi4b      (the PWM probe must notice that qemu has no PWM)

Logs in on the serial console of qemu "virt" (no PWM: the null driver takes the samples at the right speed) and runs /musl/play:
the sine tones (3 s at 48 kHz) and a WAV file that the program writes itself (1 s, mono, 44.1 kHz). Checked: every frame that
was written was fetched by the driver, the writer was slowed down to real time (it slept while the ring was full), and both
rates work. It says nothing about the PWM hardware, which qemu does not have.
"""
import re, subprocess, sys, threading, time

kernel, disk = sys.argv[1:3]
if sys.argv[3:] == ["raspi4b"]:
    machine = ["-M", "raspi4b", "-dtb", "rpi4-qemu.dtb", "-drive", "file=%s,if=sd,format=raw" % disk]
else:
    machine = ["-M", "virt", "-cpu", "cortex-a72", "-m", "128", "-drive", "file=%s,format=raw,if=none,id=hd0" % disk, "-device", "virtio-blk-device,drive=hd0"]
qemu = subprocess.Popen(["qemu-system-aarch64", *machine, "-display", "none", "-monitor", "none", "-serial", "stdio", "-kernel", kernel, "-snapshot"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
text = [""]
def reader():
    while True:
        data = qemu.stdout.read1(4096)
        if not data: return
        text[0] += data.decode("latin1")
threading.Thread(target=reader, daemon=True).start()

fails = 0
def check(cond, msg):
    global fails
    print("  %s %s" % ("ok:  " if cond else "FAIL:", msg))
    if not cond: fails += 1
def expect(pattern, seconds=60):
    end = time.time() + seconds
    while time.time() < end:
        m = re.search(pattern, text[0])
        if m: return m
        time.sleep(0.1)
    return None
def send(s):
    for c in s:
        qemu.stdin.write(c.encode()); qemu.stdin.flush(); time.sleep(0.03)
def run(command, pattern, seconds=60):
    text[0] = ""
    start = time.time()
    send(command + "\n")
    m = expect(pattern, seconds)
    return m, time.time() - start

DONE = r"play: done, (\d+) Hz, (\d+) frames since boot, (\d+) underruns, null driver"
try:
    check(expect(r"ulix login: ", 120), "the system is up")
    time.sleep(2)
    send("root\n"); expect(r"Password: ", 30); send("root\n")
    time.sleep(3)
    m, took = run("/musl/play", DONE)
    check(m, "play: the sine tones were played")
    check(m and m.group(1, 2) == ("48000", "144000"), "all 144000 frames (3 s at 48 kHz) were fetched")
    check(2.8 < took < 20, "the writer slept while the ring was full (%.1f s for 3 s of sound)" % took)
    m, took = run("/musl/play -w /tmp/chord.wav", DONE)
    check(m and m.group(1, 2) == ("44100", "188100"), "a WAV file (mono, 44.1 kHz, 1 s) was written and played completely")
    m, took = run("/musl/play /tmp/chord.wav", DONE)
    check(m and m.group(2) == "232200", "the same file played again from the disk")
    m, took = run("cat /dev/kmsg", r"audio: stop, \d+ frames", 30)
    check(m and "audio: driver null" in text[0], "the messages of the driver are in /dev/kmsg")
finally:
    qemu.kill(); qemu.wait()
if fails: print("--- end of the console log ---\n" + text[0][-3000:])
print("audio test: %s" % ("all passed" if fails == 0 else "%d FAILED" % fails))
sys.exit(1 if fails else 0)
