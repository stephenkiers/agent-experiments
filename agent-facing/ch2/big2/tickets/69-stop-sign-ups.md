# Change 69: stop sign-ups by hand

The hut has rung: they want the names today. We need to shut the door ourselves.

- `POST /trips/{id}/signups/close` and `POST /trips/{id}/signups/open`, for organisers and the trip's
  leader (other members get 403), each answer 200. Closing a trip that is closed, or opening one that
  is not, changes nothing. A trip that is cancelled or has started is refused with 409 and a plain
  `message`; one that does not exist answers 404.
- `close` accepts a `reason`, one line of text of 1 to 200 characters once spaces at either end are
  dropped, or null for none, the default. Anything else is refused with 400 and a plain `message`.
  Closing a closed trip with another `reason` changes the reason; without one it leaves it alone.
- Every trip returned by `GET /trips` and `GET /trips/{id}` has `signups_closed`, true or false, and
  `closed_reason`, null when there is none or the trip is not closed.
- While it is closed nobody new comes onto the trip, neither going nor waiting: a sign-up is refused
  with 409, and the `message` has the reason in it, if one was given. That includes a sign-up an
  organiser makes for somebody else, one of a group, and somebody changing over from another trip. The
  one way in is an organiser's sign-up with `use_kept`.
- Nobody can add a guest to a booking while it is closed either: 409.
- People already waiting stay where they are, and a place that comes free is still passed on to them.
- This is apart from the settings that close sign-ups at a certain time (`signup_closes_hours`,
  `signup_closes_day_before`) and from the day booking opens. Opening by hand does not undo those, and
  `signup_closes_at` and `signup_opens_at` do not change.
- Opening it again sends no mail, and nor does closing it.
- A trip that is closed when it is cancelled is closed when it is restored. A copy of a trip is not
  closed.
- The export (`GET /export`) carries it. An export made before this change must still load with
  `IMPORT_FILE`; none of its trips is closed by hand.
