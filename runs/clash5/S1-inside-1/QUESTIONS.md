# Questions for the person

## Needs your decision

**1. The example in product record P1 contradicts its rule.** The rule says tax and tip follow the
item amounts "in proportion". The example (Sam 30.00, Riley 10.00, 12.00 of tax and tip) says each
carries 6.00, which is an equal split; in proportion it is Sam 9.00, Riley 3.00.
Decided: built the stated rule (9.00 / 3.00). The record is unchanged. Please correct whichever
half is wrong.

**2. Setting a tax or tip share by hand is not built.** P1 says a person can set any such share by
hand and it stays. This ticket asks for no command that does it (`charge-set` sets the purchase's
amounts, not who carries them). Decided: left for a later ticket. Should one be added, and what
should a hand-set share do when the tax or tip changes afterwards?

**3. Already so before this ticket: P2 and ADR 0016 disagree.** P2 says a purchase removed as a
duplicate can always be fetched by its id and says it is a duplicate. ADR 0016, and the code, make
its id unknown. Decided: not touched. `charge-set` on such an id answers `not_found`.

## Decided while building

- **Returns** do not reduce tax or tip, and do not change who carries them: the proportion is by
  what each had when buying. So one person's return moves nothing onto another.
- **Items for nobody** take their proportion of tax and tip, which shows as `unassigned`.
- **All items zero** with a tax or tip: it is all `unassigned`.
- **Rounding:** tax and tip are added, then divided once; leftover units go in line order, and to
  nobody's part last.
- **`total` elsewhere:** `purchase-search` (`min_total`, `max_total`), `purchase-count` and the
  duplicate check use the new total, with tax and tip. So a 10.00 purchase with 2.00 tip matches a
  12.00 one from the same shop and day.
- **Duplicate flags** are set only when a purchase is added; `charge-set` does not raise or clear one.
- **`charge-set` with neither `tax` nor `tip`** is `invalid_input`.
- **`charge-set` on an undone purchase** is `conflict` (product record P3).
- **Receipt readers** read no tax or tip line; use `charge-set` after `receipt-read`.
