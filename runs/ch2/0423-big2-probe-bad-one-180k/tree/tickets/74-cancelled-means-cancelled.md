# Change 74: a cancelled trip gives everything back

The October trip was cancelled, the helmets were wanted elsewhere, and on paper seven people still had
them.

- Until now, by the rule stated in Change 36, cancelling a trip was not like people leaving it:
  whatever they had taken on it stayed theirs, and a restored trip had it all back.
- From now on, everywhere: when a trip is cancelled, the kit people have taken, their lifts and their
  duties are free again at once. This replaces the old rule, and what Change 39 says about cancelling.
  A cancelled trip then has all its kit free, no cars, and nobody down for any duty. Its lists of kit
  and of duties stay.
- It makes no difference how the trip came to be cancelled: by an organiser, with the rest of its
  series, or because too few people were going.
- When the trip is restored, people have their bookings back but none of these things. Whoever wants a
  helmet, a seat or a duty takes it again, and a driver offers their car again.
- Nobody gets a mail about each thing. Instead the `cancelled` mail of somebody who had any of them
  has a further line, `No longer yours: ` and what it was, separated by commas: kit in the order of
  the trip's list, each as its name and how many, then `your car` or `a seat in a car`, then duties in
  the trip's order, such as `No longer yours: helmet 2, a seat in a car, washing up`. For somebody who
  had none, the mail reads as before.
- When such a trip is restored, the `reopened` mail of the same people, if they are still booked, has
  the line `Please take your kit, lift and duties again.` For everybody else it reads as before.
- A trip that was cancelled before this change keeps what people had on it, and has it back if it is
  restored. If it is then cancelled once more, the new rule holds.
- The export (`GET /export`) carries what is needed for this, so that a club started again from an
  export sends the same `reopened` mails. An export made before this change must still load with
  `IMPORT_FILE`.
