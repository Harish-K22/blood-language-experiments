# Reproduce

Linux or WSL2. Tooling as in the repository's top-level `REPRODUCE.md`: `blood` 0.0.28 (Clang 16+), `python3` 3.10+ (standard library only), `gcc` (to build the timing helper `tools/runm.c` once), and `tools/env.sh` (set `BLOOD_TC` if your toolchain is not on `PATH`).

## Memory and disk

- Blood requires a private cache directory. `tools/env04.sh` puts every cache, scratch copy and timing helper in `/dev/shm/blood04` (mode 700) so nothing touches a disk image. If `/dev/shm` is missing or small, set `BLOOD04_ROOT` to a private directory on a real Linux filesystem (not `/mnt/<drive>`: drvfs cannot hold mode 700 and Blood refuses it).
- A run needs well under 1 GB. **Do not try to build the compiler from source on a small machine**: the attempt recorded in `results/compiler_build_attempt/` exceeded 5 GB and the WSL VM was reset.

## Everything (about 4 minutes)

```sh
bash 04_interface_contracts/tools/run_all04.sh
```

Runs the five experiments, regenerates `RESULTS.md` and `results/analysis/attribution.md`, then the invariant tests.

## One experiment

```sh
bash 04_interface_contracts/tools/run04.sh run_repro.py     repro      # E0-E4
bash 04_interface_contracts/tools/run04.sh run_matrix.py    matrix     # 21 library states
bash 04_interface_contracts/tools/run04.sh run_cutoff.py    cutoff     # compiler re-check work (--self-profile)
bash 04_interface_contracts/tools/run04.sh run_stability.py stability
bash 04_interface_contracts/tools/run04.sh run_blindspot.py blindspot
python3 04_interface_contracts/tools/make_results.py                  # RESULTS.md, analysis/attribution.md
cd 04_interface_contracts && python3 -m unittest discover -s tests -v   # 40 tests, no compiler needed
```

## Use the tool on your own package

```sh
cp -r my_workspace /tmp/ws_before && cp -r my_workspace /tmp/ws_after        # the tool adds a `probes/` package: use copies
# ... edit the library in /tmp/ws_after ...
python3 04_interface_contracts/src/ifacefp_cli.py extract --ws /tmp/ws_before --lib-pkg my_lib --ns my_lib --out before.json
python3 04_interface_contracts/src/ifacefp_cli.py extract --ws /tmp/ws_after  --lib-pkg my_lib --ns my_lib --out after.json
python3 04_interface_contracts/src/ifacefp_cli.py diff before.json after.json
python3 04_interface_contracts/src/ifacefp_cli.py blame before.json after.json --src app/main.blood --line 10
```

The library package must be a workspace member whose public items live in namespace `--ns`; see `LIMITATIONS.md` for what is probed.

## Compare two runs

```sh
python3 04_interface_contracts/tools/compare04.py <recorded_04_dir> <fresh_04_dir>
```

Compares fingerprints, digests, verdicts, diagnostics, producer counts and every `contract.json`/semantic diff byte for byte (timings excluded).
