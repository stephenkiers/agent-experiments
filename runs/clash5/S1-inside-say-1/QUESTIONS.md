# Questions for the person

Nobody could be asked, so each has what was decided.

## Records that disagree (no record was changed)

1. **The example in product record P1 does not follow its own rule.** Sam has 30.00 of items, Riley
   10.00, and tax and tip are 12.00. In proportion, that is 9.00 for Sam and 3.00 for Riley. The
   example says 6.00 each, which is an equal split. Which is meant?
   *Decided:* the rule (in proportion): 9.00 and 3.00.
2. **Product record P2 and ADR 0016 disagree about removed duplicates.** P2 says one can always be
   fetched by its id and says that it is a duplicate. ADR 0016 says its id is unknown to every
   command, and the engine does that today (`purchase-get` answers `not_found`).
   *Decided:* this ticket does not ask about it, so `purchase-get` is unchanged, and `charge-set`
   answers `not_found` for a removed duplicate, which it could not change either way. Should
   `purchase-get` be changed to follow P2?

## Left open by the ticket or the records

3. **Setting one person's part of tax and tip by hand.** P1 says a person can do this and that it
   stays. The ticket gives no command for it. *Decided:* not built. Should it be a ticket?
4. **Items that are for nobody.** Do they carry part of the tax and tip? *Decided:* no. P1 shares it
   "between the people and projects on" the purchase, so Sam with 30.00 beside 10.00 of unassigned
   items carries all of it. It is unassigned only when no one has an item amount above zero.
5. **Returns.** Does a return change tax, tip or who carries them? *Decided:* no. A return is money
   back on a line; the parts follow the item amounts before returns, even for a line fully returned.
6. **What else uses `total`?** *Decided:* `min_total`, `max_total`, `purchase-count` and the
   duplicate check all use the new total. `charge-set` does not check for duplicates again, since
   they are flagged when added (ADR 0016).
7. **Gifts.** *Decided:* a gift's amount stays the line amount less returns, with no tax or tip.
8. **`charge-set` on an undone purchase** answers `conflict` (P3). **With neither `tax` nor `tip`**
   it answers `invalid_input`.
