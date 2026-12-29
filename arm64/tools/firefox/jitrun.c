// The part of jit_tests.py that runs on Ulix: starts the tests of a list one after the other and prints for each how it ended and the last part of its output.
// usage: jitrun LIST SECONDS      a line of the list: number, then the program and its arguments, all separated by the character 1
#include <poll.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#define KEEP 300000                                      // so much of the output is kept: the end, where the errors are
static char line[65536], out[2 * KEEP + 1];

// the console breaks long lines and shows control characters in its own way: so the output goes out in short pieces, a line end as \n and a backslash doubled
static void print_output (const char *s) {
  for (int col = 1; *s; s++, col++) {
    if (*s == '\n' || *s == '\\') printf ("\\%c", *s == '\n' ? 'n' : '\\');
    else putchar ((unsigned char) *s < ' ' || *s == 127 ? ' ' : *s);
    if (col % 35 == 0) putchar ('\n');
  }
}

static long now_ms (void) { struct timespec t;  clock_gettime (CLOCK_MONOTONIC, &t);  return t.tv_sec * 1000 + t.tv_nsec / 1000000; }

int main (int argc, char **argv) {
  if (argc < 3) return 2;
  FILE *list = fopen (argv[1], "r");
  long limit = atoi (argv[2]) * 1000L;
  if (!list) { perror (argv[1]);  return 1; }
  setenv ("TZ", "PST8PDT", 1);                          // (as Mozilla's own runner does)
  int keeper = fork ();                                 // a js that only waits: the pages of its program stay in memory and all others share them
  if (keeper == 0) { execl ("/musl/js", "js", "-e", "while (true) sleep (1000)", (char *) 0);  _exit (126); }
  sleep (3);
  while (fgets (line, sizeof line, list)) {
    line[strcspn (line, "\n")] = 0;
    char *arg[200];
    int n = 0;
    for (char *p = strtok (line, "\1"); p && n < 199; p = strtok (0, "\1")) arg[n++] = p;
    arg[n] = 0;
    if (n < 2) continue;
    int fd[2], status = 0, len = 0, late = 0;
    if (pipe (fd) != 0) { perror ("pipe");  return 1; }
    long start = now_ms ();
    fflush (stdout);
    int pid = fork ();
    if (pid == 0) { dup2 (fd[1], 1);  dup2 (fd[1], 2);  close (fd[0]);  close (fd[1]);  execv (arg[1], arg + 1);  _exit (126); }
    close (fd[1]);
    for (;;) {
      struct pollfd p = { fd[0], POLLIN, 0 };
      long left = limit - (now_ms () - start);
      if (left <= 0 || poll (&p, 1, left) <= 0) { late = 1;  break; }
      int got = read (fd[0], out + len, KEEP);
      if (got <= 0) break;
      len += got;
      if (len > KEEP) { memmove (out, out + len - KEEP, KEEP);  len = KEEP; }
    }
    close (fd[0]);
    if (!late) while (waitpid (pid, &status, WNOHANG) == 0 && !(late = now_ms () - start > limit)) usleep (2000);      // (the output may be closed before the end)
    if (late) { kill (pid, SIGKILL);  waitpid (pid, &status, 0); }
    out[len] = 0;
    printf ("\n@@BEGIN %s\n", arg[0]);
    print_output (out);
    printf ("\n@@END %s %d %d %ld\n", arg[0], WIFSIGNALED (status) ? -WTERMSIG (status) : WEXITSTATUS (status), late, now_ms () - start);
  }
  kill (keeper, SIGKILL);
  printf ("\n@@DONE\n");
  return 0;
}
