static enum verdict verify_file(const char *path, uint32_t want, int *err) {
    enum verdict v = ERROR;
    uint8_t *buf = NULL;
    int fd = open(path, O_RDONLY);
    if (fd < 0) { *err = errno; return errno == ENOENT ? MISSING : ERROR; }
    buf = malloc(CHUNK);
    if (!buf) { *err = ENOMEM; goto done; }
    uint32_t crc = 0xFFFFFFFFu;
    for (;;) {
        ssize_t n = read(fd, buf, CHUNK);
        if (n < 0) { *err = errno; goto done; }
        if (n == 0) break;
        crc = crc32_update(crc, buf, (size_t)n);
    }
    v = (crc ^ 0xFFFFFFFFu) == want ? OK : FAIL;
done:
    free(buf);
    close(fd);
    return v;
}
