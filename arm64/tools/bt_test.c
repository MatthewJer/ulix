// Host test of the Bluetooth headers (chapter "Bluetooth"): the arithmetic with the examples of the standards, /etc/bt.conf, report maps.
#include <stdio.h>
#include <sys/stat.h>
#include "btconf.h"
#include "btcrypto.h"
#include "hidmap.h"

static int fails;
#define CHECK(c, what) do { int ok_ = (c); printf ("  %s %s\n", ok_ ? "ok:  " : "FAIL:", what); if (!ok_) fails++; } while (0)

static void unhex (const char *t, unsigned char *out, int n, int turn) {      // turn: the standards write the last byte of the air first
  for (int i = 0; i < n; i++) { unsigned v; sscanf (t + 2 * i, "%2x", &v); out[turn ? n - 1 - i : i] = v; }
}

static void crypto (void) {
  unsigned char k[16], a[16], b[16], out[16], want[16], preq[7], pres[7], ia[6], ra[6];
  unhex ("000102030405060708090a0b0c0d0e0f", k, 16, 0);  unhex ("00112233445566778899aabbccddeeff", a, 16, 0);
  unhex ("69c4e0d86a7b0430d8cdb78070b4c55a", want, 16, 0);
  aes128 (k, a, out);
  CHECK (!memcmp (out, want, 16), "AES-128: the example of FIPS 197, appendix C.1");
  memset (k, 0, 16);
  unhex ("5783D52156AD6F0E6388274EC6702EE0", a, 16, 1);  unhex ("07071000000101", preq, 7, 1);  unhex ("05000800000302", pres, 7, 1);
  unhex ("A1A2A3A4A5A6", ia, 6, 1);  unhex ("B1B2B3B4B5B6", ra, 6, 1);  unhex ("1e1e3fef878988ead2a74dc5bef13b86", want, 16, 1);
  smp_c1 (k, a, preq, pres, 1, ia, 0, ra, out);
  CHECK (!memcmp (out, want, 16), "c1: the example of the Bluetooth core specification (Vol 3, Part H, 2.2.3)");
  unhex ("000F0E0D0C0B0A091122334455667788", a, 16, 1);  unhex ("010203040506070899AABBCCDDEEFF00", b, 16, 1);  unhex ("9a1fe1f0e8b0f49b5b4216ae796da062", want, 16, 1);
  smp_s1 (k, a, b, out);
  CHECK (!memcmp (out, want, 16), "s1: the example of the core specification (2.2.4)");
}

static void conf (const char *path) {
  struct bt_device d, e, list[8];
  char line[600];
  CHECK (bc_parse ("device addr=DC:2C:26:11:22:33 type=classic kind=keyboard name=\"A \\\"b\\\"\" key=00112233445566778899aabbccddeeff", &d) == 1 && d.addr[0] == 0xdc && d.type == BT_CLASSIC &&
         d.kind == KIND_KEYBOARD && !strcmp (d.name, "A \"b\"") && d.key[15] == 0xff, "a classic keyboard, a quote in the name");
  CHECK (bc_format (&d, line, sizeof line) > 0 && bc_parse (line, &e) == 1 && !memcmp (&d, &e, sizeof d), "written and read again: the same");
  static const char *const wrong[] = { "# device", "", "device addr=DC:2C:26:11:22:33 type=classic kind=keyboard", "device addr=DC:2C:26:11:22 type=classic kind=mouse key=00112233445566778899aabbccddeeff",
    "device addr=DC:2C:26:11:22:33 type=wild kind=mouse key=00112233445566778899aabbccddeeff", "device addr=DC:2C:26:11:22:33 type=classic kind=mouse key=00112233445566778899aabbccddeeff00",
    "device addr=DC:2C:26:11:22:33 type=classic kind=other key=00112233445566778899aabbccddeeff" };
  int bad = 0;
  for (unsigned i = 0; i < sizeof wrong / sizeof wrong[0]; i++) bad += bc_parse (wrong[i], &e);
  CHECK (bad == 0, "lines with mistakes are refused");
  FILE *f = fopen (path, "w");
  fputs ("# mine\nfuture setting\n", f);  fclose (f);
  e = d;  e.addr[5] = 0x44;  e.type = BT_RANDOM;  e.kind = KIND_MOUSE;  e.ediv = 0x1a2b;  e.rand[7] = 9;
  CHECK (bc_store (path, d.addr, &d) == 0 && bc_store (path, e.addr, &e) == 0 && bc_store (path, d.addr, &d) == 0 && bc_load (path, list, 8) == 2, "two devices, one stored twice: two lines");
  CHECK (!memcmp (&list[0], &e, sizeof e) && !memcmp (&list[1], &d, sizeof d), "both are as they were");
  struct stat st;
  CHECK (stat (path, &st) == 0 && (st.st_mode & 0777) == 0600, "mode 0600");
  CHECK (bc_store (path, d.addr, 0) == 0 && bc_load (path, list, 8) == 1 && list[0].addr[5] == 0x44, "one is removed");
  char text[2000];
  wc_read_file (path, text, sizeof text);
  CHECK (strstr (text, "# mine\nfuture setting\n") == text, "lines that we do not understand are kept");
  unlink (path);
}

