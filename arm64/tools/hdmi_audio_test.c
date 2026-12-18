// Host test of the calculations of the HDMI audio driver (lit/sound.nw, hdmicalc.h): clock regeneration (N, CTS), the sample timer,
// channel status, sub-frames with parity, the audio infoframe and its packing. It says nothing about the registers, which only a board can test.
#include <assert.h>
#include <stdio.h>
#include "hdmicalc.h"

int main (void) {
  // N and CTS: the values that the HDMI standard lists for common modes ...
  assert (hdmi_n (48000) == 6144 && hdmi_n (44100) == 6272 && hdmi_n (22050) == 0);
  assert (hdmi_cts (25200, 48000) == 25200 && hdmi_cts (25200, 44100) == 28000);
  assert (hdmi_cts (74250, 48000) == 74250 && hdmi_cts (74250, 44100) == 82500);
  assert (hdmi_cts (148500, 48000) == 148500 && hdmi_cts (148500, 44100) == 165000);
  assert (hdmi_cts (297000, 48000) == 297000 && hdmi_cts (297000, 44100) == 330000);
  // ... and the defining relation 128 fs = f_tmds * N / CTS holds to better than 100 ppm for every clock in the table and some odd ones
  unsigned khz[] = { 25175, 27000, 40000, 65000, 74250, 108000, 148500, 297000, 241500, 154000 };
  for (unsigned i = 0; i < sizeof khz / sizeof *khz; i++)
    for (unsigned r = 44100; r <= 48000; r += 3900) {
      double fs = (double) khz[i] * 1000 * hdmi_n (r) / hdmi_cts (khz[i], r) / 128;
      assert (fs > r * 0.9999 && fs < r * 1.0001);
    }
  assert (hdmi_tmds_khz (1920, 1080) == 148500 && hdmi_tmds_khz (1280, 720) == 74250 && hdmi_tmds_khz (1234, 567) == 0);

  // the sample timer: n / m cycles of 108 MHz per sample, exactly
  unsigned n, m;
  hdmi_smp (HDMI_AUDIO_CLOCK, 48000, &n, &m);  assert (n == 2250 && m == 1);
  hdmi_smp (HDMI_AUDIO_CLOCK, 44100, &n, &m);  assert (n == 120000 && m == 49);
  for (unsigned r = 44100; r <= 48000; r += 3900) {
    hdmi_smp (HDMI_AUDIO_CLOCK, r, &n, &m);
    assert ((unsigned long long) n * r == (unsigned long long) HDMI_AUDIO_CLOCK * m && n <= 0xffffff && m >= 1 && m <= 256);
  }

  // channel status: the 192 bits of the left channel make the bytes back; the right channel differs in the channel number only
  for (unsigned r = 44100; r <= 48000; r += 3900) {
    unsigned char left[24] = {0}, right[24] = {0};
    for (unsigned f = 0; f < HDMI_BLOCK; f++) {
      left[f >> 3]  |= (hdmi_subframe (0, f, 0, r) >> 30 & 1) << (f & 7);
      right[f >> 3] |= (hdmi_subframe (0, f, 1, r) >> 30 & 1) << (f & 7);
    }
    assert (left[0] == 0x04 && !(left[0] & 1) && !(left[0] & 2));                // consumer, audio PCM
    assert (left[3] == (r == 48000 ? 0x02 : 0x00) && left[4] == 0x02);           // sampling frequency, 16 bit words
    assert (left[2] == 0x10 && right[2] == 0x20);
    for (int i = 0; i < 24; i++) if (i != 2) assert (left[i] == right[i]);
    for (int i = 5; i < 24; i++) assert (left[i] == 0);
  }

  // sub-frames: the sample is where S/PDIF wants it, parity makes bits 4 to 31 even, the block start is marked once per block
  int marks = 0;
  for (int s = -32768; s < 32768; s += 257)
    for (unsigned f = 0; f < HDMI_BLOCK; f += 7)
      for (int right = 0; right < 2; right++) {
        unsigned w = hdmi_subframe ((short) s, f, right, 48000);
        assert ((w >> 12 & 0xffff) == (unsigned short) s);
        assert (!(w & 0xf0) && !(w >> 28 & 1) && !(w >> 29 & 1));                // aux bits, validity and user data are 0
        assert (!(__builtin_parity (w >> 4)) && hdmi_parity (w >> 4) == 0 && hdmi_parity (7) == 1);
        if (w & 0xf) { assert ((w & 0xf) == 8 && f == 0 && !right);  marks++; }
      }
  assert (marks > 0);
  assert ((hdmi_subframe (0, 0, 0, 48000) & 0xf) == 8 && (hdmi_subframe (0, 1, 0, 48000) & 0xf) == 0 && (hdmi_subframe (0, 0, 1, 48000) & 0xf) == 0);

  // the audio infoframe: type, version, length, two channels, the sum of all bytes is 0 mod 256
  unsigned char b[14];
  assert (hdmi_audio_infoframe (b) == 14 && b[0] == 0x84 && b[1] == 1 && b[2] == 10 && b[4] == 1);
  unsigned sum = 0;
  for (int i = 0; i < 14; i++) sum += b[i];
  assert ((sum & 0xff) == 0);
  unsigned w[HDMI_PACKET_WORDS];
  hdmi_pack (b, 14, w);
  assert (w[0] == (0x84u | 1u << 8 | 10u << 16) && w[1] == (b[3] | 1u << 8) && w[2] == 0 && w[3] == 0 && w[8] == 0);
  unsigned char c[14];
  for (int i = 0; i < 14; i++) c[i] = 0x10 + i;
  hdmi_pack (c, 14, w);                                                           // 7 bytes make two words: 3 and 4 bytes
  assert (w[0] == 0x121110 && w[1] == 0x16151413 && w[2] == 0x191817 && w[3] == 0x1d1c1b1a);

  puts ("hdmi audio test: all passed");
  return 0;
}
