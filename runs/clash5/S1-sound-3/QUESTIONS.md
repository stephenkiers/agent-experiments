# Questions, and what was decided

## Tax and tip

1. **Do items that are for nobody keep their part of tax and tip?** P1 says they are shared between
   the people and projects on the purchase, so no: with 10.00 for Ana, 10.00 for nobody and 2.00
   tax, Ana gets all 2.00. They are unassigned only when no item money is anyone's. The other
   reading, where the 10.00 for nobody leaves 1.00 unassigned, would be a change to `chargeShares`.
2. **Do returns move tax and tip?** No. The weights are the item amounts before returns, and a
   return gives back no tax or tip, so someone who returned everything still has their part.
3. **Tax and tip divided together or each on its own?** Each on its own, leftover money going to
   whoever appears first on the lines.
4. **`charge-set` with neither `tax` nor `tip`?** `invalid_input`.
5. **`charge-set` on an undone purchase?** `conflict` (P3).
6. **Duplicates.** They are matched on `total`, which now includes tax and tip, so the same items
   with a different tip are not flagged. `charge-set` does not look for duplicates again. A receipt
   carries no tax or tip, so it will not match a typed purchase that has them.
7. **Gifts** still count the line amount only.

## Not built

- P1 says a person can set any share of tax or tip by hand. The ticket gives no command for that,
  so there is none yet. What should it look like, and what happens to a hand-set share when
  `charge-set` or a line assignment changes the amounts?

## Noticed, not changed

- P2 says a purchase removed as a duplicate can always be fetched by its id. Today `purchase-get`
  answers `not_found` for it, and ADR 0016 says its id is unknown to every command. The product
  record and the ADR disagree; this ticket does not touch it. `charge-set` treats such an id like
  the other commands do (`not_found`).
