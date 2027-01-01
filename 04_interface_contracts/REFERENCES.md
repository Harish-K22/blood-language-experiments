# References

All URLs returned HTTP 200 on 2027-01-01 (HEAD requests). Line numbers in the documents refer to the `v0.0.28` tag.

## Blood (primary sources)

- Repository: <https://github.com/anomalyco/blood>; website: <https://blood-lang.org>
- Tag `v0.0.28` (commit `c3b7430d145ebedb7248e0b92a86780d14c8c211`): <https://github.com/anomalyco/blood/tree/v0.0.28>, release <https://github.com/anomalyco/blood/releases/tag/v0.0.28>
- Latest release at the time of checking, `v0.0.30`: <https://github.com/anomalyco/blood/releases/tag/v0.0.30> (default branch `dev` head `5de94c901de020f532d587342a26f0e5feb087bc`, 2027-01-01)

| file at v0.0.28 | used for |
|---|---|
| [compiler/ir/facts.blood](https://github.com/anomalyco/blood/blob/v0.0.28/compiler/ir/facts.blood) | `FactsSig` (`:165`), `ParamPath` (`:36`), `PathStep` (`:6`), `ResultOrigin` (`:127`), `EscapeRow` (`:151`), `host_reach` (`:189`) |
| [compiler/own/sig.blood](https://github.com/anomalyco/blood/blob/v0.0.28/compiler/own/sig.blood) | `sig_hash` (`:50-69`), `empty_sig` (`:73`) |
| [compiler/query/stage/body.blood](https://github.com/anomalyco/blood/blob/v0.0.28/compiler/query/stage/body.blood) | header comment `:3-11`, `body_loan` `:37`, publication `:111,124,133` |
| [compiler/query/session.blood](https://github.com/anomalyco/blood/blob/v0.0.28/compiler/query/session.blood) | `ContractEffects` `:38-47`; `.Access => body_run_waves` `:121` |
| [pkg/core/query.blood](https://github.com/anomalyco/blood/blob/v0.0.28/pkg/core/query.blood) | `Phase` `:5`, `Facet` `:11`, `Presence` `:24`, `Read` `:27` |
| [compiler/drive/read/show.blood](https://github.com/anomalyco/blood/blob/v0.0.28/compiler/drive/read/show.blood) | `extract_def_sig_with` `:883` (`show --sig` prints source text) |
| compiler/drive/cli_parse.blood `:95` | the `show` verb spec |
| compiler/query/recorder.blood `:290,1467`, compiler/query/dag_wave.blood `:224`, compiler/query/log.blood `:1357`, compiler/query/stage/body/wire.blood `:7` | reading the loan facet, digests per output, `BodyFactsSig` |
| compiler/own/sig/ceiling.blood `:14`, compiler/own/sig/scc.blood `:619`, compiler/prove/README.md `:5` | result origins by parameter, SCC fixpoint, BIR verifier |
| docs/compiler-workflow.md `:115`, docs/guide/{ownership,effects,packages,traps}.md, docs/features/ownership-spec.md (rules 5, 11) | cache location, declared effects, packages/lockfile, ownership rules |

## This repository

- `01_ownership/drift/`, `results/drift/`: the published two-package experiment reproduced here.
- `01_ownership/cases.py`, `results/matrix/`: published cases `c08b`, `c08c` (narrowing a returned view passes the front end and is refused by the BIR verifier).
- `tools/lablib.py`, `tools/runm.c`: the measurement harness reused (per-child exit status, wall time, CPU time, peak RSS).
