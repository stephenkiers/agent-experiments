# Change 70: the dates come along when a trip is copied

We copy the hut weekend every year, and every year somebody forgets to fill in the deposit day again.

- Until now, by the rule stated in Change 33, a detail of a trip that is itself a date was left out
  when the trip was copied (`POST /trips/{id}/copy`), and the copy started with none set.
- From now on, everywhere: a detail that is a date and is set with `POST /trips` or
  `PATCH /trips/{id}` comes along too, moved by as many days as the copy is from the trip that is
  copied. The days are counted from the one start date to the other, both in the club's time zone.
  This replaces that part of the old rule.
- The club sees it with the day booking opens (`opens_on`), the last day for answers (`answers_by`),
  the last day for the deposit (`deposit_by`) and the day it is decided whether there are enough
  people (`decide_by`), and will see it with any such date a later change brings in.
- A copy may start before the trip it is copied from. The dates are then moved back in the same way.
- A date that would already be over in the club's time zone when the copy is made is not taken over:
  the copy has none, so that nobody is mailed and nothing is cancelled the moment it is made. A date
  that is today is taken over.
- `POST /trips/{id}/copy` accepts `dates`, true (the default) or false. False leaves all these dates
  out, as before this change. Anything else is refused with 400 and a plain `message`, and no trip is
  made.
- The reply of the call has `dates` beside `id`: for each of these details that the copied trip has
  set, the date on the copy, or null where it was not taken over, such as
  `{"deposit_by": "2028-04-20", "decide_by": null}`. With none set it is `{}`.
- Copies made before this change stay as they are.

Example: a trip on Saturday 1 May 2027 with `deposit_by` 2027-04-10, copied to Saturday 29 April 2028,
which is 364 days later, gives `deposit_by` 2028-04-08.
