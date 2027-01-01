"""Build the review archive of this experiment and a checksum manifest.

The archive contains 04_interface_contracts/ plus the small pieces of the published repository it depends on
(tools/env.sh, tools/lablib.py, tools/runm.c, 01_ownership/drift/, results/drift/drift.{csv,json}), so that
`bash 04_interface_contracts/tools/run_all04.sh` works from the unpacked archive. No binaries, caches or
credentials are included; the only third-party files are the v0.0.30 evidence files in
results/newer_version_check/ (MIT, notice included).
usage: python 04_interface_contracts/tools/package04.py <output.zip>
"""
import hashlib
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
REPO = HERE.parent
TOP = "blood-interface-contracts-followup"
EXTRA = ["tools/env.sh", "tools/lablib.py", "tools/runm.c", "results/drift/drift.csv", "results/drift/drift.json"]
EXTRA_DIRS = ["01_ownership/drift"]
SKIP = {"__pycache__", ".git"}
MAX = 1_000_000


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def is_elf(p):
    try:
        return p.open("rb").read(4) == b"\x7fELF"
    except OSError:
        return False


def main(out):
    files = []
    for p in sorted(HERE.rglob("*")):
        if p.is_file() and not (set(p.relative_to(HERE).parts) & SKIP) and p.name != "SHA256SUMS.txt":
            files.append(p)
    for rel in EXTRA:
        files.append(REPO / rel)
    for d in EXTRA_DIRS:
        files += [p for p in sorted((REPO / d).rglob("*")) if p.is_file()]
    bad = [p for p in files if is_elf(p) or p.stat().st_size > MAX]
    if bad:
        sys.exit("refusing to package binaries or large files: " + ", ".join(str(b) for b in bad))
    sums = [f"{sha(p)}  {p.relative_to(REPO).as_posix()}" for p in files]
    (HERE / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n", encoding="utf-8", newline="\n")
    files.append(HERE / "SHA256SUMS.txt")
    readme = (f"# {TOP}\n\nReview archive for `04_interface_contracts/` (follow-up to the published blood-language-experiments repository).\n"
              "Start with `04_interface_contracts/README.md`. Paths are relative to this directory, which mirrors the repository layout, so\n"
              "`04_interface_contracts/` can be copied into a checkout of the repository as it is. `SHA256SUMS.txt` (in `04_interface_contracts/`) lists every file.\n"
              "Nothing in this archive has been pushed or published.\n")
    out = Path(out)
    if out.exists():
        out.unlink()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr(f"{TOP}/README.txt", readme.replace("`", ""))
        for p in files:
            z.write(p, f"{TOP}/{p.relative_to(REPO).as_posix()}")
    print(f"{len(files)} files -> {out} ({out.stat().st_size / 1e6:.2f} MB)")


if __name__ == "__main__":
    main(sys.argv[1])
