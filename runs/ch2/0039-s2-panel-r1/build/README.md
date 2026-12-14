# Walking club trip sign-ups

The back end for trip sign-ups: members, trips, places, waiting lists and the
emails that go with them. Python 3.9+ standard library only.

```sh
PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py
```

To log in the first time, `POST /login/request` with the organiser's address and
take the token from the file that appears in `data/outbox/`.

The server listens on 127.0.0.1 only and speaks plain HTTP. To put it online,
run it behind a web server that provides HTTPS.

## Settings

`DATA_DIR/config.json` is written with the defaults on first start. Edits apply
straight away. A bad value is reported on stderr and the default is used.

| Setting | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | Used for all times in emails and `*_local` fields |
| `late_window_hours` | 24 | Close to a trip, freed places are offered, not given out |
| `reminder_days`, `reminder_hour` | 2, 9 | When the reminder goes, club time |
| `guests_per_member` | 1 | Guests each member may bring on a trip |
| `login_link_days` | 7 | How long a login link works |
| `session_days` | 90 | How long someone stays logged in |
| `login_links_per_hour` | 3 | Per address |
| `mail_retry_hours` | 72 | How long to keep retrying a failed email |
| `club_contact` | empty | Where replies go if a trip has no contacts. **Set this.** While empty, the longest-standing organiser is used |
| `login_url` | `https://club.example/login` | The page the screens provide |

## Email

The wording is in `templates/`, one file per kind of email. The first line is the
subject. Words starting with `$` are filled in; keep them as they are (write
`$$` for a real dollar sign). Changes apply to the next email.

Emails are written to `DATA_DIR/outbox/`. To use a mail service, write a module
with a factory and set `MAIL_SENDER=your_module:factory`:

```python
def factory(data_dir):
    def send(message):  # id, to, subject, body, kind, and sometimes reply_to (a list)
        ...             # raise an exception if it was not sent; use a timeout
    return send
```

A sign-up or other change stands even if its email fails. Failed emails are
retried (after 1, 5, 15, then every 60 minutes) and listed at
`GET /mail/failures`.

## Rules

- Waiting lists are first come, first served. A freed place goes to the first
  person waiting whose party fits; someone passed over keeps their turn.
- Inside the late window everyone waiting who fits is emailed, and the first to
  `accept` gets the place. While they could take it, a new sign-up joins the
  list (and may accept like anyone on it).
- A party with a guest is going or waiting together.
- Members may drop out until the trip starts. A late drop-out also emails the
  trip's contacts, in case someone needs a phone call.
- Reducing places removes nobody.
- A new start time or date, name or description is emailed to everyone on the
  trip. A new start also gets its own reminder.
- A started or cancelled trip cannot be changed, except its contacts.
  Cancelling cannot be undone.
- Removed members are switched off, not deleted. Adding the same address again
  restores the record.
- The club always keeps at least one organiser.

## API

`CONTRACT.md` has the core calls. Send `Authorization: Bearer <session>`.
Refusals are `{"error": "..."}` with a message fit to show the person.

Additions the screens can use:

| Call | Who | Notes |
|---|---|---|
| `GET /me` | anyone | Your own record |
| `GET /members` | organiser | Includes removed members (`active: false`) |
| `PATCH /members/{id}` | organiser, or yourself | `name`, `phone`; organisers also `email`, `organiser`, `hidden` |
| `POST /logout` | anyone | `{"everywhere": true}` for a lost phone |
| `GET /trips?past=true` | anyone | Past trips after the upcoming ones |
| `POST /trips`, `PATCH /trips/{id}` | organiser | Also `description` and `contacts` (organiser ids) |
| `POST /trips/{id}/cancel` | organiser | Optional `reason` |
| `POST /trips/{id}/signup` | anyone | `guest_name`; organisers: `member_id`, `over_limit` |
| `POST /trips/{id}/accept` | anyone | Organisers: `member_id` |
| `POST /trips/{id}/dropout` | anyone | `guest_only` or `guest_name` removes just the guest; organisers: `member_id` |
| `GET /log?trip_id=&member_id=` | organiser | Who did what and when, newest first |
| `GET /mail/failures` | organiser | |

`hidden: true` leaves a member off the list of names other members see.

## Looking after it

- All data is in `DATA_DIR` (`club.db` and `config.json`). Back it up with the
  server stopped, or with `sqlite3 club.db ".backup copy.db"`. Restoring an old
  copy loses later changes and may send some emails again.
- Errors are printed to stderr; keep that output.
- `outbox/` is never tidied by the server.

## Tests

```sh
python3 -m unittest discover tests
```

They start real servers on local ports.
