# Questions for the person

Nobody was there to answer while the tax and tip ticket was built. Each says what was decided.

## P1's example does not match its rule

`docs/product/0001` says tax and tip are shared in proportion to item amounts. Its example has Sam
with 30.00 of items, Riley with 10.00 and 12.00 of tax and tip, and gives 6.00 to each. In
proportion it is 9.00 for Sam and 3.00 for Riley; 6.00 each is an even split.

Decided: built the rule as worded (9.00 and 3.00). The record is unchanged. Which did you mean?

## Setting a person's part by hand

P1 also says a person can set any such share by hand, and what they set stays. The ticket asks for
no command that does that, so there is none yet. It needs a ticket that names the command and says
what happens to the other parts, and when the tax, tip or lines change afterwards.

## P2 does not match what the engine does (found, not changed)

P2 says a purchase removed as a duplicate can always be fetched by its id and says it is a
duplicate. ADR 0016 and the code make its id unknown, so `purchase-get` answers `not_found`. This
was so before this ticket, which leaves it alone; `charge-set` on such an id is `not_found` too.

## Choices the ticket and the records leave open

- Items for nobody carry their own part of tax and tip, which shows in `unassigned`. The other
  reading of P1 is that the people and projects on the purchase carry all of it.
- A return takes nothing off tax or tip, and does not change who carries them.
- Duplicates are now compared by the new `total`, so the same bill entered once with a tip and once
  without is not flagged. `charge-set` does not look for duplicates again.
- `min_total`, `max_total` and `purchase-count` use the new `total`.
- Gift amounts do not include tax or tip.
- `charge-set` with neither `tax` nor `tip` is `invalid_input`. On an undone purchase it is
  `conflict` (P3).
