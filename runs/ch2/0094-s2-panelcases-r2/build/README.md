# Walking club trips

Back end for trip sign-ups: members, trips, waiting lists, emails and reminders.
Python 3.11 or later (tried on 3.14), standard library only.

    PORT=8000 DATA_DIR=data ORGANISER_EMAIL=you@example.org python3 server.py

The server listens on 127.0.0.1 only, so put it behind a web server that does HTTPS.

## Tests

    python3 -m unittest discover -s tests -t .

The tests start real servers, so they need to be able to open local ports.

## Where things are

| File | What it does |
|---|---|
| `club/places.py` | **Who gets a place and when people are told.** Start here for waiting lists, held places, the last 24 hours and reminders. |
| `club/bookings.py` | Signing up, dropping out, accepting |
| `club/trips.py`, `club/members.py` | Trips and the membership list, and what each person may see |
| `club/auth.py` | Login links and sessions |
| `club/mail.py`, `club/wording.py`, `templates/` | The mail queue, retries and wording |
| `club/web.py` | Every URL and who may call it |
| `club/config.py`, `club/clock.py`, `club/store.py` | Settings, time, database |

## Settings

`DATA_DIR/config.json` is created on the first start. **Restart after changing it.**
The server will not start if a setting is invalid or misspelt, and says why.

| Setting | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | For every time shown or sent |
| `late_window_hours` | 24 | Before a trip, when free places stop being given out automatically |
| `claim_hours` | 24 | How long a single place is held for someone waiting with a guest |
| `reminder_days`, `reminder_hour` | 2, 9 | When the reminder goes. With 0 days, a trip starting before that hour gets none |
| `guests_per_member` | 1 | 1, or 0 to stop new guests |
| `login_link_days` | 7 | How long a login link works |
| `session_days` | 90 | How long someone stays logged in |
| `login_links_per_hour` | 3 | Per email address |
| `club_contact` | first organiser | Where replies go if a trip has no contacts |
| `mail_sender` | `outbox` | See below; the `MAIL_SENDER` environment variable overrides it |

## Email

`outbox` writes one JSON file per email to `DATA_DIR/outbox/`. To use a real
mail service, write a class and set `MAIL_SENDER=module:ClassName`. It is created
with the data folder and needs `send(message, ref)`. `message` has `to`,
`subject`, `body`, `kind` and, for trip mail, `reply_to` (a list). Raise an
exception if it cannot be sent, and set your own network timeout. `ref` is the
same on every attempt at one email, so pass it on if the service can ignore repeats.

**Rewording (for the secretary):** edit the files in `templates/`. The first line
is `Subject: ...`, then a blank line, then the text. Words such as `$first_name`,
`$trip`, `$when`, `$old_when`, `$details`, `$note`, `$position`, `$deadline`,
`$member`, `$link` and `$days` are filled in. Write `$$` for a dollar sign.
Keep `$note`: it carries lines such as "An organiser did this for you."
Changes apply to the next email. If a file has a mistake, the built-in wording is
sent instead and the mistake is noted in `DATA_DIR/errors.log`.

## API beyond the basics

All bodies are JSON. Refusals are a 4xx with `{"error": "..."}`.

- `POST /trips/{id}/signup`: `guest_name` adds or renames a guest.
- `POST /trips/{id}/dropout`: `guest_only: true` removes just the guest.
- `POST /trips/{id}/accept`: takes a held or free place. In the last 24 hours a
  pair with only one free place must send `without_guest: true`.
- Organisers add `member_id` to any of those three to act for someone.
- Those calls return `status` (`going`, `waiting` or `not_signed_up`) and, when
  relevant, `position`, `guest_name`, `offer_expires_at` and `message`.
- `GET /trips?past=true` includes past trips. Trips also carry `details`,
  `cancelled`, `starts_at_local`, `you` and, for organisers, `contacts`.
- `POST` and `PATCH /trips` accept `details` and `contacts` (organisers' ids).
- `GET /members`, `PATCH /members/{id}` (organisers); `GET /me`.
- `POST /logout`, `POST /logout/all`.
- `GET /log` (optional `?trip_id=` and `?member_id=`), `GET /mail/failures`.

## Looking after it

Everything is in `DATA_DIR`. Errors go to `errors.log`; nobody is alerted, so look
now and then, and check `GET /mail/failures`. The service makes no backups. Copy
`DATA_DIR` while the server is stopped (or use SQLite's backup on `club.db`).

## Choices made where the club had not said

- Someone with a place cannot add a guest if that would take a place held for
  another person, or, in the last 24 hours, while anyone is waiting.
- Drop-outs from a cancelled trip are refused, like sign-ups.
