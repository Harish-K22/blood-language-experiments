#include <stdio.h>
#include <stdlib.h>

int main(void) {
    char *volatile p = malloc(32);   /* volatile: otherwise the optimizer deletes the whole bug */
    free(p);
    free(p);
    puts("survived");
    return 0;
}
