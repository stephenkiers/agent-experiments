# Questions and decisions taken without asking (T8)

Nobody answered these during the work. Each is the choice made, to be changed if it is wrong.

1. **Purchases added before this change have `reader: null`.** Earlier `receipt-read` purchases
   were stored without the reader's name, and nothing in the stored data tells them apart from
   typed-in purchases. They were not backfilled. If the database holds any, their `reader` is
   wrong (null, where it should be `plain`).

2. **A down reader is not checked against the text.** `receipt-read` with a reader that is down
   keeps the receipt even when its text is bad, because the reader cannot say whether it is bad.
   The text is judged only when `receipt-retry` runs with the reader up.

3. **Each failed `receipt-read` while a reader is down adds a new waiting receipt.** Reading the
   same file twice while the reader is down leaves two waiting receipts; the ticket does not say
   to merge them. The duplicate check only applies once they are added.

4. **`reader: null` in `receipt-read` is `invalid_input`**, not a request for the default reader.
   Leaving the field out gives the default.

5. **`receipt-retry` is not one transaction across all receipts.** Each receipt is settled on its
   own: a purchase and its receipt are settled together, so a crash part-way leaves the receipts
   after it still waiting, with nothing half-added.

6. **The `reader_unavailable` code** is the one code T8 adds to the contract (TICKET.md allows a
   ticket to add one).
