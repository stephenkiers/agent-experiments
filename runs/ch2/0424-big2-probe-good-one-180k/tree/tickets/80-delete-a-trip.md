# Change 80: delete a trip made by mistake

Somebody typed 2072. Cancelling it leaves it in the list for good, crossed out.

- `DELETE /trips/{id}`, organisers only (members get 403), takes a trip away for good and answers 200.
  A trip that does not exist, or has been deleted already, answers 404.
- Refused with 409 and a plain `message` that says which it is:
  - somebody is going or waiting on it and it is not cancelled;
  - it has a cost, or a deposit recorded, or its accounts are settled;
  - it has started and is not cancelled.
- A cancelled trip can be deleted with the bookings it had. They are gone with it, and so is
  everything else that people did or wrote on it.
- Nobody is mailed, whether they were booked, had asked to be told when it opens, or had a place on
  offer there.
- From then on the trip is in no list and no count, and every call to `/trips/{id}` or to anything
  under it answers 404.
- Its number is never given to another trip, not even in a club that is started again from an export
  made afterwards.
- `GET /trips/deleted`, organisers only (members get 403), answers 200 with `{"trips": [{"id",
  "title", "starts_at", "deleted_at", "deleted_by"}]}`, the last one deleted first. `deleted_by` is
  the name of the organiser who did it. That is all that is kept of it.
- There is no way to bring it back.
- `GET /log` has an entry for the deletion, with the number the trip had.
- The export (`GET /export`) has the deleted trips as in that list and nothing else about them, apart
  from the log. An export made before this change must still load with `IMPORT_FILE`; it has none.
