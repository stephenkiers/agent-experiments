# Questions

## Year summary: clearing undone purchases clashes with ADR 0005

The ticket says closing a year clears its undone purchases, with their lines and everything that
belongs to them, out of the database. `docs/adr/0005-nothing-is-deleted.md` says no command removes
a row for good, and a ticket does not overrule a record.

**Decided:** that part is not built, and ADR 0005 is unchanged. Nothing is deleted or marked removed.
Those purchases stay undone: `purchase-get`, `undo-list` and `include_undone` still show them, and
`year-summary` still counts them in `undone`.

**For you to decide:** should closing a year really delete them? If so, ADR 0005 has to change
first. Backups made before a closing would still hold them.

## Other choices made

- **`redo` after closing.** Had they been cleared, the purchases undone at closing could not come
  back. So `redo` of one is a `conflict`, which keeps the closed year from gaining it back. A
  purchase undone after the closing can be redone.
- **What else a closed year allows.** The ticket names adding, assigning and splitting. Returns,
  gift marks, undo and `duplicate-resolve` still work, so a closed year's totals can still change.
  Should any of these be refused too?
- **`rule-apply`** assigns lines, so it passes over lines of closed years.
- **Waiting receipts.** `receipt-retry` lists one dated in a closed year under `failed` and stops it
  waiting, since it could never be added. Its text is kept.
- **No reopening.** The ticket gives no way to reopen a year, so there is none, including for a year
  closed by mistake or before it has ended.
- **Currency.** Closing closes the year in every currency, not only the one summarised.
- **Records.** ADR 0023 is new. ADR 0020 and 0022 are brought up to date with the points above.
