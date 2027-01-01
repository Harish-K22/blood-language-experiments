# Research notes: what Blood already does with inferred ownership summaries

Primary source: Blood **v0.0.28**, commit `c3b7430d145ebedb7248e0b92a86780d14c8c211` (tag `v0.0.28`, the same tree the published experiments used). All `path:line` references are to that commit and were read in the checkout. A separate section at the end records what a light check of v0.0.30 showed. The compiler binary used for every experiment is `blood 0.0.28 (#de7e0ab5, store vintage #b6a0044a)`.

## 0. Question

A reader proposed hashing "the inferred effect set" into the interface artifact, so a body change that alters what a function touches shows up as an interface diff. Before building anything I checked what the compiler already does.

**Terminology.** The reader means inferred *ownership and mutation footprints*. Blood keeps three different things in three different places, and they must not be conflated:

| what | where it lives | phase / facet |
|---|---|---|
| textual signature (names, types, modes) | `blood.Sig` | `Contract` / `Signature` |
| declared service effects: `needs`, `fails`, declared `from` rows, `requires`, a service's default layer | `ContractEffects` (`compiler/query/session.blood:38-47`) | `Contract` / `Effects` |
| **inferred ownership summary**: what each body may read/change per parameter path, what a returned view may borrow, stored borrows, plus inferred host-capability reach | `blood.FactsSig` (`compiler/ir/facts.blood:165`) | `Access` / `ControlFlowLoan` |

Facet and phase names: `pkg/core/query.blood:5` (`Phase`), `:11-14` (`Facet`: `Signature, Effects, ..., ControlFlowLoan, CheckedUnit, ...`).

## 1. Findings (v0.0.28)

### 1.1 The ownership summary exists, is complete per function, and is content-hashed

- `FactsSig` (`compiler/ir/facts.blood:165-200`): `reads` and `changes` are `Vec<Vec<ParamPath>>` indexed by parameter; `ParamPath { input, steps }` (`:36`) with `PathStep` = `Field{index} | VariantField | Element | Deref | UnionField` (`:6`); `origins`; `result_origins: Vec<Vec<ResultOrigin>>` (`:127`), `escapes: Vec<EscapeRow>` (`:151`); `total`, `deterministic`, `transient`, `lent_only`, `slot_bounds`, `unshared_extern`, `may_interrupt`; and `host_reach: u32` (`:189`), a bitmask of host capabilities reached **transitively** from the body. The last one is an inferred effect set in the literal sense, distinct from the declared `needs` row.
- `changes` is the inferred **mutation footprint** the reader asked about. It is per *parameter path*, in field **indices**, not names.
- `sig_hash(s)` (`compiler/own/sig.blood:50-69`) packs `reads, changes, origins, total, deterministic, worker_sync, transient, lent_only, slot_bounds, result_origins, escapes, unshared_extern, host_reach, op_host_reach, may_interrupt, op_may_interrupt` and digests them under `FACTS_SIG_DOMAIN` (`"b2.facts-sig.v16"`, `compiler/ir/wire_domains.blood:4`). `empty_sig` (`:73`) seeds `hash` with it. **This `sig_hash` is a digest of a subset of `FactsSig` fields only.** It is distinct from the digest of the serialized `ControlFlowLoan` facet (see 1.3).
- A comment on the struct (`facts.blood:159-164`) says "Only this part [reads, changes, origins] affects a caller's facts key", while `sig_hash` also hashes the later fields. I did not establish which is authoritative for the cache key (see 1.3); the two texts are not obviously consistent.

### 1.2 It is published as a separate facet and is what callers read

- `compiler/query/stage/body.blood:3-11` (header comment): the `Access` stratum publishes **two independent facets**: `ControlFlowLoan`, "what a caller is held to", and `CheckedUnit`. "A body edit that leaves the facts equal therefore wakes no loan caller, and a changed inferred loan wakes exactly the callers that read it." "An external definition arrives as its `Signature` row ... and, when the body actually calls it, as its `ControlFlowLoan` summary".
- `body_loan` (`body.blood:37`, doc `:31-36`) is "the only facet read of a callee's body, so a caller's recorded read set names the summary and never the code".
- Production: `body_publish` (`:133`), `body_publish_access` (`:124`), `body_publish_summary` (`:111`); payload `BodyFactsSig { sig: Option<FactsSig>, ... }` (`compiler/query/stage/body/wire.blood:7`). Dispatch: `compiler/query/session.blood:121` (`.Access => body_run_waves`).
- Consumption: `FrontReads.loan` (`compiler/query/recorder.blood:290`, implementation reads `output_key(provider, .ControlFlowLoan)` at `:1467`).