static const unsigned char keyboard[] = { 0x05,0x01,0x09,0x06,0xa1,0x01,0x85,0x01,0x05,0x07,0x19,0xe0,0x29,0xe7,0x15,0x00,0x25,0x01,0x75,0x01,0x95,0x08,0x81,0x02,0x95,0x01,0x75,0x08,0x81,0x01,
  0x95,0x05,0x75,0x01,0x05,0x08,0x19,0x01,0x29,0x05,0x91,0x02,0x95,0x01,0x75,0x03,0x91,0x01,0x95,0x06,0x75,0x08,0x15,0x00,0x25,0x65,0x05,0x07,0x19,0x00,0x29,0x65,0x81,0x00,0xc0 };
static const unsigned char mouse12[] = { 0x05,0x01,0x09,0x02,0xa1,0x01,0x85,0x02,0x09,0x01,0xa1,0x00,0x05,0x09,0x19,0x01,0x29,0x05,0x15,0x00,0x25,0x01,0x95,0x05,0x75,0x01,0x81,0x02,0x95,0x01,0x75,0x03,0x81,0x01,
  0x05,0x01,0x09,0x30,0x09,0x31,0x16,0x01,0xf8,0x26,0xff,0x07,0x75,0x0c,0x95,0x02,0x81,0x06,0x09,0x38,0x15,0x81,0x25,0x7f,0x75,0x08,0x95,0x01,0x81,0x06,0xc0,0xc0 };
static const unsigned char bitmap[] = { 0x05,0x01,0x09,0x06,0xa1,0x01,0x05,0x07,0x19,0xe0,0x29,0xe7,0x15,0x00,0x25,0x01,0x75,0x01,0x95,0x08,0x81,0x02,0x19,0x00,0x29,0x77,0x95,0x78,0x81,0x02,0xc0 };

static void maps (void) {
  static struct hid_map m;
  static struct hid_state s;
  hid_parse (keyboard, sizeof keyboard, &m);
  CHECK (hid_kinds (&m, 1) == 1 && hid_kinds (&m, 2) == 0 && m.n == 14, "keyboard: 8 modifiers and 6 keys in report 1");
  hid_decode (&m, 1, (unsigned char[]) { 0x02, 0, 0x04, 0x1d, 0, 0, 0, 0 }, 8, &s);
  CHECK (s.keys[0] == 2 && s.keys[2] == 4 && s.keys[3] == 0x1d && !s.keys[4], "Shift, A and Z");
  hid_parse (mouse12, sizeof mouse12, &m);
  CHECK (hid_kinds (&m, 2) == 2 && m.n == 6, "mouse: three of five buttons, X, Y, wheel in report 2");
  hid_decode (&m, 2, (unsigned char[]) { 0x02, 0xd4, 0x5e, 0xff, 0xff }, 5, &s);      // X = 0xed4 = -300, Y = 0xff5 = -11
  CHECK (s.buttons == 2 && s.dx == -300 && s.dy == -11 && s.wheel == -1, "right button, -300, -11, wheel -1 (12-bit fields across bytes)");
  hid_decode (&m, 2, (unsigned char[]) { 0x01, 0x2c }, 2, &s);
  CHECK (s.buttons == 1 && s.dx == 44 && s.dy == 0, "a report that is too short reads as zeros");
  hid_parse (bitmap, sizeof bitmap, &m);
  hid_decode (&m, 0, (unsigned char[]) { 0x01, 0x10, 0, 0, 0x20 }, 5, &s);            // bit 4 = A, bit 29 = Z
  CHECK (s.keys[0] == 1 && s.keys[2] == 4 && s.keys[3] == 0x1d, "a keyboard with one bit for each key, without report numbers");
  int crashed = 0;
  unsigned seed = 1;
  for (int round = 0; round < 200000; round++) {                                  // whatever a stranger sends: no access outside of the arrays (run with -fsanitize to see one)
    unsigned char junk[64];
    for (int i = 0; i < 64; i++) { seed = seed * 1103515245 + 12345;  junk[i] = seed >> 16; }
    hid_parse (junk, 64, &m);  hid_decode (&m, junk[0], junk, 20, &s);
    if (m.n > HID_FIELDS) crashed = 1;
  }
  CHECK (!crashed, "200000 maps of random bytes");
}

int main (int argc, char **argv) {
  printf ("bt host test\n");
  crypto ();  conf (argc > 1 ? argv[1] : "/tmp/ulix-bt-test.conf");  maps ();
  printf ("bt host test: %s\n", fails ? "FAILED" : "all passed");
  return fails != 0;
}
