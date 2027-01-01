# Snippets

Each file is cut verbatim from the recorded results (or, for 06, assembled from two recorded artifacts), and this script checks the verbatim property.

| file | shows | source | sha256 |
|---|---|---|---|
| `01-semantic-diff-e1.txt` | the semantic diff for the published E1 edit | `results/matrix/artifacts/V06/semantic_diff_vs_V00.txt` | `290da981de9e23ae` |
| `02-cli-demo.txt` | extract, diff and blame on the E1-style edit (listing byte-identical, downstream refused) | `results/cli_demo/transcript.txt` | `72090da04e9bb2af` |
| `03-three-way-e1.md` | existing diagnostic vs listing diff vs semantic diff for one failure | `results/analysis/attribution.md` | `46560b10f9a0e43c` |
| `04-cutoff-table.md` | producers re-run by the compiler after each edit | `RESULTS.md` | `dfaf3fe3ee616d54` |
| `05-confusion-table.md` | listing digest vs proposed fingerprint against downstream breakage | `RESULTS.md` | `24193b04f4c5897b` |
| `06-restock-contract-before-after.txt` | the per-function ownership part of the artifact before and after | `results/matrix/artifacts/{V00,V06}/contract.json` | `183772869da4203b` |
