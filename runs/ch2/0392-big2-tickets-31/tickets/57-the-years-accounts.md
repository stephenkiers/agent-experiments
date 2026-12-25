# Change 57: the year's accounts

The treasurer adds up every trip by hand each January.

- `GET /accounts?year=2027`, organisers only (members get 403), answers 200 with `year`, `trips`,
  `total_pence`, `category_totals_pence`, `unpaid_pence` and `members`. Without `year` it is the
  present year in the club's time zone. Anything that is not four figures is refused with 400 and a
  plain `message`.
- `trips` lists every trip that has at least one cost and whose date, in the club's time zone whoever
  asks, is in that year, earliest first. A cancelled trip is listed too if it has costs. Each has:
  - `id`, `title`, `date` and `cancelled`;
  - `total_pence` and `category_totals_pence`, as on the trip's own costs;
  - `people`: how many people are going, guests included;
  - `per_person_pence`: the total divided by `people`, or null when there are none;
  - `settled`, true or false, and `unpaid_pence`: the payments of the settled accounts not marked
    paid, added up, or null when the accounts are not settled.
- The three totals beside `trips` are those of the trips listed, added up; a trip that is not settled
  adds nothing to `unpaid_pence`. A category with no cost is left out.
- `members` is who still has to pay or be paid on those trips: `[{"member_id", "name", "to_pay_pence",
  "to_get_pence"}]`, by member number, only those with an amount in one of the two. The two are not
  set off against each other. A member who has left the club is there as well.
- `GET /me/accounts`, any member, answers 200 with `{"pays": [...], "gets": [...]}`: the caller's own
  payments not marked paid, on settled trips of every year, by trip start, earliest first. Each has
  `trip_id`, `title`, `amount_pence`, `pay_by` (null when none) and `to_name` in `pays` or
  `from_name` in `gets`.
- A payment marked paid disappears from all of these at once, and reopening a trip's costs takes that
  trip's payments out until it is settled again.
- Nothing new is kept, so the export stays as it is.
