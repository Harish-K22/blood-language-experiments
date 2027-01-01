## 5. What the compiler itself re-does after an edit (`--self-profile`)

Warm cache, one library edit, then `blood --self-profile check`: the number of stage producers the query wave had to run. The unmodified downstream application has two call sites of `restock` and two of `note`.

| id | edit | summary changed (proposed contract) | producers (2 independent runs) | downstream verdict |
|---|---|---|---|---|
| V01 | whitespace and comment changes | no | 0 / 0 | ok |
| V02 | local variable introduced/renamed | no | 3 / 3 | ok |
| V03 | internal arithmetic refactor (`+=` becomes `x = x + n`) | no | 0 / 0 | ok |
| V04 | reorder independent operations in `add` | no | 3 / 3 | ok |
| V05 | extract existing logic into a private helper | no | 8 / 8 | ok |
| V12 | add an unrelated private function | no | 3 / 3 | ok |
| V06 | restock also writes `names` (the published E1) | yes | 5 / 5 | refused |
| V07 | restock no longer writes `stock` (removed mutation) | yes | 5 / 5 | ok |
| V08 | restock writes `names` through one private helper | yes | 8 / 8 | refused |
| V09 | restock writes `names` through two nested private helpers | yes | 11 / 11 | refused |
| V13 | a different public function (`note`) also writes `names` | yes | 5 / 5 | refused |
| V16 | restock writes `names` only on a rare data-dependent branch | yes | 5 / 5 | refused |
| V17 | restock writes `names` on a branch that can never run (`if false`) | yes | 5 / 5 | refused |
| V18 | note also writes `stock` | yes | 5 / 5 | refused |

Reading: an edit that leaves the summary equal re-runs only the edited function's own three stages (V02, V04, V12) or nothing (V01, V03); an edit that changes the summary re-runs two further producers, the two downstream callers of the changed function (V06, V07, V13, V16, V17, V18). V05 and V08/V09 add definitions, which adds producers of their own. This is the documented behaviour of compiler/query/stage/body.blood:3-7, seen from outside.

## 6. Cost
