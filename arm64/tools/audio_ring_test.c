// Host test of the ring buffer of /dev/audio (lit/sound.nw): what goes in comes out in order, a full ring takes no more,
// a missing part is silence, and the indexes may wrap around 2^32.
#include <assert.h>
#include <stdio.h>
#include "audioring.h"

static struct audio_ring r;

int main (void) {
  unsigned in[3000], out[3000], next = 1, expect = 1;
  r.head = r.tail = 0xffffff00u;                              // wraps during the test
  for (int round = 0; round < 1000; round++) {
    for (int i = 0; i < 3000; i++) in[i] = next + i;
    next += ring_put (&r, in, 100 + round * 7 % 2900);
    assert (ring_count (&r) <= RING_FRAMES);
    unsigned n = 1 + round * 13 % 2000, real = ring_get (&r, out, n);
    for (unsigned i = 0; i < n; i++) assert (out[i] == (i < real ? expect + i : 0));
    expect += real;
  }
  while (ring_put (&r, in, 3000)) ;
  assert (ring_count (&r) == RING_FRAMES && ring_put (&r, in, 1) == 0);
  puts ("audio ring test: all passed");
  return 0;
}
