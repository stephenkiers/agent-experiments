# Questions and decisions

## T6: gifts, by year

**Open duplicate cases.** The ticket excludes lines of a purchase that was *removed* as a duplicate.
A purchase that is still an open duplicate case (not yet resolved either way) is stored, so its
gift lines are counted. This matches `totals` and `purchase-count`, which also count open cases.
Decided: count them. If open cases should be left out too, the change is one filter in `giftRows`.

**Occasion.** An absent or `null` occasion is stored as `null`. A string that is empty or only spaces
is `invalid_input`, as for names elsewhere in the engine.

**Gift amount with returns.** The amount is the line amount less all returns on that line. A gift
fully returned still counts as a gift, at `"0.00"`, so `count` includes it.

**Gift and ownership are independent.** Marking a line as a gift does not change who the line is
for, its shares, or its rule reason. A split line can also be a gift; its gift amount is the whole
line amount less returns, not per share.

**Storage.** Two columns on `purchase_lines`, `gift_person_id` and `gift_occasion`, added by
`migrate` with `ADD COLUMN IF NOT EXISTS`. Marking again overwrites them.

**Ordering.** Ties in `gift-year` people order use the order the people were added, as the ticket says.
Gifts within a person use purchase date, then line order.
