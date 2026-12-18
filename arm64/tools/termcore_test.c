// Host test of the terminal emulator (lit/video.nw, libc/termcore.h): bytes in, the grid of cells out. It feeds the core with what ls, nano and ncurses
// really send to a terminal and looks at the grid. Every test runs twice with a "screen" that is kept up to date only through the callbacks (a copy of the grid
// that is drawn cell by cell, and a copy that is moved by scrolled): after the test both screens must be equal to the grid. That is what fbcon.c and the
// terminal window rely on.
#include <stdio.h>
#include <string.h>
#include "termcore.h"

#define COLS 40
#define ROWS 12

struct screen {                       // what an owner of the core sees: a copy of the grid, built only from the callbacks
  tc_u32 px[ROWS * COLS];
  int use_scrolled;                   // 1: handle scrolled (move the lines), 0: the core reports every moved cell instead
  int nscroll, nbell;
  char reply[128];  int nreply;
};

static void on_cell (void *u, int x, int y, tc_u32 v) { ((struct screen *) u)->px[y * COLS + x] = v; }
static void on_scroll (void *u, int top, int bot, int n, int up) {
  struct screen *s = u;
  int lines = bot - top + 1;
  s->nscroll++;
  if (up) memmove (s->px + top * COLS, s->px + (top + n) * COLS, (lines - n) * COLS * sizeof (tc_u32));
  else    memmove (s->px + (top + n) * COLS, s->px + top * COLS, (lines - n) * COLS * sizeof (tc_u32));
}
static void on_reply (void *u, const char *b, int n) { struct screen *s = u; if (s->nreply + n < (int) sizeof s->reply) { memcpy (s->reply + s->nreply, b, n);  s->nreply += n; } s->reply[s->nreply] = 0; }
static void on_bell (void *u) { ((struct screen *) u)->nbell++; }

static tc_u32 grid[ROWS * COLS], saved[ROWS * COLS];
static termcore t;
static struct screen scr;
static int fails = 0, checks = 0;

#define CHECK(c, msg) do { checks++; if (c) printf ("  ok:   %s\n", msg); else { printf ("  FAIL: %s\n", msg);  fails++; } } while (0)

static void start (int use_scrolled) {
  memset (&scr, 0, sizeof scr);
  tc_init (&t, grid, saved, COLS, ROWS, &scr);
  for (int i = 0; i < ROWS * COLS; i++) scr.px[i] = grid[i];     // the owner starts with the empty screen
  t.cell_changed = on_cell;  t.reply = on_reply;  t.bell = on_bell;
  scr.use_scrolled = use_scrolled;
  if (use_scrolled) t.scrolled = on_scroll;
}
static void feed (const char *s) { while (*s) tc_putch (&t, *s++); }
static unsigned ch (int x, int y) { return grid[y * COLS + x] & 0xffff; }
static int fgc (int x, int y) { return grid[y * COLS + x] >> 16 & 15; }
static int bgc (int x, int y) { return grid[y * COLS + x] >> 20 & 15; }
static int row_is (int y, const char *text) {                       // the line y starts with this text (ASCII)
  for (int i = 0; text[i]; i++) if (ch (i, y) != (unsigned char) text[i]) return 0;
  return 1;
}
static int screens_agree (void) { return memcmp (scr.px, grid, sizeof grid) == 0; }

static void test_text (int use_scrolled) {
  printf ("plain text and scrolling (%s)\n", use_scrolled ? "scrolled callback" : "cell by cell");
  start (use_scrolled);
  feed ("hello\r\nworld");
  CHECK (row_is (0, "hello") && row_is (1, "world") && t.cx == 5 && t.cy == 1, "two lines, cursor behind the last letter");
  CHECK (ch (5, 0) == ' ' && fgc (5, 0) == 7 && bgc (5, 0) == 0, "an empty cell is a blank, white on black");
  feed ("\r\n");
  for (int i = 0; i < COLS + 3; i++) feed ("x");                   // a line longer than the screen wraps
  CHECK (ch (COLS - 1, 2) == 'x' && ch (0, 3) == 'x' && ch (2, 3) == 'x' && ch (3, 3) == ' ', "a line of 43 letters wraps after column 40");
  for (int i = 0; i < ROWS; i++) feed ("\r\nrow");
  CHECK (t.cy == ROWS - 1 && row_is (ROWS - 1, "row"), "at the bottom the lines scroll, the cursor stays in the last line");
  CHECK (!row_is (0, "hello"), "the first line has scrolled out");
  if (use_scrolled) CHECK (scr.nscroll > 0, "the scrolled callback was used"); else CHECK (scr.nscroll == 0, "no scrolled callback: every cell reported");
  CHECK (screens_agree (), "the screen made from the callbacks equals the grid");
  feed ("\ttab");
  CHECK (ch (8, ROWS - 1) == 't', "a tab goes to the next multiple of 8");
  feed ("\a");
  CHECK (scr.nbell == 1, "BEL calls the bell callback");
}

