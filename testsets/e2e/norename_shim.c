#define _GNU_SOURCE
#include <unistd.h>
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
/* Simulate a file system whose rename cannot replace an existing file:
   beneath $NOREPL_PREFIX, rename onto an existing path fails with EEXIST.
     gcc -shared -fPIC -o norename.so norename_shim.c -ldl
     NOREPL_PREFIX=$HOME/labtainer_xfer/<lab>/ LD_PRELOAD=$PWD/norename.so \
         student_stability_e2e.py ... --scenarios lifecycle,dead */
static int deny(const char *newpath) {
    const char *p = getenv("NOREPL_PREFIX");
    struct stat st;
    if (!p || !*p || !newpath) return 0;
    char full[8192];
    if (newpath[0] != '/') { if (!getcwd(full, 4096)) return 0; strcat(full, "/"); strncat(full, newpath, 4000); }
    else { strncpy(full, newpath, 8000); full[8000] = 0; }
    if (strncmp(full, p, strlen(p)) != 0) return 0;
    if (lstat(full, &st) != 0) return 0;
    FILE *f = fopen(getenv("NOREPL_LOG") ? getenv("NOREPL_LOG") : "/dev/null", "a");
    if (f) { fprintf(f, "denied rename onto %s\n", full); fclose(f); }
    errno = EEXIST;
    return 1;
}
int rename(const char *o, const char *n) {
    static int (*real)(const char *, const char *);
    if (!real) real = dlsym(RTLD_NEXT, "rename");
    if (deny(n)) return -1;
    return real(o, n);
}
int renameat(int od, const char *o, int nd, const char *n) {
    static int (*real)(int, const char *, int, const char *);
    if (!real) real = dlsym(RTLD_NEXT, "renameat");
    if (nd == AT_FDCWD && deny(n)) return -1;
    return real(od, o, nd, n);
}
int renameat2(int od, const char *o, int nd, const char *n, unsigned int fl) {
    static int (*real)(int, const char *, int, const char *, unsigned int);
    if (!real) real = dlsym(RTLD_NEXT, "renameat2");
    if (nd == AT_FDCWD && deny(n)) return -1;
    return real(od, o, nd, n, fl);
}
