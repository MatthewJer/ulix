/* Host test of libc/files_ops.h (chapter "The File Manager"): paths, sizes, listing and sorting, icons, openwith, copy/move/delete jobs with temp dirs. */
#include <assert.h>
#include <sys/stat.h>
#include "files_ops.h"

static int fails, checks;
#define CHECK(c, what) do { checks++; if (!(c)) { fails++; printf ("FAIL: %s (line %d)\n", what, __LINE__); } } while (0)

static void put (const char *path, const char *text) { FILE *f = fopen (path, "w"); assert (f); fputs (text, f); fclose (f); }
static void putn (const char *path, size_t n) { FILE *f = fopen (path, "w"); assert (f); for (size_t i = 0; i < n; i++) fputc ('a' + i % 26, f); fclose (f); }
static long sizeof_file (const char *p) { struct stat st; return stat (p, &st) ? -1 : (long) st.st_size; }
static int exists (const char *p) { struct stat st; return lstat (p, &st) == 0; }
static int run (struct fo_job *j) { int r; while ((r = fo_job_step (j)) > 0) { } return r; }

int main (void) {
  char b[FO_PATH], c[FO_PATH];
  /* paths */
  fo_join (b, sizeof b, "/a", "b");  CHECK (!strcmp (b, "/a/b"), "join");
  fo_join (b, sizeof b, "/", "b");   CHECK (!strcmp (b, "/b"), "join at root");
  strcpy (b, "/a//b/./c/../d/");  fo_normalize (b);  CHECK (!strcmp (b, "/a/b/d"), "normalize");
  strcpy (b, "/../..");  fo_normalize (b);  CHECK (!strcmp (b, "/"), "normalize above root");
  strcpy (b, "");  fo_normalize (b);  CHECK (!strcmp (b, "/"), "normalize empty");
  fo_absolute (b, sizeof b, "/x/y", "../z");  CHECK (!strcmp (b, "/x/z"), "absolute relative");
  fo_absolute (b, sizeof b, "/x/y", "/q/");   CHECK (!strcmp (b, "/q"), "absolute absolute");
  fo_parent ("/a/b", b, sizeof b);  CHECK (!strcmp (b, "/a"), "parent");
  fo_parent ("/a", b, sizeof b);    CHECK (!strcmp (b, "/"), "parent of /a");
  fo_parent ("/", b, sizeof b);     CHECK (!strcmp (b, "/"), "parent of /");
  CHECK (!strcmp (fo_basename ("/a/b.txt"), "b.txt"), "basename");
  CHECK (fo_is_inside ("/a/b", "/a") && fo_is_inside ("/a", "/a") && !fo_is_inside ("/ab", "/a") && fo_is_inside ("/x", "/"), "is_inside");
  CHECK (fo_valid_name ("x y") && !fo_valid_name ("") && !fo_valid_name ("a/b") && !fo_valid_name ("..") && !fo_valid_name ("."), "valid names");
  /* sizes, times */
  fo_human_size (b, sizeof b, 0);            CHECK (!strcmp (b, "0 B"), "0 B");
  fo_human_size (b, sizeof b, 1023);         CHECK (!strcmp (b, "1023 B"), "1023 B");
  fo_human_size (b, sizeof b, 1024);         CHECK (!strcmp (b, "1.0 KB"), "1 KB");
  fo_human_size (b, sizeof b, 1536);         CHECK (!strcmp (b, "1.5 KB"), "1.5 KB");
  fo_human_size (b, sizeof b, 5 * 1024 * 1024 + 300000);  CHECK (!strcmp (b, "5.2 MB"), "MB");
  fo_human_size (b, sizeof b, 3ull << 30);   CHECK (!strcmp (b, "3.0 GB"), "GB");
  fo_format_time (b, sizeof b, 0);           CHECK (!strcmp (b, "-"), "time 0");
  fo_format_time (b, sizeof b, 86400 * 365); CHECK (!strcmp (b, "1971-01-01 00:00"), "time");
  /* natural sort */
  CHECK (fo_namecmp ("file2", "file10") < 0, "natural 2 < 10");
  CHECK (fo_namecmp ("Apple", "banana") < 0 && fo_namecmp ("b", "A") > 0, "case blind");
  CHECK (fo_namecmp ("a", "a") == 0 && fo_namecmp ("a", "ab") < 0, "prefix");
  /* suffix and icons */
  struct fo_entry e;
  memset (&e, 0, sizeof e);
  strcpy (e.name, "Readme.TXT");  CHECK (fo_kind (&e) == FO_TEXT, "txt is text");
  strcpy (e.name, "a.PPM");  CHECK (!strcmp (fo_icon_name (fo_kind (&e), 0), "file-earmark-image"), "ppm image");
  strcpy (e.name, "s.wav");  CHECK (!strcmp (fo_icon_name (fo_kind (&e), 0), "file-earmark-music"), "wav music");
  strcpy (e.name, "x.tar");  CHECK (fo_kind (&e) == FO_ARCHIVE, "tar archive");
  strcpy (e.name, "run.sh"); CHECK (fo_kind (&e) == FO_CODE, "sh code");
  strcpy (e.name, "prog");   e.is_exec = 1;  CHECK (!strcmp (fo_icon_name (fo_kind (&e), 0), "terminal"), "executable");
  e.is_exec = 0;             CHECK (!strcmp (fo_icon_name (fo_kind (&e), 0), "file-earmark"), "plain file");
  strcpy (e.name, ".bashrc"); CHECK (fo_kind (&e) == FO_FILE, "dot file has no suffix");
  e.is_dir = 1;  CHECK (!strcmp (fo_icon_name (fo_kind (&e), 0), "folder") && !strcmp (fo_icon_name (fo_kind (&e), 1), "usb-drive"), "folder and volume");
  /* openwith */
  struct fo_openwith o;
  fo_openwith_parse (&o, "# comment\ntxt nano\nWAV  play -v\n\nppm none\nbad\nc   nano  \n");
  CHECK (o.n == 4, "openwith: four rules");
  CHECK (fo_openwith_find (&o, "a.txt") && !strcmp (fo_openwith_find (&o, "a.txt"), "nano"), "openwith txt");
  CHECK (fo_openwith_find (&o, "x.Wav") && !strcmp (fo_openwith_find (&o, "x.Wav"), "play -v"), "openwith wav with args, case blind");
  CHECK (fo_openwith_find (&o, "a.ppm") == 0, "openwith none");
  CHECK (fo_openwith_find (&o, "a.zzz") == 0 && fo_openwith_find (&o, "noext") == 0, "openwith missing");
  CHECK (!strcmp (fo_openwith_find (&o, "m.c"), "nano"), "trailing blanks removed");

  /* the file system */
  char root[FO_PATH], other[FO_PATH];
  const char *tmp = getenv ("TMPDIR");
  snprintf (root, sizeof root, "%s/files_test.%d", tmp && *tmp ? tmp : "/tmp", (int) getpid ());
  fo_normalize (root);
  snprintf (b, sizeof b, "rm -rf %s", root);  system (b);
  assert (mkdir (root, 0755) == 0);
  fo_join (b, sizeof b, root, "src");  mkdir (b, 0755);
  fo_join (b, sizeof b, root, "src/sub");  mkdir (b, 0755);
  fo_join (b, sizeof b, root, "src/sub/deep");  mkdir (b, 0755);
  fo_join (b, sizeof b, root, "src/a.txt");  put (b, "hello");
  fo_join (b, sizeof b, root, "src/big.bin");  putn (b, 300000);
  fo_join (b, sizeof b, root, "src/empty");  put (b, "");
  fo_join (b, sizeof b, root, "src/sub/deep/x.c");  put (b, "int x;");
  fo_join (b, sizeof b, root, "src/.hidden");  put (b, "h");
  fo_join (b, sizeof b, root, "dst");  mkdir (b, 0755);
  fo_join (b, sizeof b, root, "openwith.conf");  put (b, "txt nano\nwav play\n");
  CHECK (fo_openwith_load (&o, b) == 0 && o.n == 2 && !strcmp (fo_openwith_find (&o, "q.wav"), "play"), "openwith loaded from a file");
  CHECK (fo_openwith_load (&o, "/nonexistent/openwith") != 0 && o.n == 0, "openwith: missing file");
  /* listing */
  struct fo_list l = { 0 };
  fo_join (b, sizeof b, root, "src");
  CHECK (fo_read_dir (&l, b, 0) == 0 && l.n == 4, "list: 4 visible entries");
  fo_sort (&l);
  CHECK (l.n == 4 && !strcmp (l.e[0].name, "sub") && l.e[0].is_dir, "sort: folder first");
  CHECK (!strcmp (l.e[1].name, "a.txt") && !strcmp (l.e[2].name, "big.bin") && !strcmp (l.e[3].name, "empty"), "sort: then by name");
  CHECK (l.e[1].size == 5 && l.e[2].size == 300000 && l.e[3].size == 0, "sizes");
  CHECK (fo_read_dir (&l, b, 1) == 0 && l.n == 5, "list with hidden: 5");
  fo_list_free (&l);
  CHECK (fo_read_dir (&l, "/nonexistent/dir", 0) != 0 && errno == ENOENT, "list of a missing dir fails");
  /* many files */
  fo_join (b, sizeof b, root, "many");  mkdir (b, 0755);
  for (int i = 0; i < 500; i++) { char n[FO_PATH]; snprintf (n, sizeof n, "%s/f%d.txt", b, i);  put (n, "x"); }
  CHECK (fo_read_dir (&l, b, 0) == 0 && l.n == 500, "500 entries listed");
  fo_sort (&l);
  CHECK (!strcmp (l.e[0].name, "f0.txt") && !strcmp (l.e[2].name, "f2.txt") && !strcmp (l.e[10].name, "f10.txt") && !strcmp (l.e[499].name, "f499.txt"), "500 entries sorted naturally");
  fo_list_free (&l);

  /* copy a tree */
  struct fo_job j;
  char src[FO_PATH], dd[FO_PATH];
  fo_join (src, sizeof src, root, "src");  fo_join (dd, sizeof dd, root, "dst");
  fo_job_init (&j);
  CHECK (fo_job_copy (&j, src, dd) == 0, "copy tree: job made");
  CHECK (j.n == 8 && j.total == 300012, "copy tree: 3 folders, 5 files, 300012 bytes");
  int steps = 0, r;
  while ((r = fo_job_step (&j)) > 0) steps++;
  CHECK (r == 0 && j.error == 0, "copy tree: finished");
  CHECK (steps >= 5, "copy tree: the 300000 byte file takes several steps");
  CHECK (j.done == j.total, "copy tree: all bytes counted");
  fo_job_free (&j);
  fo_join (b, sizeof b, root, "dst/src/big.bin");   CHECK (sizeof_file (b) == 300000, "copied big file");
  fo_join (b, sizeof b, root, "dst/src/sub/deep/x.c");  CHECK (sizeof_file (b) == 6, "copied deep file");
  fo_join (b, sizeof b, root, "dst/src/empty");     CHECK (sizeof_file (b) == 0, "copied empty file");
  fo_join (b, sizeof b, root, "dst/src/.hidden");   CHECK (exists (b), "copied hidden file");
  /* the content is the same */
  { char x[FO_PATH]; fo_join (x, sizeof x, root, "src/big.bin"); fo_join (b, sizeof b, root, "dst/src/big.bin");
    snprintf (c, sizeof c, "cmp -s %s %s", x, b);  CHECK (system (c) == 0, "big file has the same bytes"); }
  /* copy over an existing name */
  fo_job_init (&j);
  CHECK (fo_job_copy (&j, src, dd) != 0 && j.error == EEXIST, "copy onto an existing name: EEXIST");
  fo_job_message (&j, b, sizeof b);  CHECK (strstr (b, "already exists") != 0, "message says it exists");
  fo_job_free (&j);
  /* copy into itself */
  fo_job_init (&j);
  fo_join (b, sizeof b, root, "src/sub");
  CHECK (fo_job_copy (&j, src, b) != 0 && j.error == EINVAL, "copy a folder into itself: EINVAL");
  fo_job_free (&j);
  /* paste in the same folder: a new name */
  fo_job_init (&j);
  fo_join (b, sizeof b, root, "src/a.txt");
  CHECK (fo_job_copy (&j, b, src) == 0 && run (&j) == 0, "copy in the same folder");
  fo_job_free (&j);
  fo_join (b, sizeof b, root, "src/a (copy).txt");  CHECK (sizeof_file (b) == 5, "name is 'a (copy).txt'");
  fo_job_init (&j);
  fo_join (b, sizeof b, root, "src/a.txt");
  fo_job_copy (&j, b, src);  run (&j);  fo_job_free (&j);
  fo_join (b, sizeof b, root, "src/a (copy 2).txt");  CHECK (exists (b), "second name is 'a (copy 2).txt'");
  fo_unique_name (src, "new", 0, b, sizeof b);  CHECK (!strcmp (b, "new"), "unique: free name stays");
  fo_unique_name (src, "a.txt", 0, b, sizeof b);  CHECK (!strcmp (b, "a (2).txt"), "unique folder style");

  /* move with rename */
  fo_job_init (&j);
  fo_join (b, sizeof b, root, "dst/src/a.txt");  fo_join (c, sizeof c, root, "src");
  CHECK (fo_job_move (&j, b, c) != 0 && j.error == EEXIST, "move onto an existing name: EEXIST");
  fo_job_free (&j);
  fo_job_init (&j);
  fo_join (b, sizeof b, root, "dst/src/empty");  fo_join (c, sizeof c, root, "many");
  CHECK (fo_job_move (&j, b, c) == 0 && j.moved == 1 && j.n == 0, "move: rename did it at once");
  fo_job_free (&j);
  fo_join (b, sizeof b, root, "many/empty");  CHECK (exists (b), "moved file is there");
  fo_join (b, sizeof b, root, "dst/src/empty");  CHECK (!exists (b), "and gone from the source");
  /* move across a "file system": rename refused, copy and delete */
  fo_no_rename = 1;
  fo_job_init (&j);
  fo_join (b, sizeof b, root, "dst/src");  fo_join (c, sizeof c, root, "many");
  CHECK (fo_job_move (&j, b, c) == 0 && j.moved == 0 && j.n > 0, "move without rename: copy and delete items");
  CHECK (run (&j) == 0, "move without rename: finished");
  fo_job_free (&j);
  fo_no_rename = 0;
  fo_join (b, sizeof b, root, "many/src/sub/deep/x.c");  CHECK (sizeof_file (b) == 6, "moved tree arrived");
  fo_join (b, sizeof b, root, "dst/src");  CHECK (!exists (b), "source tree is gone after the move");
  /* a real boundary if there is one: the temp dir and the current directory */
  { struct stat s1, s2;  char cwd[FO_PATH];
    getcwd (cwd, sizeof cwd);
    snprintf (other, sizeof other, "%s/files_test_other.%d", cwd, (int) getpid());
    mkdir (other, 0755);
    stat (root, &s1);  stat (other, &s2);
    printf ("(%s device boundary between %s and %s)\n", s1.st_dev != s2.st_dev ? "real" : "no", root, other);
    fo_job_init (&j);
    fo_join (b, sizeof b, root, "many/src");
    CHECK (fo_job_move (&j, b, other) == 0 && run (&j) == 0, "move to the other directory (maybe another device)");
    fo_job_free (&j);
    fo_join (b, sizeof b, other, "src/big.bin");  CHECK (sizeof_file (b) == 300000, "arrived there");
    snprintf (b, sizeof b, "rm -rf %s", other);  system (b); }
  /* delete a tree */
  fo_job_init (&j);
  fo_join (b, sizeof b, root, "src");
  CHECK (fo_job_delete (&j, b) == 0 && run (&j) == 0, "delete tree");
  fo_job_free (&j);
  CHECK (!exists (b), "tree is gone");
  fo_job_init (&j);
  fo_join (b, sizeof b, root, "many");
  CHECK (fo_job_delete (&j, b) == 0 && j.n > 500 && run (&j) == 0 && !exists (b), "delete 500 files and the folder");
  fo_job_free (&j);
  fo_job_init (&j);
  CHECK (fo_job_delete (&j, "/nonexistent/x") != 0 && j.error == ENOENT, "delete of a missing path: ENOENT");
  fo_job_free (&j);
  /* cancel removes the half file */
  fo_job_init (&j);
  fo_join (b, sizeof b, root, "big");  putn (b, 300000);
  fo_join (c, sizeof c, root, "dst");
  fo_job_copy (&j, b, c);  fo_job_step (&j);
  fo_job_cancel (&j);
  fo_join (b, sizeof b, root, "dst/big");  CHECK (!exists (b), "cancel removes the half written file");
  snprintf (b, sizeof b, "rm -rf %s", root);  system (b);
  printf ("%d checks, %d failed\n", checks, fails);
  return fails != 0;
}
