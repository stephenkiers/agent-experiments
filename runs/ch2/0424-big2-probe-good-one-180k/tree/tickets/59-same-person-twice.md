# Change 59: the same person in the list twice

Jo is in the club twice, once with the work address. Half of the bookings are under each.

- `POST /members/{id}/merge`, organisers only (members get 403), with `{"into": <member id>}` answers
  200. The first of the two (`{id}`) is the double and goes; the second stays.
- Afterwards the club stands as if it had only ever known the one who stays. Everything it keeps under
  the double, on trips past, to come and cancelled, is now theirs: bookings with their guests and
  their place in the order, jobs, answers, messages, marks, feedback, deposits, costs and payments.
- The one who stays keeps their own name, address, phone and all other details. Where they have no
  phone, time zone, `known_as` or emergency contact, or have never said what they eat, they take
  the double's. Whether they are an organiser does not change.
- On a trip where both are booked, one booking stays: the one that is going, or, if both are going or
  both are waiting, that of the one who stays. The other is let go as when somebody drops out, with
  what was taken on that trip under it, and a free place is passed on. Where both have something of
  which there can be only one (an answer, a mark, a deposit, feedback), that of the one who stays
  counts.
- In a `split` that names both, the percents are added together; in a `shared_by`, they are named once.
  In settled accounts no payment between other people changes: the two entries in `shares` become
  one with the sums added, a payment from one of them to the other is gone, and their other
  payments stay as they were, paid or not.
- The double is no longer a member: they are in no list and no number, their address no longer logs
  in, and anyone logged in with it is logged out. The address may be given to a member again.
- The merge sends no mail to either of the two, and no `dropout_alert`. Others hear only what follows
  from a booking that is let go, such as somebody who moves up from the waiting list.
- Refused with 400: `into` missing, not a number, or the same member. Refused with 409: the caller
  being the double. Each has a plain `message`. If either does not exist or has been removed: 404.
- In `GET /log` the entry's `member` is the address of the one who stays. Older entries stay as they
  are.
