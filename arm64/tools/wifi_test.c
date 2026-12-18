/* Host test of the pure functions of the Wi-Fi driver (bwfmproto.h): NVRAM conversion, SDPCM and BCDC headers, event parser, scan result parser,
 * merging of networks. No kernel and no qemu: "make wifi-test" compiles and runs this first. The driver against the fake chip is the second part (wifi_test.py). */
#include <stdio.h>
#include <string.h>

typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;

#include "wifi.h"
#include "bwfmproto.h"

static int fails;
#define CHECK(cond, msg) do { if (cond) printf ("  ok:   %s\n", msg); else { printf ("  FAIL: %s\n", msg); fails++; } } while (0)

static void test_nvram (void) {
  const char *text = "# comment\r\nsromrev=11\n\nboardtype=0x06e4\r\n  # not a comment (starts with blanks)\nx=1";
  u8 out[256];
  int n = bwfm_nvram_convert ((const u8 *)text, strlen (text), out, sizeof out);
  u8 expect[256];
  int e = 0;
  const char *lines[] = { "sromrev=11", "boardtype=0x06e4", "  # not a comment (starts with blanks)", "x=1" };
  for (int i = 0; i < 4; i++) { memcpy (expect + e, lines[i], strlen (lines[i]));  e += strlen (lines[i]);  expect[e++] = 0; }
  while (e % 4) expect[e++] = 0;
  CHECK (n == e + 4, "NVRAM: length (text + padding + check word)");
  CHECK (memcmp (out, expect, e) == 0, "NVRAM: comments, empty lines and CR dropped, one NUL per line, padded to 4");
  u32 words = e / 4;
  CHECK (get_le32 (out + e) == (words | (~words << 16)), "NVRAM: check word = words | ~words << 16");
  u8 small[8];
  CHECK (bwfm_nvram_convert ((const u8 *)text, strlen (text), small, sizeof small) == -1, "NVRAM: output buffer too small is refused");
}

static void test_sdpcm (void) {
  u8 h[12];
  struct sdpcm_header d;
  sdpcm_put_header (h, 0x123, 0xfe, SDPCM_CHANNEL_DATA);
  CHECK (h[0] == 0x23 && h[1] == 0x01 && h[2] == 0xdc && h[3] == 0xfe, "SDPCM: length and its complement, little endian");
  CHECK (h[4] == 0xfe && h[5] == 2 && h[7] == 12, "SDPCM: sequence, channel, data offset 12");
  CHECK (sdpcm_get_header (h, &d) == 0 && d.length == 0x123 && d.seq == 0xfe && d.channel == 2 && d.dataoff == 12, "SDPCM: decode returns what was encoded");
  h[2] ^= 1;
  CHECK (sdpcm_get_header (h, &d) == -1, "SDPCM: a wrong complement is refused");
  memset (h, 0, sizeof h);
  CHECK (sdpcm_get_header (h, &d) == 1, "SDPCM: all zero means an empty FIFO");
  put_le16 (h, 8);  put_le16 (h + 2, ~8 & 0xffff);
  CHECK (sdpcm_get_header (h, &d) == -1, "SDPCM: a length below the header is refused");
  CHECK (sdpcm_padded_length (13) == 16 && sdpcm_padded_length (512) == 512 && sdpcm_padded_length (513) == 1024 && sdpcm_padded_length (1024) == 1024 && sdpcm_padded_length (1030) == 1536,
         "SDPCM: padding to 4, and to 512 above 512 bytes");
  u8 c[16];
  dcmd_put_header (c, 263, 20, 1, 0x42);
  CHECK (get_le32 (c) == 263 && get_le32 (c + 4) == 20 && get_le32 (c + 8) == (2u | 0x42u << 16) && get_le32 (c + 12) == 0, "BCDC: command, length, flags (set | id << 16), status");
  dcmd_put_header (c, 262, 8, 0, 7);
  CHECK (get_le32 (c + 8) == (7u << 16), "BCDC: a get has no set flag");
  u8 b[4];
  bdc_put_header (b);
  CHECK (b[0] == 0x20 && bdc_header_length (b) == 4, "BDC: version 2 header, no padding");
  b[3] = 2;
  CHECK (bdc_header_length (b) == 12, "BDC: the data offset field counts words");
}

