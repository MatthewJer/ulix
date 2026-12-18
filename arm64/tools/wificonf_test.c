// Host test of the parser and the writer of /etc/wifi.conf (libc/wificonf.h, chapter "Setting up Wi-Fi"). No qemu: a normal C compiler.
// cc -Wall -Werror -Ilibc -o gen/wificonf_test tools/wificonf_test.c && gen/wificonf_test
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <sys/stat.h>
#include <unistd.h>
#include "wificonf.h"

static int fails = 0;
#define CHECK(cond, what) do { int ok_ = (cond); printf ("  %s %s\n", ok_ ? "ok:  " : "FAIL:", what); if (!ok_) fails++; } while (0)

static int parses (const char *line, struct wifi_net *n) { return wc_parse (line, n); }

int main (void) {
  struct wifi_net n;
  char out[512];

  printf ("wifi.conf parser:\n");
  CHECK (parses ("network ssid=\"Ulix-Test\" psk=\"secret123\"", &n) && !strcmp (n.ssid, "Ulix-Test") && !strcmp (n.psk, "secret123") && !n.open && !n.hidden, "a WPA2 network");
  CHECK (parses ("network ssid=\"Cafe Open\" open", &n) && !strcmp (n.ssid, "Cafe Open") && n.open && n.psk[0] == 0, "an open network (the name has a blank)");
  CHECK (parses ("  network   psk=\"a long passphrase\"  ssid=\"Lab\" hidden  \n", &n) && !strcmp (n.ssid, "Lab") && !strcmp (n.psk, "a long passphrase") && n.hidden, "blanks, the words in another order, hidden, a newline at the end");
  CHECK (parses ("network ssid=\"a\\\"b\\\\c\" psk=\"x\\x41\\x0ay12345\"", &n) && !strcmp (n.ssid, "a\"b\\c") && !strcmp (n.psk, "xA\ny12345"), "escapes: quote, backslash, \\xNN");
  CHECK (!parses ("# network ssid=\"X\" open", &n), "a comment is not a network");
  CHECK (!parses ("", &n) && !parses ("\n", &n) && !parses ("   ", &n), "empty lines");
  CHECK (!parses ("network ssid=\"X\"", &n), "neither a key nor open: refused");
  CHECK (!parses ("network ssid=\"X\" psk=\"12345678\" open", &n), "a key and open: refused");
  CHECK (!parses ("network psk=\"12345678\"", &n), "no name: refused");
  CHECK (!parses ("network ssid=\"\" open", &n), "an empty name: refused");
  CHECK (!parses ("network ssid=\"X open", &n), "a string without the closing quote: refused");
  CHECK (!parses ("network ssid=\"X\" open color=red", &n), "a word that we do not know: refused (the line is kept by wc_store)");
  CHECK (!parses ("networks ssid=\"X\" open", &n), "networks is not network");
  CHECK (!parses ("network ssid=\"a\\q\" open", &n), "an unknown escape: refused");
  CHECK (!parses ("network ssid=\"a\\x00b\" open", &n), "a zero byte in a name: refused");
  CHECK (!parses ("network ssid=\"X\" ssid=\"Y\" open", &n), "two names: refused");
  {
    char big[200];
    memset (big, 'a', 40);  big[40] = 0;
    char line[300];
    snprintf (line, sizeof line, "network ssid=\"%s\" open", big);
    CHECK (!parses (line, &n), "a name of 40 bytes is too long (32)");
    memset (big, 'a', 32);  big[32] = 0;
    snprintf (line, sizeof line, "network ssid=\"%s\" open", big);
    CHECK (parses (line, &n) && strlen (n.ssid) == 32, "a name of 32 bytes fits");
  }

  printf ("wifi.conf writer:\n");
  memset (&n, 0, sizeof n);
  strcpy (n.ssid, "Ulix-Test");  strcpy (n.psk, "secret123");
  CHECK (wc_format (&n, out, sizeof out) > 0 && !strcmp (out, "network ssid=\"Ulix-Test\" psk=\"secret123\""), "format: WPA2");
  memset (&n, 0, sizeof n);
  strcpy (n.ssid, "Cafe");  n.open = 1;  n.hidden = 1;
  CHECK (wc_format (&n, out, sizeof out) > 0 && !strcmp (out, "network ssid=\"Cafe\" open hidden"), "format: open, hidden");
  memset (&n, 0, sizeof n);
  strcpy (n.ssid, "q\"b\\n\x01\x7f");  strcpy (n.psk, "pass\nword!");
  CHECK (wc_format (&n, out, sizeof out) > 0 && strchr (out, '\n') == 0 && strchr (out, 1) == 0, "format: no raw newline or control byte in the line");
  struct wifi_net back;
  CHECK (parses (out, &back) && !strcmp (back.ssid, n.ssid) && !strcmp (back.psk, n.psk), "format and parse are inverse for a name with a quote, a backslash and control bytes");
  CHECK (wc_format (&n, out, 20) == -1, "format: a buffer that is too small is refused");
  for (int len = 0; len < 40; len++) {                                   // no length of the buffer may write beyond it or crash
    char small[64];
    memset (small, 'Z', sizeof small);
    int r = wc_format (&n, small, len);
    CHECK (r == -1 || r < len, "format: every small buffer either fits or says no");
    if (len > 3 && fails) break;
  }

  printf ("wifi.conf file:\n");
  char dir[] = "/tmp/wificonf_test_XXXXXX";
  if (!mkdtemp (dir)) { perror ("mkdtemp");  return 2; }
  char path[128], tmp[128];
  snprintf (path, sizeof path, "%s/wifi.conf", dir);
  snprintf (tmp, sizeof tmp, "%s/wifi.conf.new", dir);
  struct wifi_net list[8];
  CHECK (wc_load (path, list, 8) == 0, "load: no file is no network");
  memset (&n, 0, sizeof n);  strcpy (n.ssid, "One");  strcpy (n.psk, "password1");
  CHECK (wc_store (path, &n) == 0, "store: creates the file");
  struct stat st;
  CHECK (stat (path, &st) == 0 && (st.st_mode & 0777) == 0600, "the file has mode 0600");
  CHECK (access (tmp, F_OK) != 0, "the temporary file is gone");
  memset (&n, 0, sizeof n);  strcpy (n.ssid, "Two");  n.open = 1;
  CHECK (wc_store (path, &n) == 0 && wc_load (path, list, 8) == 2 && !strcmp (list[0].ssid, "One") && !strcmp (list[1].ssid, "Two") && list[1].open, "store: a second network is added at the end");
  memset (&n, 0, sizeof n);  strcpy (n.ssid, "One");  strcpy (n.psk, "newpassword");
  CHECK (wc_store (path, &n) == 0 && wc_load (path, list, 8) == 2 && !strcmp (list[0].ssid, "One") && !strcmp (list[0].psk, "newpassword") && !strcmp (list[1].ssid, "Two"),
         "store: the same name replaces its line (still two lines, same order)");
  {                                                                       // comments and unknown lines survive; duplicates go away
    FILE *f = fopen (path, "w");
    fputs ("# my networks\ncountry_note some day\nnetwork ssid=\"A\" open\nnetwork ssid=\"A\" psk=\"duplicate1\"\nnetwork ssid=\"B\" open color=red\n", f);
    fclose (f);
    memset (&n, 0, sizeof n);  strcpy (n.ssid, "A");  strcpy (n.psk, "12345678");
    CHECK (wc_store (path, &n) == 0, "store into a hand-made file");
    char text[1024];
    int len = wc_read_file (path, text, sizeof text);
    CHECK (len > 0 && strstr (text, "# my networks\n") && strstr (text, "country_note some day\n") && strstr (text, "color=red\n"), "comments and lines that are not understood are kept");
    CHECK (strstr (text, "psk=\"12345678\"") && !strstr (text, "duplicate1") && !strstr (text, "network ssid=\"A\" open"), "both old lines of A are replaced by one");
    CHECK (stat (path, &st) == 0 && (st.st_mode & 0777) == 0600, "the mode is 0600 again after a rewrite");
  }
  CHECK (wc_load (path, list, 1) == 1, "load: stops at the size of the list");
  {
    char cmd[200];
    snprintf (cmd, sizeof cmd, "rm -rf %s", dir);
    if (system (cmd)) { }
  }

  printf ("wifi.conf test: %s\n", fails ? "FAILED" : "all passed");
  return fails ? 1 : 0;
}
