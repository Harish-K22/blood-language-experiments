## V06: restock also writes `names` (the published E1)

Downstream call site newly refused: `s1_names_across_restock` (first failure at `app/main.blood:10`: `c.restock(0, 1)`).

**1. Existing compiler diagnostic (first downstream refusal):**

```
[access] rejected live_view: cannot mutate or move `c` while view `label` borrows it (borrowed at expr 1) — finish using `label` first or `.clone()` it (report_app:report_app.s1_names_across_restock) at app/main.blood:10:5 (expr 6)
```

Names the library function called on that line (`restock`): **no**.

**2. Existing signature tooling** (`blood map --sig 'catalog.*'`, before vs after):

```diff
(no difference)
```

**3. Proposed ownership-aware semantic diff** (`ifacefp diff`):

```
Function: catalog.Catalog.restock
  may change parameter `c` (fields):
      stock
    + names
```

Joined to the failing line (`ifacefp blame`): **catalog.Catalog.restock**.

## V08: restock writes `names` through one private helper

Downstream call site newly refused: `s1_names_across_restock` (first failure at `app/main.blood:10`: `c.restock(0, 1)`).

**1. Existing compiler diagnostic (first downstream refusal):**
