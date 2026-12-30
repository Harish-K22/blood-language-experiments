# Source me. Sets up the toolchain for the lab runners.
#
# On the machine where the results were recorded the toolchain was unpacked in user space
# (no sudo, no system changes) at $BLOOD_TC. Elsewhere, leave BLOOD_TC unset and make sure
# `blood` (0.0.28), `rustc` (>= 1.75), `clang` (>= 16), `gcc`, `python3` (>= 3.10) are on PATH.
export TC="${BLOOD_TC:-$HOME/.cache/blood-article-2d3233}"
if [ -d "$TC/usr/bin" ]; then
  export PATH="$TC:$TC/bin:$TC/usr/bin:/usr/local/bin:/usr/bin:/bin"
  export LD_LIBRARY_PATH="$TC/usr/lib/x86_64-linux-gnu:$TC/usr/lib/llvm-18/lib:${LD_LIBRARY_PATH:-}"
  export BLOOD_CC="$TC/bin/clang"
fi
export LC_ALL=C
export BLOOD_JOBS="${BLOOD_JOBS:-2}"   # keep the compiler polite on a shared machine
