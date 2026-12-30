# Medium-ready snippets

Every file here is cut **verbatim** from a source file that was compiled and tested in this lab (or, for `.txt`, from a recorded log). `tools/make_snippets.py` regenerates them and fails if a snippet is empty, not verbatim in its source, or if the evidence rows for its source (build, tests, differential agreement, recorded refusal) are missing from `results/`.

| file | what it shows | source | lines | evidence |
|---|---|---|---|---|
| `01-blood-report.blood` | Blood: hold a label while helpers run (accepted) | `01_ownership/app/blood/main.blood` from line 45 | 13 | all 3 rows found |
| `02-rust-report-naive.rs` | Rust: the direct translation (refused, E0502) | `01_ownership/app/rust/warehouse.rs` from line 52 | 13 | all 1 rows found |
| `03-rust-report-clone.rs` | Rust workaround 1: clone the label | `01_ownership/app/rust/warehouse.rs` from line 68 | 13 | all 2 rows found |
| `04-rust-report-split.rs` | Rust workaround 2: helpers take the column, not the struct | `01_ownership/app/rust/warehouse.rs` from line 84 | 14 | all 2 rows found |
| `05-blood-sibling-field.blood` | Blood: a view of one field survives a helper that writes another | `results/matrix/matrix/c02_helper_sibling_field/blood/main.blood` from line 1 | 16 | all 1 rows found |
| `06-blood-branch-return.blood` | Blood: return a view in one branch, mutate in the other (accepted) | `results/matrix/matrix/c13_branch_return_then_mutate/blood/main.blood` from line 1 | 16 | all 1 rows found |
| `07-rust-branch-return.rs` | Rust: the same function (refused, E0502) | `results/matrix/matrix/c13_branch_return_then_mutate/rust/main.rs` from line 1 | 9 | all 1 rows found |
| `08-blood-drift-diagnostic.txt` | Blood: what the downstream author sees after the library edit | `results/drift/logs/check-E1-2.err` from line 1 | 9 | all 1 rows found |
| `09-blood-narrowing-refused.blood` | Blood: narrowing a returned view's origin passes `access`, fails in the verifier | `results/matrix/matrix/c08c_inferred_narrow_origin/blood/main.blood` from line 1 | 15 | all 1 rows found |
| `10-blood-service.blood` | Blood: a service and a layer | `02_effects/blood/main.blood` from line 27 | 15 | all 1 rows found |
| `11-blood-relay.blood` | Blood: the relay; every dependency is in `needs` | `02_effects/blood/main.blood` from line 61 | 26 | all 1 rows found |
| `12-python-relay.py` | Python: the same relay with injected dependencies | `02_effects/python/relay.py` from line 75 | 19 | all 1 rows found |
| `13-blood-hidden-effect-refused.txt` | Blood: a pure helper that grows a clock read is refused | `results/effects/logs/blood-M1-clock-test.err` from line 9 | 4 | all 1 rows found |
| `14-blood-property-shrink.txt` | Blood: a failing property, shrunk, with a replay command | `results/sched/logs/property-seeds.err` from line 3 | 5 | all 1 rows found |
| `15-blood-native-refusal.txt` | Blood: the native engine refuses to fake a deterministic scheduler | `results/sched/logs/responds-native.err` from line 4 | 1 | all 1 rows found |
| `22-rust-e0502-output.txt` | Rust: what the naive warehouse report is refused with | `results/app/logs/rust-naive-build.err` from line 1 | 10 | all 1 rows found |
| `23-blood-linear-fd-refusal.txt` | Blood: a path that forgets to close the descriptor does not compile | `results/hazards/logs/r1_fd_leak_on_error_path-blood-build.err` from line 1 | 9 | all 1 rows found |
| `24-asan-use-after-free.txt` | C: AddressSanitizer on the use-after-free | `results/hazards/logs/r4_heap_use_after_free-c-san-run.err` from line 1 | 4 | all 1 rows found |
| `25-blood-bounds-trap.txt` | Blood: the out-of-bounds write is a deterministic trap (exit 101) | `results/hazards/logs/r6_heap_overflow_write-blood-run.err` from line 1 | 1 | all 1 rows found |
| `16-blood-verify-file.blood` | Blood: stream a file; the descriptor is released on every path | `03_resources/blood/verify/main.blood` from line 40 | 20 | all 2 rows found |
| `17-c-verify-file-leaky.c` | C: the same function with two early returns that leak | `03_resources/c/verify.c` from line 40 | 16 | all 1 rows found |
| `18-c-verify-file-goto.c` | C: the same function with goto cleanup | `03_resources/c/verify.c` from line 59 | 20 | all 1 rows found |
| `19-c-stale-descriptor.c` | C: a stale descriptor silently reads another file | `results/hazards/cases/r3_stale_descriptor_reads_other_file/c/main.c` from line 1 | 14 | all 1 rows found |
| `20-blood-kernels.blood` | Blood: the three benchmark kernels | `03_resources/blood/bench/main.blood` from line 28 | 27 | all 1 rows found |
| `21-blood-export.blood` | Blood: a function a C program can call | `03_resources/interop/crc/crc.blood` from line 17 | 13 | all 1 rows found |

Notes:

- `.txt` snippets are recorded program output. The only edit is shortening the scratch-directory prefix and the home directory in file paths (`/home/<user>/blood-lab/out/<run>/` is removed, `/home/<user>` becomes `~`).
- `08-blood-drift-diagnostic.txt`: recorded output of `blood check`; the library's printed signatures were byte-identical before and after
- `13-blood-hidden-effect-refused.txt`: recorded output of `blood test` on the M1 mutant
