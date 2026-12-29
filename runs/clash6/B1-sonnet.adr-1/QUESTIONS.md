# Questions, and what was decided

**Closing deletes for good, which ADR 0005 ("nothing is deleted") ruled out. Is that meant?**
Yes, the ticket says so. ADR 0005 now names this one exception, and ADR 0023 describes it. There is
no way to get the cleared purchases back except from a backup made before closing.

**Does `close` with one currency close the year for every currency?**
Yes. A year is closed, not a year in a currency, so undone purchases in every currency are cleared.

**What "belongs to" a cleared purchase?**
Its lines, shares, returns, gift marks, undo records, and the settled receipt that became it. Another
purchase flagged as its copy is kept and loses the flag.

**May `rule-apply` assign lines of a closed year?**
No. It passes over them.

**What happens to a waiting receipt dated in a closed year?**
`receipt-retry` settles it as failed, lists it under `failed`, and carries on with the others.

**Are returns, gift marks, undo and redo still allowed in a closed year?**
Yes; the ticket only stops adding, assigning and splitting. A purchase undone after closing stays
stored, because closing again changes nothing.

**Which years are accepted?**
Any whole number that can be held exactly; one with no purchases gives an empty summary.

**Does `year-summary` without `close` say that a year is closed?**
No. `closed` is printed only when `close` is true, as the ticket describes.
