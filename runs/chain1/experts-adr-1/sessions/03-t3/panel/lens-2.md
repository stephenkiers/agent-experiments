- **The return cap must hold under concurrent runs.** Writes run at `READ COMMITTED`, so `return-add` must lock the line (`SELECT … FOR UPDATE`) first, then sum its returns in a later statement, check in `bigint` cents and insert, all in one `store.write`. A check made before the lock, or in the same statement that takes it, lets two processes together return more than the line amount.

- **Removal should be a soft delete (`removed_at`), with one rule that a removed purchase does not exist to any other command.** `purchase-get`, `purchase-list`, `totals` and duplicate matching must exclude it, and `line-assign` and `return-add` on its lines must be `not_found`, including through `lockLine`, which reads `lines` alone today. The README should say that the data of a removed purchase stays in the database, so nobody takes removal for erasure.

- **A write must not land on a purchase while it is being removed.** `duplicate-resolve` locks the purchase row `FOR UPDATE`; `return-add` and `line-assign` lock that row too (shared is enough) and check `removed_at` only after the lock is held. Take the purchase lock before the line lock everywhere.

- **`duplicate-resolve` must act only on an open case, decided under that lock.** Of two concurrent calls, say `keep:true` and `keep:false`, exactly one succeeds and the other gets `conflict`, so a purchase already confirmed as real can never then be removed.

- **`keep` is destructive input and must be a real JSON boolean.** A missing value, `"false"`, `0` or `null` is `invalid_input`, never coerced or defaulted.

- **Decide what a removed id answers.** `duplicate-resolve` on it is `conflict`, because the id is known but is not an open case; every other command treats it as `not_found`. A never-issued or unstorable id (NUL, lone surrogate) is `not_found`, checked with `isStorable` as existing commands do.

- **Duplicate detection needs serialising.** Two simultaneous `purchase-add` or `receipt-read` runs would otherwise both see no earlier copy and neither would be flagged. Take a transaction-scoped advisory lock before the lookup and insert, and hold it to commit; one global key, distinct from the migrate lock, is enough.

- **Merchant text is untrusted, including text from receipts, so compare it for equality only.** Never use it as a `LIKE`, `ILIKE` or regex pattern, where `%` or `_` would flag unrelated purchases and expose them to removal. Normalise it with one function (trim, then lower-case) and pass it only as a query parameter.

- **Only the engine sets `duplicate_of` and `returned`.** Values for them in `purchase-add` input or from a receipt reader are ignored, and `receipt-read` goes through the same `addPurchase` check, so no input can mark a purchase as a removable duplicate or clear the mark.