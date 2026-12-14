# Walking club trips

The back end for trip sign-ups: members, trips, places, waiting lists and the emails
that go with them. Python 3.9 or later, standard library only.

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

It listens on 127.0.0.1 only; put it behind the web server that serves the screens,
which should provide HTTPS. It will not start if a variable, the settings file or an
email template is wrong; the message says which.

## Getting back in: `ORGANISER_EMAIL`

At **every start** the address in `ORGANISER_EMAIL` is made a current organiser (added,
reinstated or promoted if need be). If the club is ever locked out, for instance by a
mistyped address, set it to a working one and restart. Keep it up to date: when that
person leaves, change it, or the next restart will reinstate them.

## Settings: `DATA_DIR/config.json`

Written with these defaults on first start. Edits apply without a restart. If an edit
leaves the file unusable, the previous settings stay in force, the organisers are emailed
and `GET /warnings` says so; the server will not restart until the file is mended.

| Setting | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | Club time, used in all emails |
| `club_contact` | first organiser | Replies go here when a trip has no contacts |
| `late_window_hours` | 24 | Freed places are offered, not given, this close to the start |
| `reminder_days`, `reminder_hour` | 2, 9 | When the reminder goes out, club time |
| `guests_per_member` | 1 | Guests each member may bring on a trip |
| `login_link_days` | 7 | How long a login link works |
| `login_links_per_hour` | 3 | Per address |
| `session_days` | 90 | How long a login lasts |
| `site_url` | `https://club.example` | Address of the screens, used in links |

## Email wording

One file per kind of email in `templates/`. The first line is the subject. Words in
`{braces}` are filled in; keep them as they are. Changes apply to the next email. A
template broken while the server is running holds back that kind of email (it is listed
as failed, and retried) until it is mended.

`login`, `reminder`, `promoted` (moved off the waiting list), `place_free` and
`place_free_for_one` (late offers), `added_going`, `added_waiting`, `dropped_out`,
`guest_removed`, `guest_renamed` (all five: an organiser acted for the member),
`trip_changed`, `cancelled`, `reopened`, `organiser_alert` (late free place),
`config_problem`.

## Sending mail

By default each email is written to `DATA_DIR/outbox/` as JSON (`to`, `subject`, `body`,
`kind`, `reply_to`). To use a mail service, write a function
`send(message, data_dir, name)` that raises if the message is not accepted and has a
timeout (see `club/senders.py`), and set `MAIL_SENDER=module:send` (environment, or
`mail_sender` in the config).

A failed email never undoes the action. It is retried, more slowly each time: mail about
a trip until the trip starts, login links until they expire, anything else for three
days. It is listed at `GET /mail/failures` and can be resent from there. Unsent mail that
has been overtaken (say by a cancellation) is dropped, and it follows a corrected address.
**Nobody is emailed about failures, so organisers should check `GET /warnings`.**

## API beyond `CONTRACT.md`

| Call | Who | Notes |
|---|---|---|
| `POST /trips/{id}/signup` | member | `guest_name` brings a guest; call again to add one later |
| `POST /trips/{id}/dropout` | member | `{"guest_only": true}` removes just the guest |
| `POST /trips/{id}/guest` | member | Change a guest's name: `guest_name`, and `replaces` if there are several |
| `POST /trips/{id}/accept` | waiting member | Take a free place; `{"without_guest": true}` to come alone |
| the four above | organiser | `member_id` acts for that member, who is emailed |
| `PATCH /trips/{id}` | organiser | `contacts`: list of organiser ids |
| `POST /trips/{id}/cancel` | organiser | optional `reason` |
| `POST /trips/{id}/reopen` | organiser | Undo a cancellation, before the start |
| `GET /trips?include_past=1` | member | Past trips too |
| `GET /members` (`?include_removed=1`) | organiser | |
| `PATCH /members/{id}` | organiser, or self | Self: `name`, `phone`. Organiser: also `email`, `organiser` |
| `GET /me`, `POST /logout` | member | `{"everywhere": true}` for a lost phone |
| `GET /log` (`?trip_id=`, `?member_id=`) | organiser | Who did what, and when |
| `GET /mail/failures` | organiser | |
| `POST /mail/failures/{id}/resend` | organiser | Not login links |
| `GET /warnings` | organiser | Things that need attention |

Every reply has an `X-Request-ID` header, and error replies a `request_id`, which is on
the matching log lines.

Trips also carry `cancelled`, `starts_at_local`, `my_booking` and, for organisers,
`contacts`. Members with a place see `going` as `{"name": "Mary O.", "guests": 0}`.

## Decisions the committee may want to change

These were not specified, so the simplest reasonable rule was chosen.

- Members can drop out themselves until the trip starts.
- Organisers cannot put a trip over its limit; raise `places` instead (which moves the
  waiting list up in the usual order).
- In the late window, a free place is held for the waiting list if anyone on it can use
  it. A new sign-up joins that list and may accept like anyone else on it.
- A change of title or time emails those going and waiting; places are kept. A new time
  means a new reminder.
- Every late free place also emails the trip's contacts (or the club address), in case
  someone needs a phone call.
- Members are not emailed about their own sign-ups and drop-outs.
- After a trip starts only its title and contacts can change.
- Organisers take up places like anyone else. All organisers have equal powers; the last
  one cannot be removed.
- Adding a removed member's address again brings back their old record and history.

Not included: payments, attendance records, medical or emergency details, trip
restrictions, bulk import, and erasing a person's details on request (ask a programmer;
worth adding, as the club may be legally asked to).

## Running it

- All data is in `DATA_DIR`. To back up, stop the server and copy the folder. It holds
  members' contact details, so restrict who can read it. After restoring an old copy,
  recent sign-ups are lost and some emails may be sent again.
- Errors are logged to standard error. `GET /health` can be used to monitor it.

## Code and checks

`club/bookings.py` holds the rules for places and the waiting list; `notices.py` queues
email and keeps unsent email true; `storage.py` is the only code with SQL; `models.py`
has the types; `limits.py` the fixed limits; `api.py` is the HTTP layer.

    pip install -r requirements-dev.txt   # once, ideally in a virtual environment
    ./check                               # lint, strict type check, all tests

The tests start real servers on local ports.
