"""Resource/memory hazard matrix: the same bug written in C and in Blood.

Every case is a *bug*: the ideal toolchain refuses it or traps it deterministically.
`c` and `blood` are complete programs. Blood programs expose `run()` and a `main` that prints it.
"""
CASES = []

BMAIN = ('\npub fn main() -> u8 needs { std.sys.Stdio, std.sys.Fs, std.sys.Env } {\n'
         '    try {\n        std.sys.Stdio.write_out("${run()?}\\n")?\n        0\n'
         '    } catch {\n        std.sys.IoError { .. } => { std.sys.Stdio.eprintln("io error"); 4 }\n    }\n}\n')


def case(id, title, c, blood, note=""):
    CASES.append(dict(id=id, title=title, c=c.lstrip("\n"), blood=blood.lstrip("\n"), note=note))


case("r1_fd_leak_on_error_path", "an error path returns without closing the descriptor",
     c='''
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
    printf("open descriptors after 200 calls: %d\\n", open_fds - 2 - 4);  /* minus ".", "..", 0-2, the DIR itself */
    return 0;
}
''',
     blood='''
namespace r1

pub fn first_byte(path: str) -> i64 needs { std.sys.Fs } {
    let fd = try { std.sys.Fs.open(path, std.sys.OpenHow.Read)? } catch { _ => return -1 }
    let chunk = std.bytes.Bytes.with_capacity(1)
    let n = try { std.sys.Fs.read_some(fd, mut chunk)? } catch { _ => return -2 }
    std.sys.Fs.close_quiet(move fd)
    n.to_i64()
}

pub fn run() -> u64 needs { std.sys.Fs } fails { std.sys.IoError } {
    let total: i64 = 0
    for _i in 0..200 { total += first_byte("/") }
    total.to_u64()
}
''' + BMAIN)

case("r2_double_close", "close the same descriptor twice",
     c='''
#include <fcntl.h>
#include <stdio.h>
#include <unistd.h>

int main(void) {
    int fd = open("/etc/hostname", O_RDONLY);
    close(fd);
    int again = close(fd);
    printf("second close returned %d\\n", again);
    return 0;
}
''',
     blood='''
namespace r2

pub fn run() -> u64 needs { std.sys.Fs } fails { std.sys.IoError } {
    let fd = std.sys.Fs.open("/etc/hostname", std.sys.OpenHow.Read)?
    std.sys.Fs.close_quiet(move fd)
    std.sys.Fs.close_quiet(move fd)
    0
}
''' + BMAIN)

case("r3_stale_descriptor_reads_other_file", "read through a stale descriptor after the number was reused",
     c='''
#include <fcntl.h>
#include <stdio.h>
#include <unistd.h>

int main(void) {
    int a = open("/etc/hostname", O_RDONLY);
    close(a);
    int b = open("/etc/passwd", O_RDONLY);     /* the kernel hands out the same number again */
    char buf[5] = {0};
    ssize_t n = read(a, buf, 4);               /* stale `a` now reads /etc/passwd */
    printf("a==b: %d, read %zd bytes via the stale descriptor: %s\\n", a == b, n, buf);
    close(b);
    return 0;
}
''',
     blood='''
namespace r3

pub fn run() -> u64 needs { std.sys.Fs } fails { std.sys.IoError } {
    let a = std.sys.Fs.open("/etc/hostname", std.sys.OpenHow.Read)?
    std.sys.Fs.close_quiet(move a)
    let chunk = std.bytes.Bytes.with_capacity(4)
    std.sys.Fs.read_some(a, mut chunk)?
}
''' + BMAIN)

case("r4_heap_use_after_free", "read a heap block after releasing it",
     c='''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(void) {
    char *volatile p = malloc(32);   /* volatile: otherwise the optimizer deletes the whole bug */
    strcpy(p, "payload");
    free(p);
    printf("first byte after free: %d\\n", p[0]);
    return 0;
}
''',
     blood='''
namespace r4

pub fn consume(move v: Vec<u8>) -> u64 { v.len() }

pub fn run() -> u64 needs { std.sys.Fs } fails { std.sys.IoError } {
    let v: Vec<u8> = [1, 2, 3]
    let n = consume(move v)
    n + v.len()
}
''' + BMAIN)

case("r5_double_free", "release the same heap block twice",
     c='''
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    char *volatile p = malloc(32);   /* volatile: otherwise the optimizer deletes the whole bug */
    free(p);
    free(p);
    puts("survived");
    return 0;
}
''',
     blood='''
namespace r5

pub fn consume(move v: Vec<u8>) -> u64 { v.len() }

pub fn run() -> u64 needs { std.sys.Fs } fails { std.sys.IoError } {
    let v: Vec<u8> = [1, 2, 3]
    consume(move v) + consume(move v)
}
''' + BMAIN)

case("r6_heap_overflow_write", "write one element past the end of a heap buffer (index known only at run time)",
     c='''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(int argc, char **argv) {
    unsigned char *p = calloc(8, 1);
    int i = 7 + argc;                 /* 8 when run with no arguments */
    p[i] = 1;
    printf("wrote p[%d]; first byte %d\\n", i, p[0]);
    free(p);
    return 0;
}
''',
     blood='''
namespace r6

pub fn run() -> u64 needs { std.sys.Fs, std.sys.Env } fails { std.sys.IoError } {
    let v: Vec<u8> = Vec.filled(8, 0)
    let i = 7 + std.os.args().len() + 1
    v[i] = 1
    v[0].to_u64()
}
''' + BMAIN)

case("r7_signed_overflow", "integer addition that overflows (operand known only at run time)",
     c='''
#include <limits.h>
#include <stdio.h>

int main(int argc, char **argv) {
    (void)argv;
    int n = INT_MAX - 1;
    n += argc + 1;                    /* INT_MAX + 1 with no arguments: undefined behaviour */
    printf("n = %d\\n", n);
    return 0;
}
''',
     blood='''
namespace r7

pub fn run() -> i64 needs { std.sys.Env } {
    let n: i32 = std.i32.MAX - 1
    let k: i32 = std.os.args().len().to_i32() + 2
    (n + k).to_i64()
}
''' + BMAIN.replace("${run()?}", "${run()}"))

case("r8_heap_leak", "allocate in a loop and never free",
     c='''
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
''',
     blood='''
namespace r8

pub fn run() -> u64 needs { std.sys.Fs } fails { std.sys.IoError } {
    let total: u64 = 0
    for i in 0..100u64 {
        let v: Vec<u8> = Vec.filled(1024, i.to_u8())
        total += v.len()
    }
    total
}
''' + BMAIN, note="Blood has no way to write the leak: the Vec is freed when it goes out of scope")
