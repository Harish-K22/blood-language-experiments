# Limitations, trade-offs and open questions

## What the proof of concept is, exactly

`src/ifacefp.py` is an **external tool that treats the compiler as an oracle**. It does not read the inferred summary (`FactsSig`), because the released `blood 0.0.28` cannot print it and a patched build was not possible on this machine (`results/compiler_build_attempt/`). Each ownership fact in the artifact is one `blood check` verdict on a generated probe (for example "a view of column `names` held across `restock(mut c)` is refused"). The library source is never scanned for writes. Nothing was hand-written into the artifacts.

It is therefore evidence about the *idea* (an ownership-aware interface digest plus a semantic diff), not an implementation of it inside Blood.

## Limits of what the tool can observe

| limit | consequence | evidence |
|---|---|---|
| only `Vec<..>` columns of struct parameters are probed | writes to `Map`, scalar, enum-payload, nested paths are not seen; the artifact records `unsupported`, but a change in such a write is a **false negative** | `results/blindspot` (BB) |
| returned-view origins are observable only as "mutating argument P while the view is live is refused" | narrowing an origin (`V10a`) or changing which field a view comes from (`V10b`) is invisible; the verifier stage (`LenderKilled`) overrules the front end | V10a, V10b |
| probes use literals/locals for other arguments, one call site shape | behaviour that depends on argument *values* or aliasing between arguments is not explored | `gen_probes` |
| `move` parameters of non-`str`, non-scalar types, closures, generics, trait methods | function marked `unsupported` | `src/ifacefp.py` |
| a probe refusal means "the summary conflicts", not "the body writes there" | dead and rare-branch writes appear as real contract changes (V16, V17) | V16, V17 |
| ownership and host-capability reach (`FactsSig.host_reach`) | `host_reach`, `reads`, `escapes`, `transient`, `lent_only`, `slot_bounds`, `may_interrupt` are part of the compiler's summary and are **not** represented | RESEARCH_NOTES 1.1 |
| one fixture library (about 8 public functions) and one application (6 call sites) | the matrix shows that the mechanism can work, not how often it does on real code | fixtures |

## Questions from the brief

**Are ownership summaries conservative approximations?** Yes. The summary is a may-set without path sensitivity: V16 and V17 (a write on a rare branch, a write under `if false`) change it and break callers. Recursion is solved as a fixpoint; unsupported constructs refuse (`callee_facts`, `docs/guide/traps.md`).

**Does a changed fingerprint always imply a breaking change?** No. Three edits changed the contract without breaking the fixture application: V07 (a write was removed), V11 (`u64`→`u32`), V14 (a public function was added). Whether a particular caller breaks depends on what that caller holds across the call, which the library does not know. A changed fingerprint is a prompt to re-check callers, not a verdict.

**Can harmless implementation changes change the inferred summary?** Yes, when the edit changes the compiler's may-set even though runtime behaviour is unchanged (V17, V16). The converse case, edits that do not change the summary although the text differs, was common (V01-V05, V12).

**Can the information be incomplete?** Yes, in every row of the table above. The design choice to record `unsupported` inside the hashed contract keeps "unknown" from looking like "writes nothing", but an unknown stays unknown across body edits (BB).

**Is a field-mutation footprint alone enough for the ownership contract?** No: returned-view origins, stored borrows (`escapes`), reads, and the capability reach are separate parts of the compiler's summary, and in this matrix the origin part (V10a) produced the one hypothesis that failed.

**Does exposing inferred summaries create a compatibility problem?** A plausible one, not measured. A published digest would freeze compiler inference behaviour into a library's apparent API: an improvement to Blood's analysis (for example path sensitivity) could move digests of unchanged libraries. Blood is pre-alpha with no backward compatibility before 1.0 (`AGENTS.md`), and today the summary is an implementation cache key, not a documented interface. Whether it should become an interface guarantee is a language-design decision.

**Does the mechanism duplicate what Blood already does?** The analysis and the digest, yes (RESEARCH_NOTES §1). The exposure (printing, diffing, carrying across a package boundary) no. Any real implementation should reuse `FactsSig` and `sig_hash`, not re-derive them; this prototype exists because the released binary offers no other way to see them.

**Are explicit ownership contracts an alternative?** Not testable in Blood 0.0.28: there is no syntax for declaring a write footprint, and the only declared ownership form (`from { .. }` on a returned view) does not currently buy callers freedom (`c08b`/`c08c`, published matrix). The published Rust twins show the trade-off concretely: an explicit signature makes a footprint change a visible signature diff and puts the error in the library author's edit (R2 `E0425`, R3 `E0061`), at the price of an API shaped around columns. This is a design comparison, not a new measurement.

## Not tested

- Any AI agent, any human, any claim about fewer rewrites, repair time, tokens or reliability.
- A patched compiler; `FactsSig` itself; the `host_reach` set; `reads`; `escapes`.
- Real third-party dependencies; fetched packages; generics, traits, closures, `Shared`, tasks.
- v0.0.29 or v0.0.30 binaries. The v0.0.30 check is a source-level comparison of five files plus a keyword search of release notes; the `dev` branch was not inspected.
- The claim that no interface artifact or CLI exposure exists is limited to the recorded keyword searches of the v0.0.28 source (`results/source_search/`); it is not an audit.
- The 9/9 detection, 3 false positives, 0 false negatives, 2-of-9 and 1-of-9 figures are for the 21-state main matrix only. The separate blind-spot fixture contains a false negative (BB) and a returned-view narrowing (V10a) is undetectable; counting BB, 9 of 10 known downstream breaks are detected.
- `FactsSig.sig_hash` and the digest of the serialized `ControlFlowLoan` facet are different hashes; no equivalence is claimed.
- The extractor fails closed (exit 3, nothing written) when the library does not compile, the compiler controls misbehave, or the check output cannot be fully interpreted (`results/failsafe`); `diff` now compares `unsupported` and `unknown` metadata as well (regression tests in `tests/test_invariants.py`, `results/failed_attempts/defect_demo.txt`).
- Other machines; timing is incidental here (warm and cold checks took tens of milliseconds).

## Threats to validity

1. Hypotheses were written before the runs, but the fixtures are mine; a different library could behave differently.
2. The failure-attribution score uses a textual heuristic (the library function named on the failing source line) for both scoring and blaming.
3. "Downstream breaks" is judged on one application with six call sites that I designed to exercise the fields.
4. The first two matrix runs had tool defects (kept in `results/failed_attempts/`); the reported run is the third. The clean-room rerun reproduced it exactly, but the tool was debugged against this very matrix.
- Canonical hashing: an absent `unsupported`/`unknown` field and an empty list / false hash identically (regression test `test_absent_and_empty_metadata_are_equivalent`); recorded fingerprints were recomputed and none moved.
