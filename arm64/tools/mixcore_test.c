// Host test of the mixing arithmetic of the sound mixer (lit/mixer.nw, libc/mixcore.h): the sum is exact, saturates instead of wrapping,
// volumes work, the output is as long as the longest stream, the queue survives the wrap-around of its counters, and the conversion
// between 44100 and 48000 Hz has the right length and keeps constants and ramps.
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "mixcore.h"

static struct mix_stream a, b;

// puts n frames (left = l, right = r) into the stream
static void put_const (struct mix_stream *s, int n, int l, int r) {
  for (int i = 0; i < n; i++) {
    unsigned char f[4] = { l & 255, (l >> 8) & 255, r & 255, (r >> 8) & 255 };
    mix_put (s, f, 4);
  }
}

static unsigned mix2 (int out, int master, short *buf, unsigned max) {
  struct mix_stream *s[2] = { &a, &b };
  return mix_period (s, 2, out, master, buf, max);
}

int main (void) {
  static short buf[2 * 100000];
  unsigned n;

  // the sum of two streams is exact, on both channels
  mix_init (&a, 48000, 100);  mix_init (&b, 48000, 100);
  put_const (&a, 100, 1000, -500);  put_const (&b, 100, 2000, 300);
  a.eof = b.eof = 1;
  n = mix2 (48000, 100, buf, 1000);
  assert (n == 100);
  for (unsigned i = 0; i < n; i++) assert (buf[2 * i] == 3000 && buf[2 * i + 1] == -200);
  assert (mix_queued (&a) == 0 && mix_queued (&b) == 0);

  // saturation: 30000 + 30000 is 32767 (not -5536), -30000 - 30000 is -32768
  mix_init (&a, 48000, 100);  mix_init (&b, 48000, 100);
  put_const (&a, 10, 30000, -30000);  put_const (&b, 10, 30000, -30000);
  a.eof = b.eof = 1;
  n = mix2 (48000, 100, buf, 1000);
  assert (n == 10 && buf[0] == 32767 && buf[1] == -32768);

  // the volume of a client (50 percent, 200 percent) and the master volume
  mix_init (&a, 48000, 50);  mix_init (&b, 48000, 200);
  put_const (&a, 10, 10000, 10000);  put_const (&b, 10, 1000, -1000);
  a.eof = b.eof = 1;
  n = mix2 (48000, 100, buf, 1000);
  assert (n == 10 && buf[0] == 5000 + 2000 && buf[1] == 5000 - 2000);
  mix_init (&a, 48000, 100);  mix_init (&b, 48000, 100);
  put_const (&a, 10, 10000, 10000);
  a.eof = 1;
  n = mix2 (48000, 10, buf, 1000);
  assert (n == 10 && buf[0] == 1000);
  mix_init (&a, 48000, 0);
  put_const (&a, 10, 10000, 10000);
  a.eof = 1;
  n = mix2 (48000, 100, buf, 1000);
  assert (n == 10 && buf[0] == 0);                           // volume 0 still takes the frames (it is silence, not a missing stream)

  // streams of different length: the output is as long as the longest, the sum only where both have frames
  mix_init (&a, 48000, 100);  mix_init (&b, 48000, 100);
  put_const (&a, 1000, 100, 100);  put_const (&b, 400, 10, 10);
  a.eof = b.eof = 1;
  n = mix2 (48000, 100, buf, 5000);
  assert (n == 1000);
  for (unsigned i = 0; i < 1000; i++) assert (buf[2 * i] == (i < 400 ? 110 : 100));

  // a period of at most "max" frames: the rest stays queued
  mix_init (&a, 48000, 100);
  put_const (&a, 3000, 7, 7);
  a.eof = 1;
  struct mix_stream *only[2] = { &a, 0 };
  n = mix_period (only, 2, 48000, 100, buf, 1024);
  assert (n == 1024 && mix_queued (&a) == 3000 - 1024);

  // no stream, nothing playing: no frames. A stream with one frame that has not ended waits (interpolation needs the next one)
  mix_init (&a, 48000, 100);  mix_init (&b, 48000, 100);
  assert (mix2 (48000, 100, buf, 100) == 0);
  put_const (&a, 1, 5, 5);
  assert (mix2 (48000, 100, buf, 100) == 0 && mix_queued (&a) == 1);
  a.eof = 1;
  assert (mix2 (48000, 100, buf, 100) == 1 && buf[0] == 5 && mix_queued (&a) == 0);

  // frames that arrive in pieces of 3 bytes, and a counter that wraps around 2^32
  mix_init (&a, 48000, 100);
  a.head = a.tail = 0xffffff00u;
  unsigned char bytes[4 * 5000];
  for (int i = 0; i < 5000; i++) { bytes[4 * i] = i & 255;  bytes[4 * i + 1] = (i >> 8) & 127;  bytes[4 * i + 2] = 0;  bytes[4 * i + 3] = 0; }
  int sent = 0, got = 0;
  while (got < 5000) {
    unsigned room = mix_room (&a), piece = 3 < room ? 3 : room;
    if (sent < 4 * 5000 && piece) { if ((int) piece > 4 * 5000 - sent) piece = 4 * 5000 - sent;  mix_put (&a, bytes + sent, piece);  sent += piece; }
    struct mix_stream *one[1] = { &a };
    a.eof = sent == 4 * 5000;
    unsigned k = mix_period (one, 1, 48000, 100, buf, 7);
    for (unsigned i = 0; i < k; i++) assert (buf[2 * i] == (short) (got + i));
    got += k;
  }
  assert (got == 5000 && mix_queued (&a) == 0);

  // conversion: 44100 -> 48000 gives 48000 frames from 44100 (give or take one), 48000 -> 44100 the other way
  static const int rates[3][2] = { { 44100, 48000 }, { 48000, 44100 }, { 8000, 48000 } };
  for (int t = 0; t < 3; t++) {
    int in = rates[t][0], out = rates[t][1], frames = in;     // one second
    mix_init (&a, in, 100);
    static short blk[2 * 1000];
    unsigned total = 0;
    int i = 0;
    while (total < 200000) {
      unsigned chunk = 500 < mix_room (&a) / 4 ? 500 : mix_room (&a) / 4;
      if (i < frames) { if ((int) chunk > frames - i) chunk = frames - i;  put_const (&a, chunk, 12345, -12345);  i += chunk; }
      a.eof = i == frames;
      struct mix_stream *one[1] = { &a };
      unsigned k = mix_period (one, 1, out, 100, blk, 1000);
      for (unsigned j = 0; j < k; j++) assert (blk[2 * j] == 12345 && blk[2 * j + 1] == -12345);      // a constant stays constant
      total += k;
      if (a.eof && k == 0) break;
    }
    assert (total + 2 >= (unsigned) out && total <= (unsigned) out + 2 + out / in);    // (the step is rounded down; the last frame is held until the next one would be due)
    printf ("  %5d -> %5d Hz: %u frames from %d\n", in, out, total, frames);
  }

  // a ramp stays a ramp: the converted frames increase evenly (44100 -> 48000: the step is 0.91875 of a frame)
  mix_init (&a, 44100, 100);
  for (int i = 0; i < 2000; i++) { unsigned char f[4] = { (i * 10) & 255, ((i * 10) >> 8) & 255, 0, 0 };  mix_put (&a, f, 4); }
  a.eof = 1;
  struct mix_stream *one[1] = { &a };
  n = mix_period (one, 1, 48000, 100, buf, 100000);
  assert (n >= 2177 && n <= 2179);                             // 2000 * 48000 / 44100 = 2176.9
  for (unsigned i = 0; i + 1 < n - 2; i++) {
    double want = i * 10.0 * 44100 / 48000;
    assert (fabs (buf[2 * i] - want) <= 2.0);                 // (the rounded step drifts by a fraction of a frame)
  }

  // two sines: the mix is the sum of the two, sample by sample (computed here in doubles), the master volume scales it
  enum { N = 4000 };                                             // (the queue holds 4096 frames)
  mix_init (&a, 48000, 100);  mix_init (&b, 48000, 100);
  short sa[N], sb[N];
  for (int i = 0; i < N; i++) {
    sa[i] = (short) (9000 * sin (2 * M_PI * 440 * i / 48000));
    sb[i] = (short) (7000 * sin (2 * M_PI * 660 * i / 48000));
    unsigned char fa[4] = { sa[i] & 255, (sa[i] >> 8) & 255, 0, 0 }, fb[4] = { sb[i] & 255, (sb[i] >> 8) & 255, 0, 0 };
    mix_put (&a, fa, 4);  mix_put (&b, fb, 4);
  }
  a.eof = b.eof = 1;
  n = mix2 (48000, 50, buf, N);
  assert (n == N);
  for (int i = 0; i < N; i++) assert (buf[2 * i] == (sa[i] + sb[i]) * 50 / 100 && buf[2 * i + 1] == 0);

  puts ("mixcore test: all passed");
  return 0;
}