static void test_ls_colour (int use_scrolled) {
  printf ("ls --color=auto (%s)\n", use_scrolled ? "scrolled callback" : "cell by cell");
  start (use_scrolled);
  // what GNU ls sends: the type colour, the name, the reset (here for a directory, a link, an executable and a plain file)
  feed ("\033[0m\033[01;34mbin\033[0m  \033[01;36mlink\033[0m  \033[01;32mrun.sh\033[0m  plain  \033[0;31mred\033[m \033[1;31;42mboth\033[0m\r\n");
  CHECK (ch (0, 0) == 'b' && fgc (0, 0) == 12 && bgc (0, 0) == 0, "01;34 is bold blue: bright blue (12)");
  CHECK (fgc (2, 0) == 12 && ch (3, 0) == ' ' && fgc (3, 0) == 7, "after ESC [ 0 m the colour is white again");
  CHECK (ch (5, 0) == 'l' && fgc (5, 0) == 14, "01;36 is bold cyan: bright cyan (14)");
  CHECK (ch (11, 0) == 'r' && fgc (11, 0) == 10, "01;32 is bold green (10)");
  CHECK (ch (19, 0) == 'p' && fgc (19, 0) == 7, "a plain file stays white");
  CHECK (ch (26, 0) == 'r' && fgc (26, 0) == 1, "0;31 is red (1), not bold");
  CHECK (ch (30, 0) == 'b' && fgc (30, 0) == 9 && bgc (30, 0) == 2, "1;31;42 is bright red on green");
  feed ("\033[97;100mw\033[0m\033[38;5;196mz\033[38;2;0;255;0mq\033[48;5;21mW\033[0m");
  CHECK (fgc (0, 1) == 15 && bgc (0, 1) == 8, "97;100: bright white on bright black");
  CHECK (fgc (1, 1) == 9, "256 colours: 196 (pure red) becomes bright red");
  CHECK (fgc (2, 1) == 10, "true colour 0;255;0 becomes bright green");
  CHECK (bgc (3, 1) == 12 || bgc (3, 1) == 4, "256 colours: background 21 is blue");
  CHECK (screens_agree (), "the screen made from the callbacks equals the grid");
}

static void test_utf8 (int use_scrolled) {
  printf ("UTF-8 and the line drawing set (%s)\n", use_scrolled ? "scrolled callback" : "cell by cell");
  start (use_scrolled);
  feed ("\xc3\xa4\xe2\x82\xac\xe2\x94\x80 \xf0\x9f\x98\x80");      // a-umlaut, euro, a box line, a blank, an emoji (no glyph: U+FFFD)
  CHECK (ch (0, 0) == 0xe4 && ch (1, 0) == 0x20ac && ch (2, 0) == 0x2500, "two and three byte sequences give the code points");
  CHECK (ch (4, 0) == 0xfffd, "a code point above 0xffff is shown as U+FFFD");
  feed ("\r\n\033(0lqqk\r\nx  x\r\nmqqj\033(B ok");
  CHECK (ch (0, 1) == 0x250c && ch (1, 1) == 0x2500 && ch (3, 1) == 0x2510, "ESC ( 0: l q k are the corner and the line");
  CHECK (ch (0, 2) == 0x2502 && ch (0, 3) == 0x2514 && ch (3, 3) == 0x2518, "x m j are the side and the lower corners");
  CHECK (ch (5, 3) == 'o', "ESC ( B: normal letters again");
  feed ("\r\n\xe2");                                               // a sequence that is cut in the middle: nothing is shown yet
  CHECK (ch (0, 4) == ' ', "half of a UTF-8 sequence shows nothing");
  feed ("\x94\x80");
  CHECK (ch (0, 4) == 0x2500, "the rest completes it");
  CHECK (screens_agree (), "the screen made from the callbacks equals the grid");
}

