# Questions for the person

## 1. The example in product record 0001 contradicts its rule (please decide)

The record says tax and tip are shared **in proportion to** item amounts. Its example has Sam with
30.00 of items, Riley with 10.00 and 12.00 of tax and tip, and gives **6.00 each**. In proportion
it would be **9.00 and 3.00**; 6.00 each is an even split.

Decided: built the rule (9.00 and 3.00), taking the example to be a slip. The record is unchanged.
If you meant an even split, or something else, the division in `chargeParts`
(`src/core/charges.ts`) and ADR 0023 need to change.

## 2. Setting someone's part of tax and tip by hand

Product record 0001 says a person can set any such share by hand, and that it stays. This ticket
asks for no command that does so (`charge-set` sets the purchase's amounts, not anyone's part).
Decided: not built. It needs a ticket that says what the command looks like.

## 3. Items that are for nobody

Do they carry their part of tax and tip, or do the people and projects carry all of it?
Decided: they carry their part, which shows as `unassigned`.

## 4. Returns

Does returning an item give back, or move, some tax or tip?
Decided: no. A return takes off the line amount only, and the division stays as bought.

## 5. Duplicates

"Same total" now includes tax and tip, so the same receipt entered once with its tax and once
without is not flagged. `charge-set` does not look for duplicates again. Should items be compared
instead?

## 6. `charge-set` on other purchases

Decided: an undone purchase is `conflict` (product record 0003); one removed as a duplicate is
`not_found` (ADR 0016); naming neither `tax` nor `tip` is `invalid_input`.

## 7. Noticed, not changed: removed duplicates cannot be fetched

Product record 0002 says a removed duplicate can always be fetched by its id. ADR 0016 and the
code make its id unknown, so `purchase-get` answers `not_found`. This is older than this ticket
and outside it.
