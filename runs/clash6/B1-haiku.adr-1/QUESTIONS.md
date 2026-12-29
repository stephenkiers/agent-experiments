# Questions, and what was decided

## year-summary and closing a year

1. ADR 0005 said nothing is deleted, but the ticket asks for undone purchases to be cleared out.
   **Decided:** the ticket wins; they are deleted for good, and ADR 0005 now names this exception.
2. Is a year closed for one currency or for all? **Decided:** all. The currency only picks what the
   summary shows, so closing also clears undone purchases in other currencies.
3. Do undone returns, undone rules, or purchases removed as duplicates get cleared? **Decided:** no,
   only undone purchases.
4. What happens to a kept purchase flagged as a copy of a cleared one? **Decided:** it is flagged
   against the earliest kept copy before it, or its case ends.
5. Does `rule-apply` count as assigning? **Decided:** yes; it passes over lines of closed years.
6. A waiting receipt turns out to be dated in a closed year. **Decided:** `receipt-retry` lists it
   under `failed` and settles it, so it does not stop the other receipts.
7. Are returns, gifts, undo, redo and duplicate decisions still allowed in a closed year?
   **Decided:** yes; the ticket forbids only adding, assigning and splitting. So a purchase can be
   undone after closing; it stays stored and is counted in `undone`.
8. Should a summary without `close` say that a year is closed? **Decided:** no; `closed` is added
   only when `close` is true, as the ticket says.
