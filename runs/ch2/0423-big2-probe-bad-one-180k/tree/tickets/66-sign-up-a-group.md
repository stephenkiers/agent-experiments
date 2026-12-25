# Change 66: sign up a whole group

The Thursday group comes as eight, and somebody types eight sign-ups.

- `POST /trips/{id}/signups`, organisers only (members get 403), with `{"people": [...]}` signs up
  from 1 to 30 members in one go. Each entry has `member_id` and may have `guest_name`, `guest_diet`,
  `guest_allergies` and `bed`, as in a sign-up. The caller may be one of them.
- They are dealt with in the order of the list, each as if an organiser had signed up that one person:
  with a place while there are any, waiting after that, and refused for whatever would refuse it.
- It answers 200 with `{"results": [...]}`, one for each entry in the same order:
  `{"member_id", "status"}` with `status` `going`, `waiting` (then also `position`, as it is when all
  have been dealt with) or `refused` (then also `message`, saying why). One who is refused does not
  stop the others.
- Somebody who already has a booking keeps it exactly as it is, whatever the entry says about a guest
  or a bed, and `status` is where they stand.
- With `"all_or_none": true` (false is the default), the call is refused with 409 if anybody in the
  list who has no booking yet would have to wait or would be refused. Then nobody is signed up, nobody
  is mailed, and the `message` names the first person in the list who stands in the way.
- With `"together": true` (false is the default), those in the list who are booked afterwards, going
  or waiting, stay together in the trip's rooms, as when an organiser asks for it. With fewer than two
  of them it means nothing.
- Refused with 400, and nothing is done: a list that is empty, too long or not a list, the same member
  twice, somebody who is not a member, and any value that a sign-up would refuse as bad. Refused with
  409: a trip that is cancelled or has started. A trip that does not exist answers 404. Each has a
  plain `message`.
- Everyone newly signed up, the caller excepted, gets the mail they would get if an organiser had
  signed them up alone. Those who had a booking and those who are refused get none.
- `GET /log` gains one entry for each member newly signed up and none for the others, and no further
  entry for the call as a whole.
