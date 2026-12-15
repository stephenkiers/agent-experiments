# Walking club trip service

Back end for trip sign-ups: members log in by emailed link, sign up / drop out /
wait for a place, organisers set trips up. Python 3, standard library only.

    PORT=8000 DATA_DIR=/var/club ORGANISER_EMAIL=you@example.org python3 server.py

| Environment | Meaning |
|---|---|
| `PORT` | listen on 127.0.0.1:PORT |
| `DATA_DIR` | everything saved lives here (`state.json`, `outbox/`, `config.json`, `error.log`) |
| `ORGANISER_EMAIL` | the first organiser; created on first start, left alone afterwards |
| `MAIL_SENDER` | optional: name of an importable Python module with `send(message)`. It receives every mail instead of the outbox. Raise an exception to report failure; the mail is then kept and retried. |

`DATA_DIR/now.txt` (ISO time, UTC) overrides the clock; it is re-read every time.

## Settings: `DATA_DIR/config.json` (read at start; all optional)

`late_window_hours` 24, `claim_hours` 24, `reminder_days` 2, `reminder_hour` 9,
`timezone` Europe/London, `guest_limit` 1, `login_link_days` 7, `session_days` 90,
`login_link_limit_per_hour` 3, `mail_retry_minutes` 10, `mail_retry_days` 3,
`club_contact` (reply address when a trip has no contacts), `login_url`.
A bad value stops the server at start and names the key.

## Email wording

One file per mail in `templates/`: `Subject: ...`, a blank line, then the body.
Placeholders: `{name} {title} {starts_at} {link} {claim_hours}`; unknown ones are left as
written. Read at start. Several templates share a mail `kind` (e.g. `by_organiser_*`).

## Rules in short

* First come, first served. A freed place goes to the first waiting booking it fits;
  a member-plus-guest booking that doesn't fit is passed over but keeps its turn. If only
  such bookings wait, the place is held for the first for `claim_hours` (`accept` takes it
  without the guest), then the next.
* In the last `late_window_hours` nothing is handed out automatically: everyone waiting is
  emailed and the first to `POST /trips/{id}/accept` gets it. Outsiders can't sign up while a
  place is free and people are waiting.
* Reducing places never removes anyone. Removing a member frees their future places silently.
* Reminders go once to each person with a place; a late arrival gets theirs at once; a
  changed start time gives a fresh one.
* Every request is applied whole or not at all, and saved before the reply. Mail is queued in
  the same save, so a crash may repeat an outbox file (same name) but never loses one.

## Layout

`server.py` (HTTP + start-up) · `club/app.py` (routes, locking, background tick) ·
`club/trips.py` (bookings and waiting list) · `club/members.py` · `club/auth.py` ·
`club/mail.py` · `club/config.py` · `club/clock.py` · `club/store.py`.

## Tests

    python3 -m unittest discover tests
    TEST_INPROCESS=1 python3 -m unittest discover tests   # no port needed

Unexpected errors reply 500 and are written with a traceback to `DATA_DIR/error.log`.
