#include <limits.h>
#include <stdio.h>

int main(int argc, char **argv) {
    (void)argv;
    int n = INT_MAX - 1;
    n += argc + 1;                    /* INT_MAX + 1 with no arguments: undefined behaviour */
    printf("n = %d\n", n);
    return 0;
}
