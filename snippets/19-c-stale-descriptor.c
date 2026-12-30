#include <fcntl.h>
#include <stdio.h>
#include <unistd.h>

int main(void) {
    int a = open("/etc/hostname", O_RDONLY);
    close(a);
    int b = open("/etc/passwd", O_RDONLY);     /* the kernel hands out the same number again */
    char buf[5] = {0};
    ssize_t n = read(a, buf, 4);               /* stale `a` now reads /etc/passwd */
    printf("a==b: %d, read %zd bytes via the stale descriptor: %s\n", a == b, n, buf);
    close(b);
    return 0;
}
