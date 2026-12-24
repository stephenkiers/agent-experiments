# Change 24: a date to pay by

After a trip, some people take months to pay back the person who paid for the hut.

- `POST /trips/{id}/settle` (organisers; it freezes the figures and mails each person who owes a
  mail of kind `owe`) accepts `pay_by`, a date `YYYY-MM-DD`. Anything else is refused with 400 and
  a plain `message`. `GET /trips/{id}/settlement` has `pay_by` (null when none), and each payment
  has `paid`, false until marked.
- `POST /trips/{id}/settlement/paid` with `{"to": <member id>}` marks the caller's payment to that
  person as made; an organiser may add `"from"` to mark someone else's. Answers 200; marking twice
  changes nothing. No such payment answers 404; costs not settled, 409.
- When a member's pay-by date is over and one of their payments is not marked paid, they get one
  mail of kind `pay_late` with the amount and whom to pay, and the trip's contacts get one mail of
  kind `pay_late_contacts` naming that member, the amount and whom it is owed to. Each happens once
  per settlement.
- Reopening the costs (`POST /trips/{id}/reopen`) clears `pay_by` and the paid marks; settling
  again starts afresh.
- The export (`GET /export`) carries them. An export made before this change must still load with
  `IMPORT_FILE`; its settlements have no pay-by date.
