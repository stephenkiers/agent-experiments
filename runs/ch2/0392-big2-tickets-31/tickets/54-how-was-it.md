# Change 54: how was it?

- `PUT /trips/{id}/feedback` with `{"stars": 4, "comment": "..."}` answers 200. `stars` is a whole
  number from 1 to 5; `comment` is text of up to 1000 characters and may be left out. A bad value is
  refused with 400. Sending it again replaces both.
- It is for members who are going on the trip and are not marked absent. Anyone else gets 403. It is
  refused with 409 on a cancelled trip, before the trip starts, and once the
  fourteenth day after the trip's date is over. Each has a plain `message`. A trip that does not
  exist answers 404.
- `GET /trips/{id}/feedback` answers 200 with `count`, `average` and more, depending on who asks:
  - an organiser also gets `entries`: `[{"member_id", "name", "stars", "comment", "at"}]`, oldest
    first, `comment` being `""` when there is none; one replaced later has its new time and place;
  - the trip's leader, when not an organiser, gets `entries` with only `stars` and `comment`, most
    stars first and then in alphabetical order of the comment, so that nobody can tell who wrote
    what;
  - another member who may send feedback gets no `entries`.
  Everyone who may send feedback also gets `mine`: `{"stars", "comment"}` or null. Anyone else gets 403.
- `average` has one figure after the point, an exact half going up (4.25 is 4.3), or is null when
  nobody has answered. For those who are not organisers it is null while `count` is below 3, and a
  leader then gets `entries` as an empty list.
- When somebody gives 1 or 2 stars, and had not given 1 or 2 just before, the trip's contacts get a
  mail of kind `low_stars` with the trip, a line `Stars: N` and the comment. It does not say who.
- If someone is marked absent afterwards, what they sent no longer counts or shows anywhere; it is
  back if the mark is put right.
- Each entry in `GET /me/history` has `stars`: what the caller gave that trip, or null.
- The export (`GET /export`) carries it all. An export made before this change must still load with
  `IMPORT_FILE`; it has no feedback.
