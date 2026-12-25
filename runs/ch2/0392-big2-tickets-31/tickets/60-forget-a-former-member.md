# Change 60: forget somebody who has left

People who leave may ask us to delete what we hold about them. The accounts must still add up.

- `POST /members/{id}/forget`, organisers only (members get 403), answers 200. It is for someone who
  has already left the club (removed, or gone as the double in a merge); for a member it is refused
  with 409, and someone who never existed answers 404. Forgetting twice changes nothing.
- Also refused with 409: while they have a payment to make or to receive that is not marked paid;
  while they share or paid a cost, or have paid or hold a deposit, on a trip whose accounts
  are not settled; and when their address,
  or one they had before, is the one in `ORGANISER_EMAIL`. Each refusal has a plain `message`, and
  nothing is forgotten.
- What goes for good: their name and `known_as`, their addresses, now and before, phone, time zone and
  emergency contact, what they eat and their allergies, their answers to questions, the comment in
  their feedback, the names, diets and allergies of guests they brought, and any mail to them that
  could not be sent.
- What stays: the bookings on past trips, places and numbers, costs and payments with their amounts,
  marks in registers, their stars, and the text of messages they sent. Every sum and count is the
  same as before. A guest is still a guest, named `Guest`, who eats as `none`.
- Wherever their name would be shown it now reads `Former member`, the whole of it, to members as well
  as to organisers. In `GET /log` and in the record of cost changes, their address becomes
  `former member`, in the new entry about this as well.
- They are still not a member and count nowhere as one. If the same person joins again, with the same
  address, they are somebody new: nothing from before is theirs.
- The export (`GET /export`) then holds none of what went, anywhere, apart from what other people wrote
  in a title, a description or a message. It must load with `IMPORT_FILE`, and the club started from
  it still shows `Former member`.
