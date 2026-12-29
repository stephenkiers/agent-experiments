# Open questions

## Clashes between records, for you to decide

1. **Product record 0001 disagrees with itself.** The rule says tax and tip follow the item amounts.
   The example (Sam 30.00, Riley 10.00, tax and tip 12.00) says each carries 6.00, which is an even
   split. In proportion it is Sam 9.00 and Riley 3.00.
   *Built:* in proportion, as the rule and the record's title say. Is the example the mistake?
2. **Product record 0002 disagrees with ADR 0016.** 0002 says a purchase removed as a duplicate can
   always be fetched by its id and says it is a duplicate. ADR 0016 says its id is unknown to every
   command, and the engine does that today (`purchase-get` answers `not_found`).
   *Built:* nothing changed, as this is outside the ticket. `charge-set` on such a purchase is
   `not_found`, like other changes. Should `purchase-get` follow product record 0002?
3. **Product record 0003 and ADR 0020 may disagree.** 0003 refuses any change to an undone purchase.
   ADR 0020 lets its returns still be undone and redone.
   *Built:* nothing changed there; `charge-set` on an undone purchase is `conflict`, which both allow.

## Not built

4. **Setting a person's share of tax and tip by hand** (product record 0001: "A person can set any
   such share by hand afterwards, and what they set stays"). The ticket gives no command for it, and
   the command contract is fixed by tickets. Should a later ticket add one? It needs a shape, and an
   answer for what happens to hand-set shares when tax, tip or the lines change afterwards.

## Decided where the ticket left it open

5. **Returns.** They do not change who carries tax and tip, or how much (ADR 0023). So someone who
   returned all their items still carries their part. Should a return take some of it off?
6. **Items adding up to 0.00** with tax or tip: it is unassigned.
7. **Rounding.** Tax plus tip is divided once per purchase, not each on its own.
8. **`charge-set` with neither `tax` nor `tip`** is `invalid_input`.
9. **Total.** Search bounds, counts and the duplicate check use the total with tax and tip. So the
   same items with another tip are not flagged, and `charge-set` does not flag or unflag anything.
10. **Gifts** stay at the line amount less returns, without tax or tip.
11. **Receipts.** The two layouts have no tax or tip; `charge-set` adds them afterwards.
12. **Leftover units** of tax and tip are placed when reading and not stored, as for returns
    (ADR 0015), although ADR 0006 asks for reasons to be stored.
