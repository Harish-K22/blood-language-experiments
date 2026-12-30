#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(int argc, char **argv) {
    unsigned char *p = calloc(8, 1);
    int i = 7 + argc;                 /* 8 when run with no arguments */
    p[i] = 1;
    printf("wrote p[%d]; first byte %d\n", i, p[0]);
    free(p);
    return 0;
}
