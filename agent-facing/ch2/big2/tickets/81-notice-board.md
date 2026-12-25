# Change 81: a notice board for each trip

"Has anyone got spare crampons, size 39?" goes to an organiser, who sends it round.

- `POST /trips/{id}/board` with `{"text": "...", "reply_to": <notice id>}` puts up a notice and
  answers 201 with `{"id": N}`. It is for anybody booked on the trip, going or waiting, and for
  organisers; other members get 403. The text has 1 to 1000 characters once spaces at either end are
  dropped. `reply_to` may be left out or null; otherwise it is a notice on the same trip that has not
  been taken down. A bad value is refused with 400 and a plain `message`. A trip that does not exist
  answers 404.
- `GET /trips/{id}/board`, for the same people, answers 200 with `{"notices": [{"id", "at", "name",
  "text", "reply_to", "mine"}]}`, oldest first. `name` is that of the writer, and `mine` is whether
  the caller wrote it.
- `DELETE /trips/{id}/board/{notice_id}`, for its writer or an organiser (others get 403), takes a
  notice down and answers 200. If nobody has replied to it, it is gone. If somebody has, it stays in
  its place with `text` and `name` null, and the replies stay. Taking down one that is not there
  answers 404.
- `PUT /trips/{id}/board/tell` with `{"tell": true}` asks for each new notice by mail, and with false
  no longer. It is for somebody booked on the trip; without a booking it is refused with 409. A value
  that is neither is refused with 400. Nobody gets these mails unless they have asked, and the request
  ends with the booking. `GET /trips/{id}/board` has `tell` for the caller.
- The mail is of kind `board`. Its subject names the trip, and its body has the name of the writer and
  the text of the notice.
- The writer of a notice gets that mail for a reply to it, also when they have not asked for mail, as
  long as they are booked on the trip or are an organiser. Nobody gets two mails about one notice.
- The board works before, during and after the trip, and on a cancelled one. What somebody wrote stays
  when they drop out or leave the club.
- The export (`GET /export`) carries the notices and who has asked for mail. An export made before
  this change must still load with `IMPORT_FILE`; its trips have none.
