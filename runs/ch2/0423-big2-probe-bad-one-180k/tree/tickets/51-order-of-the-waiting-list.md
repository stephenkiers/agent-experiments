# Change 51: put the waiting list in another order

Sometimes the person who has missed out three times running should be first.

- `PUT /trips/{id}/waiting`, organisers only (members get 403), with `{"member_ids": [...]}` puts the
  waiting list in that order and answers 200.
- The list must name everyone who is waiting, each once, and nobody else. If it does not, the list
  has probably changed in the meantime: 409 and a plain `message`, and the order stays. A body that
  is not a list of whole numbers is refused with 400. A trip that is cancelled or has started is
  refused with 409; one that does not exist answers 404.
- From then on that is the order in every way: the positions people see, and who comes first when a
  place comes free. Somebody who signs up later goes to the end as usual.
- Nobody is mailed merely because the order changed.
- A place that is being held for someone (mail `claim`) stays held for them until it runs out, even
  if they are no longer first; if they do not take it, the new order decides who is asked next, and
  nobody is asked a second time for that same place.
- `GET /trips/{id}/waiting`, organisers only, answers 200 with `{"waiting": [{"member_id", "name",
  "guest_name", "since", "offered"}]}`, in order. `since` is the time they joined the waiting list,
  which a new order does not change; `offered` is true when there is a place they could accept at
  this moment.
- Someone who leaves the waiting list and comes back has a new `since`. Someone waiting when a trip is
  cancelled has the same `since`, and the same place in the order, when it is restored.
- The export (`GET /export`) carries `since`. An export made before this change must still load with
  `IMPORT_FILE`; for the people waiting in it, `since` is null.
