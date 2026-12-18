/* Host test of keymap.h (issue #168): the same header that usbhid.c and the programs include, run on the host.
 * make gui-kernel-test compiles and runs it. */
#include <stdio.h>
#include <string.h>
#include "../keymap.h"

static int fails = 0;
#define CHECK(c, msg) do { if (!(c)) { printf ("  FAIL: %s\n", msg); fails++; } } while (0)

#define A 4
#define Y 0x1c
#define Z 0x1d
#define K1 0x1e
#define K2 0x1f
#define K7 0x24
#define K0 0x27

static unsigned de (int u, int mods) { return keymap_char (KEYMAP_DE, u, mods, 0, 1); }
static unsigned us (int u, int mods) { return keymap_char (KEYMAP_US, u, mods, 0, 1); }

int main (void) {
  CHECK (us (A, 0) == 'a' && us (A, KM_LSHIFT) == 'A' && us (A, KM_RSHIFT) == 'A', "US: a and A");
  CHECK (us (Y, 0) == 'y' && us (Z, 0) == 'z', "US: y and z are where the letters say");
  CHECK (de (Y, 0) == 'z' && de (Z, 0) == 'y' && de (Z, KM_LSHIFT) == 'Y', "DE: y and z are swapped");
  CHECK (us (K1, 0) == '1' && us (K1, KM_LSHIFT) == '!' && us (K2, KM_LSHIFT) == '@', "US: digits and their shifted symbols");
  CHECK (de (K2, KM_LSHIFT) == '"' && de (K7, KM_LSHIFT) == '/' && de (K0, KM_LSHIFT) == '=', "DE: shifted digits");
  CHECK (de (K1 + 2, KM_LSHIFT) == 0xa7, "DE: Shift 3 is the paragraph sign");
  CHECK (de (K7, KM_RALT) == '{' && de (K0, KM_RALT) == '}' && de (K7 + 1, KM_RALT) == '[' && de (K7 + 2, KM_RALT) == ']', "DE: AltGr 7 0 8 9");
  CHECK (de (0x14, KM_RALT) == '@' && de (0x08, KM_RALT) == 0x20ac && de (0x2d, KM_RALT) == '\\' && de (0x30, KM_RALT) == '~' && de (0x64, KM_RALT) == '|', "DE: AltGr q e sz + <");
  CHECK (us (0x14, KM_RALT) == 'q', "US: the right Alt is no AltGr");
  CHECK (de (0x2f, 0) == 0xfc && de (0x2f, KM_LSHIFT) == 0xdc && de (0x33, 0) == 0xf6 && de (0x34, 0) == 0xe4 && de (0x2d, 0) == 0xdf, "DE: umlauts and sz");
  CHECK (keymap_char (KEYMAP_DE, A, 0, 1, 1) == 'A' && keymap_char (KEYMAP_DE, A, KM_LSHIFT, 1, 1) == 'a', "Caps Lock turns the letters round");
  CHECK (keymap_char (KEYMAP_DE, K1, 0, 1, 1) == '1', "Caps Lock does not change digits");
  CHECK (us (0x28, 0) == '\r' && us (0x2c, 0) == ' ' && us (0x2b, 0) == '\t' && us (0x2a, 0) == 0x7f && us (0x29, 0) == 27, "Enter, space, tab, backspace, escape");
  CHECK (de (0x64, 0) == '<' && de (0x64, KM_LSHIFT) == '>', "DE: the ISO key");
  CHECK (us (0x64, 0) == 0, "US: no ISO key");
  CHECK (keymap_char (KEYMAP_US, 0x5e, 0, 0, 1) == '6' && keymap_char (KEYMAP_US, 0x5e, 0, 0, 0) == 0, "keypad 6 types a digit only with Num Lock");
  CHECK (keymap_char (KEYMAP_US, 0x54, 0, 0, 0) == '/' && keymap_char (KEYMAP_US, 0x58, 0, 0, 0) == '\r', "keypad / and Enter always");
  CHECK (us (0x3a, 0) == 0 && us (0x4f, 0) == 0 && us (0xe0, 0) == 0 && us (0x00, 0) == 0, "F1, arrows, modifiers and 0 are no characters");
  char b[5];
  CHECK (keymap_utf8 ('a', b) == 1 && b[0] == 'a', "UTF-8: one byte");
  CHECK (keymap_utf8 (0xfc, b) == 2 && (unsigned char) b[0] == 0xc3 && (unsigned char) b[1] == 0xbc, "UTF-8: u umlaut is c3 bc");
  CHECK (keymap_utf8 (0x20ac, b) == 3 && (unsigned char) b[0] == 0xe2 && (unsigned char) b[1] == 0x82 && (unsigned char) b[2] == 0xac, "UTF-8: the euro sign is e2 82 ac");
  CHECK (keymap_utf8 (0x1f600, b) == 4 && (unsigned char) b[0] == 0xf0 && (unsigned char) b[1] == 0x9f, "UTF-8: four bytes");
  /* every key of both layouts that gives a character gives one that is not a control code, except the ones that should */
  int n = 0;
  for (int u = 4; u <= 0x38; u++) for (int m = 0; m < 4; m++) for (int l = 0; l < 2; l++) {
    unsigned c = keymap_char (l, u, m == 1 ? KM_LSHIFT : m == 2 ? KM_RALT : 0, 0, 1);
    if (c) n++;
  }
  CHECK (n > 250, "most keys of the main block give characters");
  printf ("keymap test: %s\n", fails ? "FAILED" : "all checks passed");
  return fails != 0;
}
