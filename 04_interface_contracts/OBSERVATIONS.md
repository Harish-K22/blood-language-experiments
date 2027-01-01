# Observations

Numbers are from `RESULTS.md`; source references from `RESEARCH_NOTES.md`. Strength: **solid** = reproduced in a clean second workspace and mechanism understood; **suggestive** = reproduced, mechanism not isolated; **narrow** = true of these fixtures only. Nothing here measures AI coding agents.

## A. What Blood already does

**A1. The reader's mechanism exists internally (solid).** Every function has an inferred ownership summary (`FactsSig`: per-parameter `reads`/`changes` paths, `result_origins`, `escapes`, inferred host-capability reach, and a content hash). It is carried in its own facet (`ControlFlowLoan`), and callers record a read of *that facet's digest*, "never the code" (`compiler/query/stage/body.blood:3-11, 31-36`). Note the two hashes: `FactsSig.sig_hash` (domain `b2.facts-sig.v16`, a subset of the fields) is not the same thing as the digest of the serialized facet (`pkg/core/cache.blood:310-323`); I did not establish that they are equivalent. The facet digest is the reader's "hash the inferred footprint into the interface" as an **internal cache key**. I found no way to see it: in the recorded keyword searches of the v0.0.28 source (not an audit) no released verb prints it, and `blood show --sig` prints declaration text extracted from the source file (`show.blood:883`), which cannot depend on the body. A body-independent, declaration-level interface digest (`iface_stem`) also exists in the codec; it is not ownership-aware.

**A2. The compiler's own cut-off behaves exactly as documented (solid).** With a warm cache and one library edit, `--self-profile` reports the producers the query wave had to run. Edits that leave the summary equal re-ran only the edited function's three stages (V02, V04, V12) or none (comment-only V01, and the `+=` rewrite V03). Edits that change the summary re-ran **two more producers, the two downstream callers** of the changed function (V06, V07, V13, V16, V17, V18), in two independent runs each. So Blood distinguishes "body changed, contract equal" from "contract changed" already. *(RESULTS §5.)*

**A3. `needs`/`fails` and ownership are separate (solid).** Declared service effects live in the `Effects` facet (`ContractEffects`), the inferred footprint in `ControlFlowLoan`. In the matrix a new `needs` (V15) and a new `fails` (V19) **did** appear in the textual listing and broke the downstream package with ordinary check-phase diagnostics (`service_wiring`, `unhandled_failure`), two different failure modes from the ownership refusal (`live_view`).

## B. The published E1 and E4, explained

**B1. E0-E4 reproduce exactly (solid).** Byte-identical fixtures, same five verdicts, same digests (`2a25bc40bff1`, and `e1462b92ea84` for E4).

**B2. The E4 digest change is an addition, not a signature change (solid).** The published digest hashes the whole `blood map --sig 'catalog.*'` listing. E4 adds a *public* function (`Catalog.tidy`), so the listing gains a line. The per-function digest of `restock` is `d7220f1da691` in all five cases. The honest reading of the published result: in E1 the listing did not move while the downstream broke (body-only); in E4 the listing moved only because an item was added. E1 is the clean demonstration.

**B3. The existing signature listing is nearly blind to ownership breaks (solid for this matrix).** Against "does the unmodified application newly fail to compile?": listing digest 2 true positives (V15, V19, both signature-row changes), 7 false negatives (every pure-ownership break), 2 false positives (V11, V14).

## C. The proof of concept

**C1. An ownership-aware fingerprint separates the cases (solid for the main 21-state matrix only).** In that matrix (one library, one application, 20 edits) 9 of 9 downstream breaks moved the proposed fingerprint (0 false negatives); it stayed equal for all 7 edits hypothesised not to change the contract (comments, a local variable, reordering, a private helper extraction, an unrelated private function, the `+=` rewrite, and which column `label` lends from) and for the baseline, and it moved on 12 edits. The one hypothesis that failed is V10a (D1). The semantic diff named the right function every time, and for the ownership changes the right column (`stock` → `stock, names`, and so on). Example (`V06`, the published E1):

```
Function: catalog.Catalog.restock
  may change parameter `c` (fields):
      stock
    + names
```

