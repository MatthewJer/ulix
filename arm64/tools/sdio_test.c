// Host test of the pure parts of the SDIO driver (lit/wifi.nw, sdiocalc.h) and of the register-access rule of the Arasan controller (lit/disks.nw, sdhci.h).
// It checks arguments, answers, the cutting of a transfer and the CIS walk against values written down from the SDIO specification.
// It says nothing about the wires, the pins or the chip: that is for a board.
#include <assert.h>
#include <stdio.h>
#include <string.h>
typedef unsigned char u8;  typedef unsigned int u32;  typedef unsigned long u64;
#include "sdiocalc.h"

#define SDHCI_HOST_TEST
#include "sdhci.h"

static u8 cis[64];
static int rd (void *ctx, u32 addr, u8 *v) { (void) ctx; if (addr >= sizeof cis) return -1; *v = cis[addr]; return 0; }

int main (void) {
  // CMD52: read of CCCR byte 0x02 of function 0, and write of 0x04 to FBR 0x110 (function 0 address): the bits of the specification
  assert (sdio_cmd52_arg (0, 0, 0x02, 0) == 0x00000400);
  assert (sdio_cmd52_arg (1, 0, 0x110, 0x04) == 0x80000000u + (0x110u << 9) + 4);
  assert (sdio_cmd52_arg (1, 1, 0x1000a, 0xff) == 0x80000000u + (1u << 28) + (0x1000au << 9) + 0xff);
  assert (sdio_cmd52_arg (0, 7, 0x1ffff, 0) == (7u << 28) + (0x1ffffu << 9));
  // CMD53: block mode, incrementing, function 2, count 3; byte mode 512 bytes is count 0
  assert (sdio_cmd53_arg (1, 2, 1, 1, 0, 3) == 0x80000000u + (2u << 28) + (1u << 27) + (1u << 26) + 3);
  assert (sdio_cmd53_arg (0, 1, 0, 1, 0x8000, 512) == (1u << 28) + (1u << 26) + (0x8000u << 9));
  assert (sdio_cmd53_arg (0, 2, 0, 0, 0x8000, 64) == (2u << 28) + (0x8000u << 9) + 64);
  assert ((sdio_cmd53_arg (0, 1, 0, 1, 0, 513) & 0x1ff) == 1);            // the count field has 9 bits only

  // R5: data in the low byte, errors in bits 15..8; the state bits 13..12 are no error
  assert (sdio_r5_ok (0x00002055) && sdio_r5_data (0x00002055) == 0x55);
  assert (!sdio_r5_ok (0x00008000) && !sdio_r5_ok (0x00004000) && !sdio_r5_ok (0x00000800) && !sdio_r5_ok (0x00000200) && !sdio_r5_ok (0x00000100));
  assert (sdio_r5_ok (0x00001000) && sdio_r5_ok (0x00002000) && sdio_r5_ok (0x00003000));
  // R4: ready, two functions, no memory, 3.3 V windows
  u32 r4 = 0x80000000u | (2u << 28) | 0x00ff8000u;
  assert (sdio_r4_ready (r4) && sdio_r4_functions (r4) == 2 && !sdio_r4_memory (r4) && sdio_r4_ocr (r4) == 0xff8000);
  assert ((sdio_r4_ocr (r4) & SDIO_OCR_3V3) == SDIO_OCR_3V3);
  assert (!sdio_r4_ready (0x20ff8000) && sdio_r4_memory (0x08000000));
  assert (SDIO_FBR (1, SDIO_FBR_BLKSIZE) == 0x110 && SDIO_FBR (2, SDIO_FBR_BLKSIZE + 1) == 0x211);

  // the cutting of a transfer: byte mode without a block size, blocks with one, the rest in bytes, the limits 512 and 511 blocks
  int block;  u32 count;
  assert (sdio_chunk (100, 0, &block, &count) == 100 && !block && count == 100);
  assert (sdio_chunk (2000, 0, &block, &count) == 512 && !block && count == 512);
  assert (sdio_chunk (63, 64, &block, &count) == 63 && !block && count == 63);
  assert (sdio_chunk (64, 64, &block, &count) == 64 && block && count == 1);
  assert (sdio_chunk (200, 64, &block, &count) == 192 && block && count == 3);
  assert (sdio_chunk (8, 64, &block, &count) == 8 && !block);
  assert (sdio_chunk (300000, 512, &block, &count) == 511 * 512 && block && count == 511);
  u32 left = 100000, total = 0;                                              // a loop of pieces ends exactly
  while (left) { u32 n = sdio_chunk (left, 64, &block, &count); assert (n > 0 && n <= left); left -= n; total += n; }
  assert (total == 100000);

  // the CIS: a padding byte, an unrelated tuple, then the manufacturer tuple of Broadcom (0x02d0) with a card number
  memset (cis, 0xff, sizeof cis);
  u8 tuples[] = { 0x00, 0x15, 0x03, 'a', 'b', 'c', 0x20, 0x04, 0xd0, 0x02, 0xe8, 0xa9, 0xff };
  memcpy (cis + 4, tuples, sizeof tuples);
  u32 v = 0, d = 0;
  assert (sdio_cis_manfid (rd, 0, 4, &v, &d) == 0 && v == 0x02d0 && d == 0xa9e8);
  cis[4 + 6] = 0x21;                                                         // no manufacturer tuple any more: the end mark is found
  assert (sdio_cis_manfid (rd, 0, 4, &v, &d) != 0);
  assert (sdio_cis_manfid (rd, 0, 60, &v, &d) != 0);                         // a pointer into nothing
  for (int i = 0; i < 64; i++) cis[i] = 0x00;                                // a table of padding only: the loop ends
  assert (sdio_cis_manfid (rd, 0, 0, &v, &d) != 0);
  for (int i = 0; i < 64; i += 2) { cis[i] = 0x30; cis[i + 1] = 0; }         // a table of empty tuples without end: bounded
  assert (sdio_cis_manfid (rd, 0, 0, &v, &d) != 0);

  // the Arasan accepts whole words only: an 8 or 16 bit write is a change of the word that was read
  assert (sdhci_merge (0x11223344, 0x2f, 1, 0x01) == 0x01223344);            // reset register: the top byte of the word 0x2c
  assert (sdhci_merge (0x11223344, 0x2c, 2, 0xaaaa) == 0x1122aaaa);          // clock control: the low half
  assert (sdhci_merge (0x11223344, 0x2e, 1, 0x0e) == 0x110e3344);            // data timeout: the third byte
  assert (sdhci_merge (0x11223344, 0x06, 2, 0x0005) == 0x00053344);          // block count: the upper half of the word 0x04
  assert (sdhci_merge (0x11223344, 0x28, 1, 0x02) == 0x11223302);
  assert (sdhci_merge (0xffffffff, 0x29, 1, 0x00) == 0xffff00ff);
  puts ("sdio test: all passed");
  return 0;
}
