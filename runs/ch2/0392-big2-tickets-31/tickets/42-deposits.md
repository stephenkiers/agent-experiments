# Change 42: deposits

Huts want money up front, so we collect deposits. They must not be forgotten when we settle up.

- A trip has an optional `deposit` for each person, typed as for a cost amount and more than nothing,
  or null (the default). `POST /trips` and `PATCH /trips/{id}` accept it; a bad value is refused with
  400. Every trip returned by `GET /trips` and `GET /trips/{id}` shows it as `deposit_pence`, or
  null.
- `POST /trips/{id}/deposits`, organisers only (members get 403), with `{"member_id", "held_by"}`
  records that a member has paid their deposit to `held_by`, another member's id or their own.
  Answers 200 with `{"amount_pence": N}`: the trip's deposit, twice that for someone with a guest,
  or the `amount` given in the body instead. Recording again replaces what was recorded.
  `DELETE /trips/{id}/deposits/{member_id}` takes it away: 200, or 404 when there is none.
- Refused with 409: a member who is neither going nor waiting, no `amount` when the trip has no
  deposit, and any change once the accounts are settled. Refused with 400: a `member_id` or
  `held_by` that is missing or not a member, or a bad amount. Each has a plain `message`.
- `GET /trips/{id}/deposits`: an organiser gets `{"deposits": [{"member_id", "name", "due_pence",
  "paid_pence", "held_by"}]}`, everyone going in sign-up order, then anyone else with a deposit
  recorded, by member number. `due_pence` is the trip's deposit for each person on their booking (0
  when there is none, or for someone not going); `paid_pence` is what is recorded, or 0, and
  `held_by` null without it. A member who is going, or has one recorded, gets their own `{"due_pence",
  "paid_pence"}`; anyone else gets 403.
- In the settlement a deposit counts as money passed on: the payer's `paid_pence` goes up by it and
  the holder's goes down by it, below zero if need be. `total_pence` and the costs do not change. A
  deposit held by the payer themselves changes nothing.
- The record stays when someone stops going, so they get their money back when the trip is settled;
  they may see their own part of the settlement. Changing the trip's deposit changes no deposit
  already recorded.
- The export (`GET /export`) carries it all. An export made before this change must still load with
  `IMPORT_FILE`; it has no deposits.
