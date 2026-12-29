# Questions for the person

## 1. Equal sharing of tax and tip clashes with product record P1 (not built)

The ticket says tax and tip are "shared equally between the people and projects that have a share
in the purchase, whatever each one's items came to". `docs/product/0001` says they are shared "in
proportion to the item amounts that are theirs".

A ticket does not overrule that record, so equal sharing is **not built** and the record is
unchanged. `totals` shares tax and tip in proportion, as P1 says. Example: Ana has 30.00 of items,
Bo 10.00, tax and tip 8.00. Built: Ana 6.00, Bo 2.00. The ticket's wording: 4.00 each.

Do you want equal sharing? If so, P1 needs to change first.

## 2. Setting a party's share of tax or tip by hand (not built)

P1 also says a person can set any such share by hand, and it stays. No command does that, and this
ticket does not ask for one. Should a later ticket add it?

## 3. What was decided where the ticket and P1 leave it open

- **Items for nobody** take no part of tax or tip; it all goes to the people and projects on the
  purchase. Should the unassigned items carry their proportion instead?
- **Nobody has an item amount** (no shares, or only on 0.00 lines): tax and tip are `unassigned`.
  So a person whose only item costs 0.00 gets none.
- **Returns** do not change tax, tip or their proportions. Someone who returned everything still
  carries their part. A return cannot give back tax or tip; `charge-set` can lower them.
- **Totals elsewhere:** `min_total`, `max_total`, `purchase-count` and duplicate detection use the
  new total, with tax and tip. So the same items with a different tip are not flagged as a
  duplicate. `charge-set` does not check for duplicates again.
- **Gifts** still count the line amount only.
- **`charge-set` on an undone purchase** is `conflict` (P3). With neither `tax` nor `tip` it is
  `invalid_input`.