**C2. A changed fingerprint is not a break (solid).** Three edits changed the contract without breaking this application: V07 (the function *stopped* writing a column: fewer writes cannot conflict), V11 (`u64` → `u32`, the caller's literal still fits), V14 (a new public function). A fingerprint is an alarm, not a verdict; only the compiler knows whether a given caller breaks. Conversely, V17 (a write under `if false`) moved the fingerprint **and** broke the caller: the compiler's summary is a may-set over the text, and the fingerprint inherits that.

**C3. Stable across workspace paths and repeats (solid).** Three workspaces with different names and depths, fresh caches: byte-identical canonical JSON for V00, V05, V06.

**C4. Failure attribution improved, in a narrow sense (suggestive).** For the 9 downstream-breaking edits: the existing compiler diagnostic named the library function called on the failing line in **1** (V19, whose message is "`catalog.Catalog.restock` raises `std.NotFound`"); the listing diff was non-empty in **2**; the proposed semantic diff joined to the failing line named the function in **9**. Example, V06: the compiler says *"cannot mutate or move `c` while view `label` borrows it"* at `c.restock(0, 1)`; the only tooling difference is the semantic diff above. Limits: the join is a regex on the downstream source line, used both to score and to blame; one application; the diagnostic is just as unhelpful for a *library author* who never sees the downstream error. It does not establish that agents or people fix the failure faster: that was not measured.

## D. Where it breaks

**D1. Returned-view origin changes are invisible (solid).** V10a narrows `pick` to always return `a`. My hypothesis (written beforehand) was "fingerprint changes". It did not, because the only observable for a returned view is a probe that mutates an argument while the view is live, and the compiler refuses that for *both* arguments before and after: front-end acceptance of narrowing is overruled by the BIR verifier (`LenderKilled`; published matrix cases c08b/c08c). The real summary (`result_origins`) probably does change; the probe cannot see it. V10b (which field a `label` lends from) is the same blind spot by a different route: the origin is per *parameter*, so no change is visible even in principle through this oracle.

**D2. Unsupported column types are a false negative by construction (solid).** A write to a `Map` column broke the downstream call site while the fingerprint stayed equal, in a controlled pair: a `Vec` column write moved the fingerprint, a `Map` column write did not. The artifact does say `unsupported: column type Map<str, str> not probed`, inside the hashed contract, so a consumer can see the gap; but the *change* is unseen.

**D3. The compiler's may-set leaks into the fingerprint (solid).** V16 (write on a rare branch) and V17 (write under `if false`) change the fingerprint and break callers, because Blood's summary has no path sensitivity. A fingerprint built from the true summary would do the same, which makes harmless-at-runtime edits visible interface changes.

**D4. Cost and coverage scale with probes (solid).** 12 probe functions for this library, one `blood check` (tens of milliseconds to about 0.2 s cold; see RESULTS §6). Growth is (mutable struct parameters × `Vec` columns) + (view-returning functions × parameters). Scalars, nested paths, enum payloads, `move` parameters and closures are not probed.

## E. What I got wrong on the way (kept in `results/failed_attempts/`)

1. **First matrix run: two false negatives (V13, V18).** The probe generator refused to invent an argument for a `move msg: str` parameter, so `note` was never probed, and "unprobed" was hashed as if it meant "writes nothing". Fix: literals for `str`, and unsupported functions are now recorded *inside* the hashed contract.
2. **Second run: signature-level breaks looked harmless (V15, V19).** My diagnostic parser understood only the access-phase format `(pkg:pkg.fn)`; check-phase refusals print `(pkg.fn)`.
3. **A probe for a function with new `needs`/`fails` would have been refused for the wrong reason.** Probes now carry the callee's rows and propagate failures, and only `live_view`/`lower:` refusals count as ownership conflicts.
4. **The compiler-patch build failed** (memory). `results/compiler_build_attempt/`.
5. **A shell working-directory slip deleted one run's raw output** (documented in `failed_attempts/README.md`).

## F. One thing this experiment cannot say

Whether *making summaries visible* changes anything for an AI agent. The reader's claim is about agents; the evidence here is about diagnostics and a diff. The argument is plausible (a named function and column is more actionable than "view `label` borrows `c`") and untested.