static int build_event (u8 *f, u32 code, u32 status, u32 reason, u32 flags, const u8 *data, int dlen) {
  memset (f, 0, 72);
  put_be16 (f + 12, 0x886c);  f[19] = 0;  f[20] = 0x10;  f[21] = 0x18;  put_be16 (f + 22, 1);
  put_be16 (f + 26, flags);  put_be32 (f + 28, code);  put_be32 (f + 32, status);  put_be32 (f + 36, reason);  put_be32 (f + 44, dlen);
  f[48] = 2;  f[53] = 9;
  memcpy (f + 72, data, dlen);
  return 72 + dlen;
}

static void test_event (void) {
  u8 f[200];
  struct bwfm_event_info e;
  int n = build_event (f, 16, 0, 0, 1, (const u8 *)"abc", 3);
  CHECK (bwfm_event_parse (f, n, &e) == 0 && e.code == 16 && e.flags == 1 && e.status == 0 && e.datalen == 3 && e.data[0] == 'a' && e.addr[0] == 2 && e.addr[5] == 9, "event: code, flags, status, data, address (big endian)");
  build_event (f, 46, 6, 15, 0, (const u8 *)"", 0);
  CHECK (bwfm_event_parse (f, 72, &e) == 0 && e.code == 46 && e.status == 6 && e.reason == 15, "event: status and reason");
  CHECK (bwfm_event_parse (f, 71, &e) == -1, "event: a short frame is refused");
  n = build_event (f, 16, 0, 0, 1, (const u8 *)"abc", 3);
  CHECK (bwfm_event_parse (f, n - 1, &e) == -1, "event: data length beyond the frame is refused");
  f[12] = 0x08;  f[13] = 0;
  CHECK (bwfm_event_parse (f, n, &e) == -1, "event: another ethertype is no event");
  f[12] = 0x88;  f[13] = 0x6c;  f[20] = 0x11;
  CHECK (bwfm_event_parse (f, n, &e) == -1, "event: another OUI is no event");
}

// a record of the scan result, as the firmware sends it (version 109)
static int bss (u8 *b, const char *ssid, int channel, int rssi, int privacy, const u8 *ie, int ielen) {
  int len = (128 + ielen + 3) & ~3;
  memset (b, 0, len);
  put_le32 (b, 109);  put_le32 (b + 4, len);
  for (int i = 0; i < 6; i++) b[8 + i] = 0x10 + i;
  put_le16 (b + 16, privacy ? 0x0011 : 0x0001);
  b[18] = strlen (ssid);  memcpy (b + 19, ssid, strlen (ssid));
  put_le16 (b + 72, 0x1000 | channel);  put_le16 (b + 78, rssi & 0xffff);  b[88] = channel;
  put_le16 (b + 116, 128);  put_le32 (b + 120, ielen);
  memcpy (b + 128, ie, ielen);
  return len;
}

static const u8 rsn_psk[]   = { 48, 20, 1, 0, 0, 0x0f, 0xac, 4, 1, 0, 0, 0x0f, 0xac, 4, 1, 0, 0, 0x0f, 0xac, 2, 0, 0 };
static const u8 rsn_tkip[]  = { 48, 20, 1, 0, 0, 0x0f, 0xac, 2, 1, 0, 0, 0x0f, 0xac, 2, 1, 0, 0, 0x0f, 0xac, 2, 0, 0 };
static const u8 rsn_eap[]   = { 48, 20, 1, 0, 0, 0x0f, 0xac, 4, 1, 0, 0, 0x0f, 0xac, 4, 1, 0, 0, 0x0f, 0xac, 1, 0, 0 };
static const u8 rsn_sae[]   = { 48, 20, 1, 0, 0, 0x0f, 0xac, 4, 1, 0, 0, 0x0f, 0xac, 4, 1, 0, 0, 0x0f, 0xac, 8, 0xc0, 0 };
static const u8 rsn_trans[] = { 48, 24, 1, 0, 0, 0x0f, 0xac, 4, 1, 0, 0, 0x0f, 0xac, 4, 2, 0, 0, 0x0f, 0xac, 2, 0, 0x0f, 0xac, 8, 0x80, 0 };
static const u8 wpa1[]      = { 221, 22, 0x00, 0x50, 0xf2, 1, 1, 0, 0, 0x50, 0xf2, 2, 1, 0, 0, 0x50, 0xf2, 2, 1, 0, 0, 0x50, 0xf2, 2 };

