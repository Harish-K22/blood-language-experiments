static enum verdict verify_file(const char *path, uint32_t want, int *err) {
    int fd = open(path, O_RDONLY);
    if (fd < 0) { *err = errno; return errno == ENOENT ? MISSING : ERROR; }
    uint8_t *buf = malloc(CHUNK);
    if (!buf) { *err = ENOMEM; return ERROR; }          /* leaks fd */
    uint32_t crc = 0xFFFFFFFFu;
    for (;;) {
        ssize_t n = read(fd, buf, CHUNK);
        if (n < 0) { *err = errno; return ERROR; }       /* leaks fd and buf */
        if (n == 0) break;
        crc = crc32_update(crc, buf, (size_t)n);
    }
    free(buf);
    close(fd);
    return (crc ^ 0xFFFFFFFFu) == want ? OK : FAIL;
}
