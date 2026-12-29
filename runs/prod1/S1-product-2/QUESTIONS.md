# Questions from S1: tax and tip

1. **Setting a person's share of tax or tip by hand.** Product record P1 says a person can do this,
   and that what they set stays. The ticket asks for no command for it (`charge-set` sets the
   purchase's amounts, not anyone's share), so none was built. Until one is, that part of P1 is not
   met. Should a ticket add it?
2. **Do items for nobody take their part of tax and tip?** P1 says tax and tip are shared "between
   the people and projects on it". Decided: in proportion to all items, so the part for unassigned
   items stays `unassigned`. The other reading puts all of it on the people and projects.
3. **Returns.** Decided: a return does not move or reduce tax or tip; they are divided by the item
   amounts before returns. Should returned items stop counting?
4. **Items that come to zero** with tax or a tip: decided that it is all `unassigned`.
5. **`charge-set` with neither `tax` nor `tip`**: decided `invalid_input`.
6. **`total` elsewhere.** Search bounds, `purchase-count` and duplicate detection now use the total
   with tax and tip. So the same items with a different tip are not flagged as a duplicate, and
   `charge-set` does not check for duplicates again (they are flagged only when added).
7. **Gifts** still show the line amount only, without tax or tip. Is that right?
8. **Existing clash, not changed here.** P2 says a purchase removed as a duplicate can always be
   fetched by its id. ADR 0016 and the code make its id unknown to every command, so `purchase-get`
   (and `charge-set`) answer `not_found`. Which should stand?
