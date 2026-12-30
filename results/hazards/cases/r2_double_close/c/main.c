#include <fcntl.h>
#include <stdio.h>
#include <unistd.h>

int main(void) {
    int fd = open("/etc/hostname", O_RDONLY);
    close(fd);
    int again = close(fd);
    printf("second close returned %d\n", again);
    return 0;
}