### 1.3 It already feeds invalidation (early cut-off)

A cached result records the reads it made. `Read { selector, seen: Presence }` with `Presence::Present(ContentDigest)` (`pkg/core/query.blood:24,27`), and the wave keeps a `ContentDigest` per output facet (`compiler/query/dag_wave.blood:224`). So a caller's cache key contains the digest of each callee's `ControlFlowLoan` output, not of its code. **That digest is not `FactsSig.sig_hash`.** The facet payload is `packed(BodyFactsSig{sig: Option<FactsSig>, is_deferred, deferred_for_caller, handoff_target})` (`body.blood:111,124,133`; `body/wire.blood:7`), and the digest the reader records is `ready_digest(facet, payload)` = `streamed_facet_digest(facet.tag(), 0, payload)` (`pkg/core/cache.blood:310-323`): a different algorithm and domain, computed over the whole packed facet bytes (which include the `FactsSig`, its `hash` field, and the BodyFactsSig flags). The facet digest therefore changes whenever those bytes change; whether that is exactly when `sig_hash` changes was not established, and I make no claim that the two are interchangeable. The reader's "hash the inferred set into the interface" corresponds most directly to the facet digest as an internal cache key, with `sig_hash` being one ingredient of the bytes it covers. `compiler/query/log.blood:1357` groups `Signature | Fields | Effects | ControlFlowLoan` as `Summary` facets. **This is the reader's mechanism, working as an internal early-cut-off key.** Experiment 4c confirms it from outside (`RESULTS.md` §5): equal-summary edits run 3 producers (the edited function's own), changed-summary edits run 2 more, the two downstream callers.

### 1.4 It crosses packages through the same mechanism; I found no serialized distributable artifact

Workspace members and dependencies are ingested as source into the same query engine; a callee in another package is read through the same `Signature`/`ControlFlowLoan` facets (`body.blood:9-11`). In the keyword searches recorded in `results/source_search/source_search.txt` (v0.0.28, directories `compiler docs std pkg apps skills`; a search, not an audit of the tree) I found **no serialized ownership-interface artifact** that a package publishes: `package.lock` pins *source contents* (`docs/guide/packages.md`), `--emit` offers `exe|dylib|cdylib|staticlib|ir` (`docs/guide/ffi.md`), and `PkgMeta` (`recorder.blood:292`) is package metadata, not summaries. The facets live in the store (`BLOOD_CACHE_DIR`/`--db`, `docs/compiler-workflow.md:115`). This is a "found nothing in these searches" result, not a proof of absence. One related thing *was* found: the codec computes a per-definition `iface_stem` ("the interface-only projection of the same bytes", `compiler/codec/codec.blood:783-791`, domain `blood.iface-stem.v1`, field `iface_stem` on `blood.Def`, `compiler/def.blood:635`). It is a declaration-level digest of the encoded definition; it involves no ownership inference, so it is not the ownership-aware contract proposed here, and I found no driver code that prints it (its consumers I saw are in the codec, ingest, import and lint layers).

### 1.5 What the CLI exposes, and what it does not

- `blood show --sig` and `blood map --sig` print the **declaration text**: `compiler/drive/read/show.blood:883` calls `extract_def_sig_with(source, d.display, d.tag, ...)`, i.e. it extracts the signature from source text. The CLI spec is `compiler/drive/cli_parse.blood:95` (`--sig --docs --callers --expanded`). `blood --help-all` lists no verb that prints `FactsSig`, its hash or the facet digest (checked for the 0.0.28 binary). `--self-profile` prints stage counts only.
- So the inferred `changes`/`result_origins` are **not visible** in any 0.0.28 tool output I found. The unchanged listing digest in the published E1 is therefore unsurprising: the textual signature is, by construction, independent of the body.
- The read-only `show` path (`K2Read`, `compiler/drive/read/model.blood:40`) does not run the query engine and holds no facet data; exposing summaries would need a change in the driver, not a flag in the printer.

### 1.6 Declared versus inferred

`needs` and `fails` are **declared**, checked against the body (`service_wiring`, `unhandled_failure`), and stored in the `Effects` facet. The ownership footprint is **inferred** and has no declaration syntax: the only declared ownership information is the `from { ... }` row naming what a returned view may borrow (`ContractEffects.from_row`). I found no syntax for declaring a write footprint (`docs/guide/ownership.md`, `docs/features/ownership-spec.md`, `skills/blood/references/language.md`). Experiment 1 of the published work (`c08b`, `c08c`) showed that narrowing a returned view with `from { a }` passes the front end and is then refused by the BIR verifier (`compiler/prove/README.md:5`, "certificate-checking verifier"), so even the declared form does not currently give callers extra freedom.

### 1.7 Summaries are conservative by construction

Recursion is solved as an SCC fixpoint (`compiler/own/sig/scc.blood`, `SccGap` at `:619`); result origins are named by *parameter* (`compiler/own/sig/ceiling.blood:14`, and ownership-spec rule 11); unknown or unsupported constructs refuse rather than guess (`callee_facts` cascades, `docs/guide/traps.md`). Experiments V16/V17 (a write on a rare branch, a write under `if false`) confirm that the footprint is a may-set, not a must-set.

## 2. Is the reader's proposal new?

- **The mechanism is not new.** A content-hashed, body-inferred ownership summary, published as its own facet and used as the invalidation key for callers, exists in v0.0.28 (1.1-1.3).
- **The exposure appears to be missing (in v0.0.28, per the searches above).** I found no released command that prints the summary, its hash or the facet digest, no artifact that carries it across a package boundary, and no tool that diffs it. That part of the proposal (an interface artifact and a semantic diff a human or tool can read) is a tooling gap, not an analysis gap.
- **Separate from the summary,** the proposal's stronger reading, making the inferred footprint part of the *public contract* that a library author is held to, is a language-design choice: it changes what counts as a breaking change. The compiler does not currently treat it that way (1.6).

## 3. What was attempted to get the real `FactsSig`

A patched compiler that prints `FactsSig` from `body_run_waves` (1.2) would be the cleanest source. Loading and building the self-hosted compiler was tried under a memory watchdog and **abandoned**: the WSL VM was reset under host memory pressure at about 5.3 GB. Evidence and the decision are in `results/compiler_build_attempt/`. No patch is published because none could be built and tested. The proof of concept therefore obtains ownership facts from the only other source that is the compiler's own judgement: its `blood check` verdicts on probes (see `src/ifacefp.py`, `LIMITATIONS.md`).

## 4. v0.0.30 (separate from the findings above)

Latest release at the time of checking (2027-01-01): `v0.0.30` (tags `v0.0.28`, `v0.0.29`, `v0.0.30`; default branch `dev` head `5de94c901de020f532d587342a26f0e5feb087bc`). Raw files fetched at tag `v0.0.30` are in `results/newer_version_check/`.

- `compiler/ir/facts.blood`, `compiler/own/sig.blood`, `compiler/drive/read/show.blood`: **byte-identical** to v0.0.28 (ignoring line endings).
- `compiler/query/stage/body.blood`: 41 differing lines, a refactor of CFG retention (`BodyShape` gains `keep_cfg`/`root`); the `ControlFlowLoan` publication and the header comment are unchanged.
- `blood show`'s CLI spec is unchanged (`--sig --docs --callers --expanded`); other verbs changed (145 differing lines in `cli_parse.blood`).
- Neither release's notes mention an exposed ownership summary or interface fingerprint.
- Scope, exactly: five files fetched at the `v0.0.30` tag (`facts.blood`, `own/sig.blood`, `show.blood`, `body.blood`, `cli_parse.blood`) and compared with v0.0.28; the release notes of v0.0.29 and v0.0.30 were searched for keywords only (not read in full); the `dev` branch beyond its head commit id was not inspected; no v0.0.30 binary was installed or run. These are source-level observations about those files. They do not show that v0.0.30, or any later version, behaves the same as v0.0.28 in any respect not covered by them (for example a new verb or a new package artifact in a file that was not fetched).
