#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(void) {
    char *volatile p = malloc(32);   /* volatile: otherwise the optimizer deletes the whole bug */
    strcpy(p, "payload");
    free(p);
    printf("first byte after free: %d\n", p[0]);
    return 0;
}
