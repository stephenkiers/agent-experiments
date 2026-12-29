# Questions from the tax and tip ticket

## 1. Equal sharing clashes with product record P1 (needs your decision)

The ticket says tax and tip are shared equally between the people and projects on a purchase,
whatever their items came to. `docs/product/0001` says they are shared in proportion to each one's
item amounts, and a ticket does not overrule a record.

**Done:** the equal split is not built. Totals share tax and tip in proportion, as P1 says. The
record is unchanged. If you want equal shares, change P1, then `chargeShares` in
`src/core/charges.ts`.

P1 also says a person can set any such share by hand. No command does that yet and this ticket did
not ask for one. Should a later ticket add it?

## 2. Cases P1 and the ticket leave open

- Items for nobody carry no tax or tip while anyone has a share. If nobody does, or all shares are
  0.00, the tax and tip are unassigned. Should unassigned items carry their proportion instead?
- A return changes neither the tax and tip nor how they are shared: parts follow the amounts as
  bought. Should a return give some tax back, or move the proportions?
- A leftover cent goes to whoever appears first on the lines.

## 3. Meaning of "total" elsewhere

`total` now includes tax and tip, so `min_total`, `max_total`, `purchase-count` and duplicate
detection use it too. A later `charge-set` does not re-check for duplicates. `gift-year` and
`gift-person` count line amounts only. Is that what you want?

## 4. `charge-set` details

It needs at least one of `tax` and `tip` (`invalid_input` otherwise), refuses an undone purchase
with `conflict` (P3), and answers `not_found` for a removed duplicate, as other commands do.
Receipt readers read no tax or tip, so a receipt's purchase starts with zero.

## 5. Noticed, not changed: removed duplicates

`docs/product/0002` says a removed duplicate can always be fetched by id. ADR 0016 and the code
answer `not_found`. This predates the ticket and was left alone. Which should hold?
