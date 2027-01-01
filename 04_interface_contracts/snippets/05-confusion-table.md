### Detecting an interface change versus detecting a downstream break

Against the only ground truth available here: does the unmodified downstream application newly fail to compile? (V10a has no downstream call site that can distinguish it, so it counts as 'not broken'.)

| signal | changed and broke | changed, did not break | unchanged but broke | unchanged, did not break |
|---|---|---|---|---|
| whole textual signature listing digest (existing tooling) | 2 | 2 | 7 | 10 |
| proposed ownership-aware package fingerprint | 9 | 3 | 0 | 9 |

