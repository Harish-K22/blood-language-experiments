/* Kernel benchmark (C). usage: bench KERNEL MIB REPS      KERNEL = crc32 | fnv | hist
 * Generates MIB mebibytes with xorshift64, runs the kernel REPS times, prints the result (so
 * the languages can be cross-checked) and per-run timing of the kernel only.
 */
#define _GNU_SOURCE
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

static uint32_t TABLE[256];

static void make_table(void) {
    for (uint32_t i = 0; i < 256; i++) {
        uint32_t c = i;
        for (int k = 0; k < 8; k++) c = (c & 1) ? 0xEDB88320u ^ (c >> 1) : c >> 1;
        TABLE[i] = c;
    }
}

static uint64_t k_crc32(const uint8_t *d, size_t n) {
    uint32_t c = 0xFFFFFFFFu;
    for (size_t i = 0; i < n; i++) c = TABLE[(c ^ d[i]) & 0xFF] ^ (c >> 8);
    return c ^ 0xFFFFFFFFu;
}

#if defined(__clang__)
__attribute__((no_sanitize("unsigned-integer-overflow")))
#endif
static uint64_t k_fnv(const uint8_t *d, size_t n) {
    uint64_t h = 0xcbf29ce484222325ull;
    for (size_t i = 0; i < n; i++) h = (h ^ d[i]) * 0x100000001b3ull;
    return h;
}

static uint64_t k_hist(const uint8_t *d, size_t n) {
    uint64_t hist[256];
    memset(hist, 0, sizeof hist);
    for (size_t i = 0; i < n; i++) hist[d[i]] += 1;
    uint64_t s = 0;
    for (size_t i = 0; i < 256; i++) s += hist[i] * (uint64_t)(i + 1);
    return s;
}

static uint64_t now_ns(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (uint64_t)t.tv_sec * 1000000000ull + (uint64_t)t.tv_nsec;
}

static int cmp(const void *a, const void *b) {
    uint64_t x = *(const uint64_t *)a, y = *(const uint64_t *)b;
    return x < y ? -1 : x > y;
}

int main(int argc, char **argv) {
    if (argc < 4) return 64;
    const char *kernel = argv[1];
    size_t n = (size_t)strtoull(argv[2], NULL, 10) << 20;
    int reps = atoi(argv[3]);
    uint8_t *data = malloc(n);
    uint64_t x = 0x9E3779B97F4A7C15ull;
    for (size_t i = 0; i < n; i++) {
        x ^= x << 13;
        x ^= x >> 7;
        x ^= x << 17;
        data[i] = (uint8_t)(x >> 32);
    }
    make_table();
    uint64_t *times = malloc(sizeof(uint64_t) * (size_t)reps);
    uint64_t result = 0;
    for (int r = 0; r < reps; r++) {
        uint64_t t0 = now_ns();
        if (!strcmp(kernel, "crc32")) result = k_crc32(data, n);
        else if (!strcmp(kernel, "fnv")) result = k_fnv(data, n);
        else if (!strcmp(kernel, "hist")) result = k_hist(data, n);
        else return 65;
        times[r] = now_ns() - t0;
    }
    qsort(times, (size_t)reps, sizeof(uint64_t), cmp);
    printf("kernel=%s mib=%zu result=%llu min_ms=%.3f median_ms=%.3f\n", kernel, n >> 20,
           (unsigned long long)result, times[0] / 1e6, times[reps / 2] / 1e6);
    free(data);
    free(times);
    return 0;
}
