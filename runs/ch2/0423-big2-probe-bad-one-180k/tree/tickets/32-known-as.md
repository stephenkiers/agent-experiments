# Change 32: the name people actually use

Nobody in the club knows who "Margaret Hughes" is. She has been Peggy for sixty years.

- A member may have a `known_as`: one word of up to 30 characters, or null for none, which is the
  default. Spaces at either end are dropped and an empty text means none. Anything else (a space in
  the middle, too long, not text) is refused with 400 and a plain `message`.
- `PATCH /me` accepts any of `timezone` and `known_as`; with neither it is refused with 400, as
  today. Organisers set it for someone with `POST /members` and `PATCH /members/{id}`.
- A `known_as` takes the place of the first word of the member's name. "Margaret Hughes" known as
  "Peggy" is "Peggy Hughes" in full and "Peggy H." in short form. A name of a single word is
  replaced altogether, so "Margaret" is "Peggy" in both.
- From the moment it is set, that is the member's name wherever the club shows or writes one, to
  organisers and to members, in replies and in mails, and also on accounts that were settled
  before. Clearing it brings the old name back in the same way.
- Only two places keep the name as it was entered: `name` in the member's own details (the replies
  to `GET /me` and `PATCH /me`), and `name` in the list of members in the export. Both have
  `known_as` beside it.
- Changing someone's name with `PATCH /members/{id}` leaves their `known_as` alone.
- Setting or clearing it sends no mail, and mail already sent stays as it is.
- An export made before this change must still load with `IMPORT_FILE`; its members have no
  `known_as`.

Example: Margaret Hughes, known as Peggy, cooks on Saturday. Another member sees `cook_name`
"Peggy H."; an organiser sees "Peggy Hughes".
