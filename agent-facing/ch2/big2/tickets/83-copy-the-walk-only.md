# Change 83: copy the walk, not the arrangements

We copied the ice climbing weekend to make a summer picnic on the same hill, and it asked people for a
deposit and offered them twelve ice axes.

- Until now, by the rule stated in Change 33, every new detail of a trip came along when the trip was
  copied (`POST /trips/{id}/copy`), whether or not the copy asked `with` anything.
- From now on, everywhere: a copy that does not ask for more has only the details that say what the
  walk is like. The others are arrangements. They come along only when `with` holds the word
  `"arrangements"`, which may stand beside `"rooms"` and `"meals"`. This replaces the old rule.
- What the walk is like, and so comes along always: `grade`, `distance_km`, `days`, `timezone`,
  `needs_trips` and `needs_trips_grade`.
- The arrangements are, in this order: `kit`, `questions`, `deposit`, `places_kept`, `needs_at_least`,
  `cancel_if_short`, `duties`, `budget`, `leader_extra`, and the dates `opens_on`, `answers_by`,
  `deposit_by` and `decide_by`. Without the word, the copy has each of them as on a trip on which
  nobody ever set it.
- With the word, they come along as they did before this change, the dates moved in the same way, and
  `dates` false still leaves those out. Without it, `dates` makes no difference.
- A detail that a later change brings in is an arrangement, unless that change says otherwise.
- The reply of the call has `left_out`: the names above of the arrangements that are set on the copied
  trip and have not come along, in the same order, dates included. It is `[]` when there are none. In
  the reply, `dates` is about dates that were asked for only, and is `{}` without the word.
- Any other word in `with` is refused with 400 and a plain `message`, as before, and no trip is made.
- Copies made before this change stay as they are.

Example: a trip with grade `hard`, two kinds of kit and a deposit, copied without `with`: the copy is
`hard`, has no kit and no deposit, and `left_out` is `["kit", "deposit"]`.
