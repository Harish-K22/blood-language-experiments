/* C host for the Blood CRC library: cross-checks 1000 buffers over 4 threads, then provokes a trap. */
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include "crc.h"

static uint32_t T[256];
static uint32_t c_crc32(const uint8_t *p, size_t n) {
    uint32_t c = 0xFFFFFFFFu;
    for (size_t i = 0; i < n; i++) c = T[(c ^ p[i]) & 0xFF] ^ (c >> 8);
    return c ^ 0xFFFFFFFFu;
}

struct job { int id; unsigned mismatches; unsigned checked; };

static void *worker(void *arg) {
    struct job *j = arg;
    uint64_t x = 0x9E3779B97F4A7C15ull ^ (uint64_t)(j->id + 1) * 0xD1B54A32D192ED03ull;
    for (int k = 0; k < 250; k++) {
        x ^= x << 13; x ^= x >> 7; x ^= x << 17;
        size_t n = (size_t)(x % 5000);
        uint8_t *buf = malloc(n ? n : 1);
        for (size_t i = 0; i < n; i++) { x ^= x << 13; x ^= x >> 7; x ^= x << 17; buf[i] = (uint8_t)(x >> 32); }
        if (crc_crc32(buf, n) != c_crc32(buf, n)) j->mismatches++;
        j->checked++;
        free(buf);
    }
    return NULL;
}

int main(void) {
    for (uint32_t i = 0; i < 256; i++) {
        uint32_t c = i;
        for (int k = 0; k < 8; k++) c = (c & 1) ? 0xEDB88320u ^ (c >> 1) : c >> 1;
        T[i] = c;
    }
    pthread_t th[4];
    struct job jobs[4] = {{0, 0, 0}, {1, 0, 0}, {2, 0, 0}, {3, 0, 0}};
    for (int i = 0; i < 4; i++) pthread_create(&th[i], NULL, worker, &jobs[i]);
    unsigned bad = 0, total = 0;
    for (int i = 0; i < 4; i++) { pthread_join(th[i], NULL); bad += jobs[i].mismatches; total += jobs[i].checked; }
    printf("checked %u buffers on 4 threads, mismatches: %u\n", total, bad);

    uint8_t small[4] = {1, 2, 3, 4};
    uint8_t in_range = crc_nth(small, 4, 3);
    int code0 = blood_last_trap_code();
    uint8_t out_of_range = crc_nth(small, 4, 9);
    int code1 = blood_last_trap_code();
    printf("nth(3)=%u trap=%d; nth(9)=%u trap=%d\n", in_range, code0, out_of_range, code1);
    return bad ? 1 : 0;
}
