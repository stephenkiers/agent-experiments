# Change 10: the shopping receipt goes into the costs

Whoever does the shopping types the total twice: once when marking the shopping done, once as a
cost.

- `POST /trips/{id}/shopping/done` (an organiser, or a member who is the shopper of one of the
  trip's meals) accepts `amount`, typed as for a cost. With it, a cost is recorded with the
  description `Shopping`, paid by the caller, and the reply is `{"cost_id": N}`. Without it the
  call does what it does today and records no cost.
- Marking the shopping done again with an amount changes the amount of that same cost (same
  `cost_id`); no second shopping cost appears. If that cost has been deleted, a new one is made.
- An amount that is not valid is refused with 400, and settled accounts with 409, each with a
  plain `message`; the shopping is then not marked done either.
- The cost shows in `GET /trips/{id}/costs`, in the record of cost changes and in the settlement
  like any other cost.
