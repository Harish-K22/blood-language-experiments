#include <dirent.h>
#include <fcntl.h>
#include <stdio.h>
#include <unistd.h>

static int first_byte(const char *path) {
    int fd = open(path, O_RDONLY);
    if (fd < 0) return -1;
    unsigned char b;
    if (read(fd, &b, 1) < 0) return -2;   /* EISDIR on a directory: fd leaks */
    close(fd);
    return b;
}

int main(void) {
    for (int i = 0; i < 200; i++) first_byte("/");
    int open_fds = 0;
    DIR *d = opendir("/proc/self/fd");
    while (readdir(d)) open_fds++;
    closedir(d);
    printf("open descriptors after 200 calls: %d\n", open_fds - 2 - 4);  /* minus ".", "..", 0-2, the DIR itself */
    return 0;
}
