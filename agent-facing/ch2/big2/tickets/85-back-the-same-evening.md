# Change 85: a day to change your mind

Cy dropped out at noon, found a sitter by six, signed up again, and had lost both helmet and lift.

- Until now, by the rule stated in Change 36, whatever somebody had taken on a trip was free again the
  moment they stopped going.
- From now on, everywhere: when somebody who was going drops out, or an organiser drops them out,
  their kit, their seat in a car, the car they drive and their duties are kept for them until 24 hours
  later, or until 24 hours before the trip starts if that comes first. Only then are they free. This
  replaces the old rule. If they drop out within the last 24 hours, there is nothing to wait for.
- If they are going on the trip again before that time, whichever way they got there, they have it all
  as before, less whatever is too much for the booking they now have. If they are only waiting when
  the time comes, it is free then.
- What is kept counts as taken: it is not in `free` for kit, cars or duties, and nobody else can have
  it. In a car that is kept, the riders keep their seats and may get out, but nobody new can get in:
  409 and a plain `message`.
- Each entry in `taken_by` and `done_by`, each rider and each car has `kept_until`: the time (UTC,
  written like other times) until which it is kept, or null for everything that belongs to somebody
  who is going. In these lists, those for whom something is kept come last.
- The mails `car_rider` and `car_gone` that such a drop-out causes are sent when the time is over, and
  not at all if the person is back by then.
- An organiser who needs the things sooner sends `POST /trips/{id}/kept/release` with
  `{"member_id": N}`: they are free at once, the mails go, and it answers 200. Members get 403, and
  somebody for whom nothing is kept is refused with 409 and a plain `message`.
- On the trip sheet, what is kept is not counted under kit and nobody is named for a duty they would
  only have back.
- Somebody who leaves the trip in any other way than by dropping out keeps nothing, and nor does
  somebody who leaves the club or whose trip is cancelled while things are kept for them: it is free
  at once.
- The export (`GET /export`) carries what is kept and until when. An export made before this change
  must still load with `IMPORT_FILE`; nothing in it is kept.
