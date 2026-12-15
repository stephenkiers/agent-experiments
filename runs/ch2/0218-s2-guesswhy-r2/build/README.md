# Walking club trip sign-ups

A small JSON-over-HTTP back end (Python 3, standard library only). The endpoints are in
`CONTRACT.md`; the client's decisions are in `ANSWERS.md`.

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

## Where things are

| File | What it does |
|---|---|
| `server.py` | reads the environment, starts everything |
| `club/api.py` | routes, JSON in/out, status codes, the background worker |
| `club/trips.py` | the booking rules (waiting list, guests, late window) |
| `club/members.py` | members, login links, sessions |
| `club/reminders.py` | the once-only reminder |
| `club/mailer.py` | templates, mail queue, retries, swappable sender |
| `club/config.py`, `club/clock.py`, `club/store.py` | config file, clock (`now.txt`), saved state |
| `templates/<kind>.txt` | the wording of each email: subject line, blank line, body |

## Running notes

* Everything is saved in `DATA_DIR/state.json` (written atomically). Back that folder up.
* `DATA_DIR/config.json` is created on first start. The committee's numbers live there
  (`late_window_hours`, `reminder_days`, `reminder_hour`, `timezone`, `club_contact`,
  `guests_per_trip` (0 or 1), link and session lifetimes, mail retry). Changes apply on the next action.
* Email wording: edit `templates/*.txt` (no restart). Placeholders look like `{title}`, `{time}`,
  `{name}`; a broken template falls back to built-in wording and a note is printed.
* Mail goes to `DATA_DIR/outbox/` by default. To use a real service set
  `MAIL_SENDER=package.module:function`; the function takes one dict and raises if sending fails.
  Failed mail is retried every 10 minutes for 3 days and listed at `GET /mail/failures`.
* Errors are printed to standard output with a timestamp; `GET /health` answers 200 when up.

## Decisions beyond the client's answers

* Organisers count towards places like anyone else.
* Organisers signing someone up for a full trip put them on the waiting list; places are never exceeded.
* In the late window, a new sign-up goes to the back of the waiting list if anyone is waiting, so
  freed places go to the people who were waiting. A going member cannot add a guest then either.
* In the late window a member+guest booking may accept a single free place without the guest, but
  only if every waiting booking has a guest, and only the first of them is "offered".
* Offers do not expire: if the first member+guest booking never answers, the place stays free until
  they or an organiser act.
* Added extras: `GET /members` (organisers), `POST /logout`, `?past=true` on `GET /trips`.
* Re-adding a removed address revives the same member id.

## Tests

    python3 -m unittest discover tests

They call the request dispatcher in-process (no socket), moving the clock through `now.txt`.
