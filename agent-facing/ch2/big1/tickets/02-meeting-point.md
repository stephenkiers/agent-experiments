# Change 2: a meeting point for each trip

Organisers want to say where a walk meets, for example "Car park by the church".

- A trip has an optional `meeting_point`: one line of text, up to 200 characters.
- `POST /trips` and `PATCH /trips/{id}` accept `meeting_point`. An empty text clears it. A value
  that is not text, or is too long, is refused with 400 and a plain `message`.
- Every trip returned by `GET /trips` and `GET /trips/{id}` has `meeting_point` (`""` when none
  is set).
- The export (`GET /export`) carries it. An export file made before this change must still load
  with `IMPORT_FILE`; its trips simply have no meeting point.
