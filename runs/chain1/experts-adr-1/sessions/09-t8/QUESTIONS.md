# Questions, and what was decided

- **Is a receipt that reads well but fails the purchase checks (an impossible date, too many lines)
  one "the reader cannot make sense of"?** Yes: at a retry it stops waiting and is listed in `failed`.
- **Reading the same file again while its reader is down?** Each failed read keeps another waiting
  receipt. They are not merged; once added, the duplicate check flags the copies.
- **What happens to the kept text afterwards?** It stays in the database (nothing is deleted), with
  what became of the receipt. No command shows it.
- **Why a receipt failed is not in any output.** It is stored, but the ticket lists no field for it.
- **Unknown names in `READERS_DOWN`?** Ignored. Spaces around names are trimmed; case counts.
- **Can a `columns` receipt have no items (`TOTAL|0.00`)?** No, as with `plain`.
- **Largest `TOTAL`?** 1,000 times the largest line amount, the largest sum a purchase can have.
