#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(void) {
    for (int i = 0; i < 100; i++) {
        char *p = malloc(1024);
        memset(p, i, 1024);
    }
    puts("done");
    return 0;
}
