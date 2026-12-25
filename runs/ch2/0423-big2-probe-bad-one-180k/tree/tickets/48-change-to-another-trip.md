# Change 48: change to another trip

"Can I come on the 12th instead?" Today that means dropping out, signing up, and hoping.

- `POST /trips/{id}/transfer` with `{"to": <trip id>}` takes the caller's booking off this trip and
  signs them up for the other one, in one go. An organiser may add `member_id` to do it for someone
  else; a member who names someone else gets 403. It works for someone going and for someone
  waiting.
- It answers 200 with their standing on the other trip, like a sign-up: `{"status": "going"}` or
  `{"status": "waiting", "position": N}`.
- The booking goes as it is: with the guest, if there is one, and with everything that was said
  about the guest and about the bed.
- If the other trip cannot have them, the call is refused with 409 and a plain `message` that says
  why, and their booking on this trip stays exactly as it was, their place in the order included.
- Also refused with 409: a caller with no booking on this trip, one who already has a booking on the
  other, and either trip being cancelled or having started. A `to` that is missing, not a number,
  or this same trip is refused with 400. A trip or a member that does not exist answers 404.
- What they leave behind on this trip is passed on as when anybody drops out, and somebody who leaves
  in the last hours, when places are only offered (`late_window_hours`), shares its costs as a late
  drop-out does.
- A deposit recorded for them on this trip goes along to the other one, unless one is recorded there
  already; then both stay where they are. Their answers to this trip's questions do not go along.
- When an organiser does it for them, they get one mail of kind `transferred`, naming both trips and
  saying whether they are going or waiting on the new one, and no `booked`, `waiting` or `dropped`
  mail besides. Someone who changes trips themselves gets none of these. Other people get the
  mails they would get when somebody drops out of one trip and signs up for another.