static void test_cursor (int use_scrolled) {
  printf ("cursor movement and erasing (%s)\n", use_scrolled ? "scrolled callback" : "cell by cell");
  start (use_scrolled);
  feed ("\033[2J\033[H");
  feed ("\033[5;10Hmid\033[A^\033[2B_\033[3D<\033[1;1Htop");
  CHECK (ch (9, 4) == 'm' && ch (12, 3) == '^' && ch (13, 5) == '_' && ch (11, 5) == '<', "H, A, B, D move the cursor");
  CHECK (row_is (0, "top"), "ESC [ 1 ; 1 H is the top left corner");
  feed ("\033[5;12H\033[K");
  CHECK (ch (9, 4) == 'm' && ch (10, 4) == 'i' && ch (11, 4) == ' ', "ESC [ K erases to the end of the line");
  feed ("\033[5;1H\033[1K");
  CHECK (ch (0, 4) == ' ' && ch (9, 4) == 'm', "ESC [ 1 K erases up to the cursor (inclusive)");
  feed ("\033[5;9H\033[2P");                                       // delete the 2 cells at column 9 (a blank and the m): "id" moves left
  CHECK (ch (8, 4) == 'i' && ch (9, 4) == ' ', "ESC [ P deletes cells and the rest of the line moves left");
  feed ("\033[7;1Habcdef\033[7;3H\033[2@XY");
  CHECK (ch (0, 6) == 'a' && ch (2, 6) == 'X' && ch (3, 6) == 'Y' && ch (4, 6) == 'c' && ch (5, 6) == 'd', "ESC [ @ inserts blank cells that XY then fill");
  feed ("\033[7;1H\033[3X");
  CHECK (ch (0, 6) == ' ' && ch (2, 6) == ' ' && ch (3, 6) == 'Y', "ESC [ X erases cells without moving the rest");
  feed ("\033[2J");
  CHECK (row_is (0, "") && ch (0, 0) == ' ' && ch (9, 4) == ' ', "ESC [ 2 J clears the screen");
  feed ("\033[H\0337\033[9;9Hmoved\0338Z");
  CHECK (ch (0, 0) == 'Z' && ch (8, 8) == 'm', "ESC 7 and ESC 8 save and restore the cursor");
  feed ("\033[1;1H\033[10;1H\033[100;100H");
  CHECK (t.cx == COLS - 1 && t.cy == ROWS - 1, "the cursor stays on the screen");
  CHECK (screens_agree (), "the screen made from the callbacks equals the grid");
}

