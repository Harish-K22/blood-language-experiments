/* runm: run a command and record what the kernel says about that child alone.
 *
 * usage: runm <statsfile> <cmd> [args...]
 * stdin/stdout/stderr are inherited. Writes one line to <statsfile>:
 *   <exit_status> <maxrss_kib> <user_s> <sys_s> <wall_ms>
 *
 * Why not just Python's wait4? A forked child starts with its parent's resident-set
 * high-water mark, so a ~25 MiB Python parent puts a 25 MiB floor under every reading.
 * This helper is ~1 MiB, so small programs measure as small.
 */
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <unistd.h>
#include <sys/resource.h>
#include <sys/wait.h>

int main(int argc, char **argv) {
    if (argc < 3) { fprintf(stderr, "usage: runm statsfile cmd [args...]\n"); return 2; }
    struct timespec a, b;
    clock_gettime(CLOCK_MONOTONIC, &a);
    pid_t p = fork();
    if (p < 0) { perror("fork"); return 2; }
    if (p == 0) { execvp(argv[2], argv + 2); perror("exec"); _exit(127); }
    int st = 0;
    struct rusage ru;
    if (wait4(p, &st, 0, &ru) < 0) { perror("wait4"); return 2; }
    clock_gettime(CLOCK_MONOTONIC, &b);
    double wall = (b.tv_sec - a.tv_sec) * 1e3 + (b.tv_nsec - a.tv_nsec) / 1e6;
    int code = WIFEXITED(st) ? WEXITSTATUS(st) : 128 + WTERMSIG(st);
    FILE *f = fopen(argv[1], "w");
    if (!f) { perror("stats"); return 2; }
    fprintf(f, "%d %ld %.6f %.6f %.3f\n", code, ru.ru_maxrss,
            ru.ru_utime.tv_sec + ru.ru_utime.tv_usec / 1e6,
            ru.ru_stime.tv_sec + ru.ru_stime.tv_usec / 1e6, wall);
    fclose(f);
    return 0;
}
