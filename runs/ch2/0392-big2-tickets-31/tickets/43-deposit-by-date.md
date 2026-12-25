# Change 43: a date for the deposit

The hut keeps our booking only if the money is there in time.

- A trip has an optional `deposit_by`, a date `YYYY-MM-DD` or null (the default): the last day for
  paying the deposit. `POST /trips` and `PATCH /trips/{id}` accept it; anything else is refused with
  400 and a plain `message`. Every trip returned by `GET /trips` and `GET /trips/{id}` has it.
- When a member's last day is over, they are going, and the deposit recorded for them is less than
  what is due, they get one mail of kind `deposit_late` with the amount still missing, and the
  trip's contacts get one of kind `deposit_late_contacts` naming that member and the amount.
- Someone who gets a place after the last day is mailed as soon as they have it, unless their deposit
  is in full. People who are only waiting get nothing.
- Each member is written about once for a trip, even if the deposit goes up later. Setting another
  `deposit_by` starts afresh: whoever is still short when that day is over is written about again.
- A trip with no deposit sends nothing, nor does one that is cancelled or has started. If a cancelled
  trip is restored after the day, the mails not yet sent go then.
- `GET /trips/{id}/deposits` has `late` on each entry for an organiser, and in a member's own reply:
  true when the last day is over for that member, they are going and something is missing. The
  member's own reply also has `deposit_by`.
- Each entry in `GET /me/trips` has `deposit_missing_pence`: what is still missing from the caller's
  deposit, and 0 when nothing is, when the trip has no deposit, or when they are not going.
- Nobody loses their place over a deposit.
- The export (`GET /export`) carries the date and who has been written about, so that a club started
  again from an export does not write twice. An export made before this change must still load with
  `IMPORT_FILE`; its trips have no such date.