static void test_security (void) {
  u8 w;
  CHECK (bwfm_security (rsn_psk, sizeof rsn_psk, 0x11, &w) == WIFI_WPA2_PSK && w == BWFM_CRYPTO_AES, "security: RSN with PSK is WPA2-PSK, AES");
  CHECK (bwfm_security (rsn_tkip, sizeof rsn_tkip, 0x11, &w) == WIFI_WPA2_PSK && w == BWFM_CRYPTO_TKIP, "security: RSN with TKIP asks for TKIP");
  CHECK (bwfm_security (rsn_eap, sizeof rsn_eap, 0x11, &w) == WIFI_OTHER, "security: 802.1X is not supported");
  CHECK (bwfm_security (rsn_sae, sizeof rsn_sae, 0x11, &w) == WIFI_OTHER, "security: WPA3 (SAE only, management frame protection required) is not supported");
  CHECK (bwfm_security (rsn_trans, sizeof rsn_trans, 0x11, &w) == WIFI_WPA2_PSK, "security: WPA2/WPA3 transition mode can be joined as WPA2-PSK");
  CHECK (bwfm_security (wpa1, sizeof wpa1, 0x11, &w) == WIFI_OTHER, "security: WPA1 only is not supported");
  CHECK (bwfm_security (0, 0, 0x11, &w) == WIFI_OTHER, "security: the privacy bit without RSN is WEP");
  CHECK (bwfm_security (0, 0, 0x01, &w) == WIFI_OPEN, "security: nothing is open");
}

static struct wifi_ap found[8];
static int nfound;
static void add (const struct wifi_ap *ap, u8 wsec) { (void)wsec; found[nfound++] = *ap; }

static void test_escan (void) {
  u8 d[1500], ies[64];
  int at = 12;
  ies[0] = 0;  ies[1] = 4;  memcpy (ies + 2, "Home", 4);
  memcpy (ies + 6, rsn_psk, sizeof rsn_psk);
  at += bss (d + at, "Home", 36, -55, 1, ies, 6 + sizeof rsn_psk);
  at += bss (d + at, "Cafe", 6, -70, 0, 0, 0);
  at += bss (d + at, "Home", 1, -80, 1, ies, 6 + sizeof rsn_psk);
  put_le32 (d, at);  put_le32 (d + 4, 109);  put_le16 (d + 8, 0x1234);  put_le16 (d + 10, 3);
  nfound = 0;
  CHECK (bwfm_escan_records (d, at, add) == 3 && nfound == 3, "escan: three records of one event");
  CHECK (strcmp (found[0].ssid, "Home") == 0 && found[0].rssi == -55 && found[0].channel == 36 && found[0].security == WIFI_WPA2_PSK && found[0].bssid[0] == 0x10 && found[0].bssid[5] == 0x15, "escan: name, signal (signed), channel, security, BSSID");
  CHECK (found[1].security == WIFI_OPEN && found[1].channel == 6, "escan: an open network");
  int m = wifi_collapse (found, 3);
  CHECK (m == 2 && strcmp (found[0].ssid, "Home") == 0 && found[0].rssi == -55 && strcmp (found[1].ssid, "Cafe") == 0, "collapse: the same name once, the stronger access point, strongest first");
  put_le16 (d + 10, 4);
  CHECK (bwfm_escan_records (d, at, add) == -1, "escan: a count that is more than the data holds is refused");
  put_le16 (d + 10, 3);
  put_le32 (d + 12 + 4, 5000);
  CHECK (bwfm_escan_records (d, at, add) == -1, "escan: a record longer than the data is refused");
  CHECK (bwfm_escan_records (d, 8, add) == -1, "escan: a short header is refused");
  u8 hid[256];
  int l = bss (hid, "", 11, -60, 1, rsn_psk, sizeof rsn_psk);
  struct wifi_ap ap;  u8 w;
  CHECK (bwfm_bss_parse (hid, l, &ap, &w) == 0 && ap.ssid[0] == 0 && ap.channel == 11, "bss: a hidden network has an empty name");
  put_le32 (hid + 120, 4000);
  CHECK (bwfm_bss_parse (hid, l, &ap, &w) == -1, "bss: information elements beyond the record are refused");
  bss (hid, "x", 3, -60, 0, 0, 0);
  hid[19] = 7;                                                    // a control character in the name
  bwfm_bss_parse (hid, 128, &ap, &w);
  CHECK (ap.ssid[0] == '?', "bss: control characters in the name become '?'");
}

int main (void) {
  printf ("Wi-Fi protocol functions (host test):\n");
  test_nvram ();
  test_sdpcm ();
  test_event ();
  test_security ();
  test_escan ();
  printf (fails ? "RESULT: %d check(s) FAILED\n" : "RESULT: all checks passed\n", fails);
  return fails != 0;
}
