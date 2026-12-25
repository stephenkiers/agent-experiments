# Change 63: my guest is not coming after all

A member can add a guest but not take one off again. Today they drop out, sign up afresh, and find
themselves at the end of the waiting list.

- `POST /trips/{id}/guest/remove` with `{}` takes the caller's guest off their booking. It answers 200
  with their standing, like a sign-up: `{"status": "going"}` or
  `{"status": "waiting", "position": N}`. An organiser may add `member_id` to do it for someone else;
  a member who names someone else gets 403.
- It works for somebody going and for somebody waiting. The member keeps their place, and their
  position in the order, whether going or waiting. From that moment theirs is a booking for one.
- Refused with 409, with a plain `message`: a member who has no booking on the trip, a booking without
  a guest, and a trip that is cancelled or has started. A trip or member that does not exist answers
  404. It works after sign-ups have closed.
- The place the guest had is passed on like any other place that comes free, in the last hours before
  the trip too.
- For somebody waiting it can mean that a free place is now big enough. It then goes to them, if they
  are the first it fits, just as if they had been waiting alone all along, and the reply says so.
- The trip's costs are shared from then on as if the guest had never been coming, however late it is.
  A cost for a bed that has already been charged, and a deposit that has already been recorded, stay
  as they are until an organiser changes them.
- When an organiser does it for somebody, that member gets one mail of kind `guest_off` naming the
  guest and the trip. Nobody gets that mail for their own guest. The trip's contacts are told nothing.
- Someone who takes a guest off can bring another later, by signing up again with a `guest_name`, if
  there is a place. Nothing that was said about the first guest is true of the second.
- After a cancelled trip is restored, a guest who had been taken off is not back.
