# Compiler-patch attempt (Option B): abandoned, with evidence

Goal: build a patched `blood` (dev build of the v0.0.28 source) that prints each function's real `FactsSig`
(trace in `compiler/query/session.blood`, `.Access => body_run_waves`) so the proof of concept could use the
compiler's own summaries instead of probe verdicts.

Constraints found first: the Blood cache directory must be private (mode 700), which `/mnt/<drive>` (drvfs) cannot
provide, and the C: drive (which holds the WSL disk image) had 1-5 GB free, so the cache was placed in RAM-backed
`/dev/shm`.

* `trial.sh`, `trial_load_time.txt`, `trial_check_time.txt`: `blood load --stage-only .` of the whole compiler
  workspace took about 5 minutes (peak RSS about 2.3 GB); `blood check compiler/own/sig/` then took 17 s. Feasible.
* `build_base.sh`, `build_base.log`, `build_base.mon`: an UNPATCHED `blood build --dev blood.drive.main` with a
  watchdog (kill at 6.4 GB used or 3.3 GB cache). Memory rose from 0.6 GB to 5.3 GB in about 3.5 minutes; then the
  monitor stopped and the WSL VM had restarted (its RAM-backed cache and the build were gone). The watchdog threshold was
  not reached, so the VM was stopped from outside under host memory pressure (the host had about 4.4 GB free of 15.7 GB
  with other jobs running). The ESMA jobs on the host were verified alive afterwards.

Decision: a full self-build is not safe on this machine, so no patched compiler was built, no patch is published, and
the experiment uses the stock 0.0.28 binary. A patch written without being built and tested would be speculation.

Publication note: local directory names in the two scripts were replaced by `$WORK_DIR` (a scratch directory holding a copy
of the v0.0.28 source) and `$REPO` (this repository's root); nothing else in the logs was altered.
