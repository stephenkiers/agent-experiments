# Questions and decisions from the merge of t2, t3 and t4

Nobody could be asked during the merge, so these are the choices made. Please confirm or redirect.

1. **Returns on a split line.** A line split between several people or projects can have returns.
   The branches did not say how they come off the shares. I chose: returns come off the shares
   in position order, each share losing at most what it holds, so the shares always add up to
   the line amount less its returns. The totals follow the same rule. If the ticket for returns
   says returns come off proportionally, change `totals` in `src/engine.ts`.

2. **`returned` on every line.** The returns branch added a `returned` field to purchases and
   lines. It now also appears on lines printed by `line-split` and `line-assign`, so every line
   shape is the same. Tests that compared these outputs exactly were updated to expect
   `"returned": "0.00"` (`tests/split.test.ts`). The contract allows extra fields.

3. **Parallel tests in one database.** The search test compared the whole purchase list, which
   other test files change while it runs. It now compares only its own currency, in the order
   `purchase-list` gives. The same kind of fix was already in the CLI test on the returns branch.

4. **Line shape helpers.** The split branch's `loadLine` (returns the printed line) is kept under
   that name. The returns branch's raw row loader is now `loadLineRow`, used only to check that a
   line exists before `line-assign`.

5. **`duplicate_of` on purchases.** Kept as the returns branch defined it. Search and count on the
   split branch are unchanged.