static void test_nano (int use_scrolled) {
  printf ("nano: second screen, scroll region, reverse video (%s)\n", use_scrolled ? "scrolled callback" : "cell by cell");
  start (use_scrolled);
  feed ("$ nano file\r\nold text\r\n");
  // nano/ncurses start: smcup (second screen), keypad, clear, the title bar in reverse video, the shortcut bar at the bottom
  feed ("\033[?1049h\033[22;0;0t\033[1;12r\033(B\033[m\033[4l\033[?7h\033[39;49m\033[?1h\033=\033[?1h\033=\033[H\033[2J");
  CHECK (t.alt_screen && t.app_cursor, "ESC [ ? 1049 h: second screen on, ESC [ ? 1 h: application cursor keys");
  CHECK (ch (0, 0) == ' ' && ch (0, 1) == ' ', "the second screen is empty");
  feed ("\033[1;1H\033[7m  GNU nano 8.0                New Buffer\033[K\033[m");
  CHECK (ch (2, 0) == 'G' && fgc (2, 0) == 0 && bgc (2, 0) == 7, "reverse video: black on white");
  CHECK (bgc (COLS - 1, 0) == 0 || bgc (COLS - 1, 0) == 7, "ESC [ K at the end of the title bar");
  feed ("\033[12;1H\033[7m^G\033[m Help\033[3;1H\033[?25lhello nano\033[?25h");
  CHECK (row_is (2, "hello nano") && t.cursor_on, "text in the edit area; ESC [ ? 25 l and h hide and show the cursor");
  feed ("\033[3;1H\033[2L");                                        // insert two lines at the cursor: the text moves down
  CHECK (row_is (4, "hello nano") && ch (0, 2) == ' ', "ESC [ 2 L inserts lines and pushes the text down");
  feed ("\033[3;1H\033[2M");
  CHECK (row_is (2, "hello nano"), "ESC [ 2 M deletes them again");
  feed ("\033[12;1H\033[7m^G\033[m\033[2;11r");                    // a scroll region: lines 2..11; the shortcut bar below it stays
  CHECK (t.top == 1 && t.bot == 10 && t.cx == 0 && t.cy == 0, "ESC [ r sets the scroll region and homes the cursor");
  feed ("\033[11;1H\n\n");
  CHECK (ch (0, 11) == '^' && ch (1, 11) == 'G', "the bottom line outside the region does not scroll");
  CHECK (row_is (0, " ") && ch (2, 0) == 'G', "the top line outside the region does not scroll");
  feed ("\033M\033M\033[?25l");
  feed ("\033[r\033[?1049l\033[23;0;0t\033[?1l\033>");
  CHECK (!t.alt_screen && !t.app_cursor, "ESC [ ? 1049 l: back from the second screen");
  CHECK (row_is (0, "$ nano file") && row_is (1, "old text"), "the text of the shell is back");
  CHECK (screens_agree (), "the screen made from the callbacks equals the grid (repaint reported cell by cell)");
}

static void test_ncurses (int use_scrolled) {
  printf ("ncurses: terminfo sequences of xterm (%s)\n", use_scrolled ? "scrolled callback" : "cell by cell");
  start (use_scrolled);
  feed ("\033[H\033[2J\033[?1049h\033[1;12r\033[H\033[2J");
  feed ("\033[1;1HNAME      \033[3;1H\033[1mbold\033[0;7m rev \033(B\033[m\033[4;1Hlast\033[4;3H\033[3Pxx\033[4;1H\033[1K");
  CHECK (row_is (0, "NAME") && ch (0, 2) == 'b' && fgc (0, 2) == 15, "bold white is bright white (15)");
  CHECK (fgc (5, 2) == 0 && bgc (5, 2) == 7, "ESC [ 0 ; 7 m: reverse video after a reset");
  CHECK (ch (0, 3) == ' ' && ch (2, 3) == 'x' && ch (3, 3) == 'x', "ESC [ 3 P deleted three cells, xx fills in");
  feed ("\033[12;1H\n\n\n");                                       // scrolling the whole region (the screen)
  CHECK (row_is (0, "NAME") == 0 && ch (0, 11) == ' ', "three line feeds at the bottom scroll three lines out");
  feed ("\033[?1049l");
  CHECK (screens_agree (), "the screen made from the callbacks equals the grid");
}

static void test_replies (void) {
  printf ("answers to the program\n");
  start (0);
  feed ("\033[5;7H\033[6n");
  CHECK (strcmp (scr.reply, "\033[5;7R") == 0, "ESC [ 6 n is answered with the cursor position, ESC [ 5 ; 7 R");
  feed ("\033[c");
  CHECK (strstr (scr.reply, "\033[?1;2c") != 0, "ESC [ c is answered: a VT100 with the advanced video option");
  start (0);  t.reply = 0;
  feed ("\033[6n\033[c");
  CHECK (scr.nreply == 0, "without a reply callback the questions are ignored (the console of the kernel)");
  CHECK (t.cx == 0 && t.cy == 0, "and they do not move the cursor");
}

int main (void) {
  for (int s = 0; s <= 1; s++) {
    test_text (s);  test_ls_colour (s);  test_utf8 (s);  test_cursor (s);  test_nano (s);  test_ncurses (s);
  }
  test_replies ();
  printf ("termcore test: %d checks, %d failed\n", checks, fails);
  if (fails == 0) puts ("termcore test: all passed");
  return fails != 0;
}
