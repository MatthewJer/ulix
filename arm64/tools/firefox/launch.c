/* /musl/firefox: starts the browser in /firefox. A program of Ulix gets HOME=/ from the kernel, where a user may not write; Firefox keeps the profile and
   the cache below HOME. The home directory is the fifth field of the user's line in /etc/passwd (name:password:uid:gid:home). */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

int main (int argc, char **argv) {
  char line[256];
  FILE *f = fopen ("/etc/passwd", "r");
  while (f && fgets (line, sizeof line, f)) {
    char *part[5], *p = line;
    int n = 0;
    line[strcspn (line, "\n")] = 0;
    while (n < 5 && (part[n] = strsep (&p, ":"))) n++;
    if (n == 5 && atoi (part[2]) == (int) getuid ()) setenv ("HOME", part[4], 1);
  }
  if (f) fclose (f);
  argv[0] = "/firefox/firefox";
  execv (argv[0], argv);
  perror ("/firefox/firefox");
  return 1;
}
