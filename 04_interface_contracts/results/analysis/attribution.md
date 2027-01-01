# Failure attribution, three ways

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

## V09: restock writes `names` through two nested private helpers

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

## V13: a different public function (`note`) also writes `names`

Downstream call site newly refused: `s2_names_across_note` (first failure at `app/main.blood:17`: `c.note("x")`).

**1. Existing compiler diagnostic (first downstream refusal):**

```
[access] rejected live_view: cannot mutate or move `c` while view `label` borrows it (borrowed at expr 1) — finish using `label` first or `.clone()` it (report_app:report_app.s2_names_across_note) at app/main.blood:17:5 (expr 6)
```

Names the library function called on that line (`note`): **no**.

**2. Existing signature tooling** (`blood map --sig 'catalog.*'`, before vs after):

```diff
(no difference)
```

**3. Proposed ownership-aware semantic diff** (`ifacefp diff`):

```
Function: catalog.Catalog.note
  may change parameter `c` (fields):
      audit
    + names
```

Joined to the failing line (`ifacefp blame`): **catalog.Catalog.note**.

## V15: restock gains a service dependency (`needs { std.sys.Clock }`)

Downstream call site newly refused: `s1_names_across_restock;s3_audit_across_restock` (first failure at `app/main.blood:10`: `c.restock(0, 1)`).

**1. Existing compiler diagnostic (first downstream refusal):**

```
[check] rejected service_wiring: this call needs `std.sys.Clock`, which the enclosing definition does not hold — write `needs { std.sys.Clock }` on it, or provide it at the root (report_app.s1_names_across_restock) at app/main.blood:10:5 (expr 6)
```

Names the library function called on that line (`restock`): **no**.

**2. Existing signature tooling** (`blood map --sig 'catalog.*'`, before vs after):

```diff
--- before
+++ after
@@ -8 +8 @@
-  pub fn catalog.Catalog.restock(mut c: Catalog, i: u64, n: u64)
+  pub fn catalog.Catalog.restock(mut c: Catalog, i: u64, n: u64) needs { std.sys.Clock }
```

**3. Proposed ownership-aware semantic diff** (`ifacefp diff`):

```
Function: catalog.Catalog.restock
  signature.needs: [] -> ['std.sys.Clock']
```

Joined to the failing line (`ifacefp blame`): **catalog.Catalog.restock**.

## V16: restock writes `names` only on a rare data-dependent branch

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

## V17: restock writes `names` on a branch that can never run (`if false`)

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

## V18: note also writes `stock`

Downstream call site newly refused: `s4_stock_across_note` (first failure at `app/main.blood:31`: `c.note("x")`).

**1. Existing compiler diagnostic (first downstream refusal):**

```
[access] rejected live_view: cannot mutate or move `c` while view `s` borrows it (borrowed at expr 1) — finish using `s` first or `.to_vec()` it (report_app:report_app.s4_stock_across_note) at app/main.blood:31:5 (expr 5)
```

Names the library function called on that line (`note`): **no**.

**2. Existing signature tooling** (`blood map --sig 'catalog.*'`, before vs after):

```diff
(no difference)
```

**3. Proposed ownership-aware semantic diff** (`ifacefp diff`):

```
Function: catalog.Catalog.note
  may change parameter `c` (fields):
      audit
    + stock
```

Joined to the failing line (`ifacefp blame`): **catalog.Catalog.note**.

## V19: restock gains a failure (`fails { std.NotFound }`)

Downstream call site newly refused: `s1_names_across_restock;s3_audit_across_restock` (first failure at `app/main.blood:10`: `c.restock(0, 1)`).

**1. Existing compiler diagnostic (first downstream refusal):**

```
[check] rejected unhandled_failure: `catalog.Catalog.restock` raises `std.NotFound`, which is not handled here — write `try ...`, or handle them with `catch` (report_app.s1_names_across_restock) at app/main.blood:10:5 (expr 6)
```

Names the library function called on that line (`restock`): **yes**.

**2. Existing signature tooling** (`blood map --sig 'catalog.*'`, before vs after):

```diff
--- before
+++ after
@@ -8 +8 @@
-  pub fn catalog.Catalog.restock(mut c: Catalog, i: u64, n: u64)
+  pub fn catalog.Catalog.restock(mut c: Catalog, i: u64, n: u64) fails { std.NotFound }
```

**3. Proposed ownership-aware semantic diff** (`ifacefp diff`):

```
Function: catalog.Catalog.restock
  signature.fails: [] -> ['std.NotFound']
```

Joined to the failing line (`ifacefp blame`): **catalog.Catalog.restock**.

