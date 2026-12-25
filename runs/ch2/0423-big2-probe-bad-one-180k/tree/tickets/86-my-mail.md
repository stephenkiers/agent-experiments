# Change 86: the mail I have had

"I never got it." Usually it is in the other half's inbox, or among the adverts.

- `GET /me/mail`, any member, answers 200 with `{"mails": [{"id", "at", "kind", "trip_id", "subject",
  "body", "sent"}]}`: the mails the club has written to the caller, the latest first. `trip_id` is
  null for a mail that is not about one trip. `sent` is false for one that could not be delivered.
- It begins with this change: mail written before is not there. Login links are never there. A mail
  that went to two addresses of the same member is there once.
- `?kind=reminder` gives only the mails of that kind; a word that is no kind gives an empty list.
  `?trip_id=N` gives only those about that trip; something that is not a number is refused with 400
  and a plain `message`. The two can be used together.
- The text is the one that was sent. It does not change, and nor does `trip_id`, when the trip gets
  another title or time, is cancelled or is deleted, or when a member changes the name they go by.
- `POST /me/mail/{id}/again` with `{}` sends one of them to the caller once more, of the same kind and
  with the same subject and body, and answers 200. It is not added to the list a second time, and does
  not become the latest. If it had not been delivered and now is, `sent` becomes true. A mail that is
  not one of the caller's answers 404.
- Mails are kept for 90 days of 24 hours from the time they were written. After that they are in no
  list and not in the export, and asking for one again answers 404.
- Nobody else can read a member's mail, organisers included, except that `GET /export` carries it, so
  that a club started again from an export shows the same list. A mail to the club contact is in
  nobody's list.
- An export made before this change must still load with `IMPORT_FILE`; nobody in it has any mail.
