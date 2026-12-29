# Questions for the person

## Records that disagree

1. **P1's rule and its example.** The rule says tax and tip are shared in proportion to item
   amounts. The example (Sam 30.00, Riley 10.00, charges 12.00) says 6.00 each, which is an even
   split; in proportion it is 9.00 and 3.00.
   *Built:* in proportion, as the title and the rule say. Should the example read 9.00 and 3.00?

2. **P2 and ADR 0016.** P2 says a purchase removed as a duplicate can always be fetched by its id
   and says it is a duplicate. ADR 0016 says its id is unknown to every command but
   `duplicate-resolve`. The engine follows ADR 0016: `purchase-get` answers `not_found`.
   *Built:* nothing changed, as this ticket does not touch fetching. `charge-set` answers
   `not_found` for a removed purchase. Should `purchase-get` follow P2?

3. **P3 and ADR 0020.** P3 says a change to an undone purchase is refused. ADR 0020 says its
   returns can still be undone and redone.
   *Built:* `charge-set` on an undone purchase is a `conflict`, which both allow. Return undo and
   redo are unchanged.

## Not built

4. **Setting a share of tax and tip by hand.** P1 says a person can, and that it stays. The ticket
   gives no command or output for it, so there is none yet. What should the command look like, and
   what should happen to hand-set shares when `charge-set` changes the amounts?

## Left open by the ticket

5. **Returns.** Are tax and tip still shared by what was bought after items are returned?
   *Decided:* yes. A return takes off item money only; tax and tip and their parts stay.
6. **Items that add up to zero** but carry tax or tip. *Decided:* all of it is unassigned.
7. **Leftover cents.** *Decided:* tax and tip are divided as one sum; leftover units go in the
   order people, projects and unassigned items first appear on the lines.
8. **What else uses the total?** *Decided:* duplicate detection, `min_total`/`max_total` and
   `purchase-count` use the new total with tax and tip. So the same items with a different tip are
   no longer flagged as a duplicate. `charge-set` does not flag or unflag anything.
9. **`charge-set` with neither `tax` nor `tip`.** *Decided:* `invalid_input`.
10. **Receipts.** Neither layout has a tax or tip row, so receipts add none; use `charge-set`.
