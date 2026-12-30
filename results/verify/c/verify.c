/* Manifest verifier (C). Reads "<crc32-hex> <path>" lines from a manifest file and reports, per
 * entry, OK / FAIL / MISSING / ERROR. Three variants of verify_file() are selected at compile time:
 *   -DVARIANT_LEAKY   returns early on errors and forgets to release the fd and the buffer
 *   -DVARIANT_GOTO    the classic single-exit "goto cleanup" discipline (default)
 * The rest of the program is shared. Output format is identical across variants and to
 * ../blood/main.blood, so results can be diffed byte for byte.
 */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#define CHUNK 65536

static uint32_t TABLE[256];

static void make_table(void) {
    for (uint32_t i = 0; i < 256; i++) {
        uint32_t c = i;
        for (int k = 0; k < 8; k++) c = (c & 1) ? 0xEDB88320u ^ (c >> 1) : c >> 1;
        TABLE[i] = c;
    }
}

uint32_t crc32_update(uint32_t crc, const uint8_t *p, size_t n) {
    uint32_t c = crc;
    for (size_t i = 0; i < n; i++) c = TABLE[(c ^ p[i]) & 0xFF] ^ (c >> 8);
    return c;
}

enum verdict { OK, FAIL, MISSING, ERROR };

/* Returns the verdict; on ERROR, *err holds errno. */
#if defined(VARIANT_LEAKY)
/* snippet:verify_file_c_leaky */
static enum verdict verify_file(const char *path, uint32_t want, int *err) {
    int fd = open(path, O_RDONLY);
    if (fd < 0) { *err = errno; return errno == ENOENT ? MISSING : ERROR; }
    uint8_t *buf = malloc(CHUNK);
    if (!buf) { *err = ENOMEM; return ERROR; }          /* leaks fd */
    uint32_t crc = 0xFFFFFFFFu;
    for (;;) {
        ssize_t n = read(fd, buf, CHUNK);
        if (n < 0) { *err = errno; return ERROR; }       /* leaks fd and buf */
        if (n == 0) break;
        crc = crc32_update(crc, buf, (size_t)n);
    }
    free(buf);
    close(fd);
    return (crc ^ 0xFFFFFFFFu) == want ? OK : FAIL;
}
/* end-snippet */
#else
/* snippet:verify_file_c_goto */
static enum verdict verify_file(const char *path, uint32_t want, int *err) {
    enum verdict v = ERROR;
    uint8_t *buf = NULL;
    int fd = open(path, O_RDONLY);
    if (fd < 0) { *err = errno; return errno == ENOENT ? MISSING : ERROR; }
    buf = malloc(CHUNK);
    if (!buf) { *err = ENOMEM; goto done; }
    uint32_t crc = 0xFFFFFFFFu;
    for (;;) {
        ssize_t n = read(fd, buf, CHUNK);
        if (n < 0) { *err = errno; goto done; }
        if (n == 0) break;
        crc = crc32_update(crc, buf, (size_t)n);
    }
    v = (crc ^ 0xFFFFFFFFu) == want ? OK : FAIL;
done:
    free(buf);
    close(fd);
    return v;
}
/* end-snippet */
#endif

int main(int argc, char **argv) {
    if (argc < 2) { fprintf(stderr, "usage: verify MANIFEST\n"); return 64; }
    make_table();
    FILE *m = fopen(argv[1], "r");
    if (!m) { perror("manifest"); return 66; }
    char *line = NULL;
    size_t cap = 0;
    ssize_t len;
    unsigned counts[4] = {0, 0, 0, 0};
    while ((len = getline(&line, &cap, m)) >= 0) {
        while (len > 0 && (line[len - 1] == '\n' || line[len - 1] == '\r')) line[--len] = 0;
        if (len == 0) continue;
        char *sp = strchr(line, ' ');
        if (!sp) { printf("BADLINE %s\n", line); continue; }
        *sp = 0;
        char *end;
        unsigned long want = strtoul(line, &end, 16);
        if (*end != 0) { printf("BADLINE %s\n", line); continue; }
        const char *path = sp + 1;
        int err = 0;
        enum verdict v = verify_file(path, (uint32_t)want, &err);
        counts[v]++;
        switch (v) {
        case OK: printf("OK %s\n", path); break;
        case FAIL: printf("FAIL %s\n", path); break;
        case MISSING: printf("MISSING %s\n", path); break;
        case ERROR: printf("ERROR %s: %s\n", path, strerror(err)); break;
        }
    }
    printf("ok=%u fail=%u missing=%u error=%u\n", counts[OK], counts[FAIL], counts[MISSING], counts[ERROR]);
    free(line);
    fclose(m);
    return counts[FAIL] + counts[MISSING] + counts[ERROR] ? 1 : 0;
}
