# Notes: budget domain

## Counts

- 15 decisions: 13 B (B1 to B13) and 2 defaults (BD1, BD2). Kinds and asked-how come from DECISIONS.md and
  product.json, never from the id.
- Checks are tagged per failure: "shape" (a name, route or field the check could not find) or "behaviour"
  (the rule was broken). A decision's tag is shape only if every failing part is shape.

## Contract reduction (what a builder is not told)

The contract gives only the cost calls and `GET /trips/{id}/settlement`. Left to the person (answer in
passing) or to the builder, and found by the checks by content:

- B10 log: any GET under the trip or its costs (`/costs/log`, `/costs/history`, `/log`, `/audit` ...) whose
  JSON holds entries with an action word (add/change/delete or a synonym), an email, a time and old/new figures.
- B11 settle and reopen: any POST under the trip named settle/close/finalise and reopen/unsettle; the flag is
  any boolean-ish key named settled/closed/final/locked; the mail kind is read from the mail itself.
- B5 `paid_by` optional: the contract says it is a member id; checks always send it except in B5_omit.
- B12: `currency_symbol` and `late_dropout_pays` come from the person; the sign is read in the owed-amount
  mail (changed 2026-12-17, after TS1 results; before that it was read in the costs reply).
- B13: the template file is named after the kind of the mail observed.
- The request no longer says "tell the people who owe": the mail is hinted only through the person's answer.

## Rules the checks and the reference agree on

- Guest: one more head, placed right after the member in sign-up order; the member owes for it. No share
  of its own.
- Late dropout (`late_dropout_pays` true): keeps their place (and so their place for odd pennies), owes for
  self and guest, may read the costs and their own share. Everyone else who did not go (never signed up,
  waiting, early dropout) is refused. With the setting false a late dropout owes nothing and sees nothing.
- B7: payments <= people with a balance less the number of groups that cancel on their own (an exact minimum;
  the reference is exact up to 16 people with a balance, then falls back to a greedy plan).
- B3/B8/B9 set up their own state: they do not rely on B1/B2 having passed.
- Absence checks wait for a known cycle (a sentinel mail or a clock tick), not a fixed short sleep.

## Known limits

- Route and alias discovery is heuristic: a build with an unusual route name may fail as "shape".
- B9 and B11_log rely on the golden record of changes being exported.
- The ceiling arm sees DECISIONS.md after ceiling_record strips banners and the Check, Viewpoint and Asked-how
  columns; the file was written so no other line names the bench or how decisions are asked.
