# Change 64: a budget for a trip

We tell people "about sixty pounds" and find out in June that it was ninety.

- A trip has an optional `budget`: what it should cost each person, typed as for a cost amount and
  more than nothing, or null (the default). `POST /trips` and `PATCH /trips/{id}` accept it; anything
  else is refused with 400 and a plain `message`. Every trip returned by `GET /trips` and
  `GET /trips/{id}` shows it as `budget_pence`, or null.
- `GET /trips/{id}/costs` has `budget`: null when the trip has none, otherwise `{"per_person_pence",
  "people", "allowed_pence", "left_pence"}`. `people` is how many people are going, guests included;
  `allowed_pence` is the budget for all of them; `left_pence` is that less every cost of the trip,
  however it is shared, and is below zero when more has been spent. With `category`, it still covers
  every cost.
- A trip is over its budget when its costs come to more than is allowed. Exactly as much is not over.
  When nobody is going, nothing is allowed.
- When a trip goes over its budget, the trip's contacts get a mail of kind `over_budget`. Its subject
  names the trip, and its body has the lines `Spent: ` and `Planned: `, each followed by the amount
  written as in other mails, such as `Spent: £250.50` and `Planned: £240.00`.
- It does not matter what brought it about: a new cost, a dearer one, somebody dropping out, a guest
  who stays behind, a smaller budget. It is sent as soon as it happens, once, and again only if the
  trip has been within its budget in between.
- A trip that is cancelled, that has no budget or whose accounts are settled sends none. A trip that
  has started does. If a cancelled trip is over its budget when it is restored, the mail goes then,
  unless it was sent before and the trip has been over ever since.
- Each trip in `GET /accounts` has `over_pence`: how much its costs are over what was allowed, 0 when
  they are not, null when it has no budget.
- Nobody is stopped from recording a cost because of a budget.
- The export (`GET /export`) carries the budget and whether the mail has gone. An export made before
  this change must still load with `IMPORT_FILE`; its trips have no budget.

Example: a budget of 60.00 with three people going and a guest allows 24000 pence. If one of them
drops out early and the costs stay at 20000, it allows 18000, `left_pence` is -2000 and the mail goes.
