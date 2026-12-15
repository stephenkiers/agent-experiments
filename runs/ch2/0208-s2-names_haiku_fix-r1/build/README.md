# Club trips service

The back end for the walking club's trip sign-ups: members sign up, drop out and
join waiting lists; organisers set up trips and see who is coming; members get
emails about changes and a reminder before each trip. There are no screens here.
Python 3 standard library only.

Read `REQUEST.md` (what the client asked for), `CONTRACT.md` (the calls the
tests make) and `ANSWERS.md` (the client's answers) first.

## Running it

```
PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.com python3 server.py
```

| Setting | Meaning |
|---|---|
| `PORT` | port on 127.0.0.1 (default 8000) |
| `DATA_DIR` | everything saved goes here (default `./data`) |
| `ORGANISER_EMAIL` | the club's first organiser. Needed the first time only |
| `ORGANISER_NAME` | that organiser's name (default "Club organiser") |
| `MAIL_SENDER` | optional module name; see Email below |

On first start the service creates `DATA_DIR/config.json`, the `templates/` folder
(if missing) and the first organiser. It stops with a message if something is wrong,
such as a mistake in `config.json`.

Load existing members from a CSV with the header `name,email,phone`:

```
DATA_DIR=./data python3 import_members.py members.csv
```

Run the tests from the repository root:

```
python3 -m unittest discover -s tests -v
```

## Where things are

| Path | What it does |
|---|---|
| `server.py` | starts the service |
| `import_members.py` | the one-off CSV load |
| `club/api.py` | routes, request checks, JSON replies |
| `club/trips.py` | trips, places, waiting list, offers, guests, reminders (the rules are described at the top of the file) |
| `club/members.py` | adding, changing, switching off and erasing members |
| `club/auth.py` | login links, sessions, rate limit |
| `club/mail.py` | queueing, sending and retrying email |
| `club/mail_defaults.py` | the original wording of every email, and which placeholders each may use |
| `club/jobs.py` | the background worker: offer expiry, reminders, mail retries (every second) |
| `club/config.py` | `DATA_DIR/config.json` |
| `club/store.py` | the state file, `DATA_DIR/club.json`, with locking |
| `club/history.py` | the history read at `GET /log` |
| `templates/` | the wording of each email (editable; see below) |
| `tests/test_service.py` | end-to-end tests |

## Settings: `DATA_DIR/config.json`

Changes are picked up without a restart. A broken edit is logged to
`errors.log` and the last good settings stay in use.

| Key | Default | Meaning |
|---|---|---|
| `late_window_hours` | 24 | in this many hours before a trip, freed places are not handed out automatically |
| `claim_hours` | 24 | how long an offered place can be claimed |
| `reminder_days` | 2 | the reminder goes out this many days before the trip |
| `reminder_hour` | 9 | ...at this hour (0-23) in club time |
| `timezone` | `Europe/London` | the club's timezone, for everything sent and shown |
| `club_contact` | `""` | shared address for mail not about one trip; `""` for none |
| `login_link_days` | 7 | how long an emailed login link works |
| `session_days` | 90 | how long someone stays logged in |
| `login_links_per_hour` | 3 | most login links sent to one address per hour |
| `mail_retry_hours` | 24 | how long a failed email is retried |
| `site_url` | `https://club.example` | where the links in emails point (added by me; not in the answers) |

## Email

Each email is one JSON file in `DATA_DIR/outbox/`, with `id`, `kind`, `to`,
`subject`, `body`, `reply_to` and `created_at`.

To use a real mail service later, set `MAIL_SENDER` to an importable module with a
`send(message)` function. It gets the same dictionary. If it raises, the mail is
kept and retried: a minute after the first failure, doubling up to an hour, for 24
hours. After that it stays on `GET /mail/failures` with `retrying: false`. The
action that caused the mail still goes through.

Wording lives in `templates/<kind>.txt`. The first line is `Subject: ...`, then a
blank line, then the body. Placeholders are `{name}`. Each kind allows only the
placeholders listed for it in `club/mail_defaults.py`. A template that is broken
(bad syntax, a placeholder the kind doesn't allow) is replaced by the original
wording in `mail_defaults.py`, and the problem is logged. The files in `templates/`
are written from `mail_defaults.py` on first start, if missing.

## Data and failure

All state is in `DATA_DIR/club.json`, changed only inside a locked transaction, so a
refused request leaves nothing behind. Errors and tracebacks go to
`DATA_DIR/errors.log`. Nothing alerts anyone automatically.

There are no backups. Copy `DATA_DIR` daily. Restoring an old copy loses recent
changes and may send some emails again.

## Choices made where the client said "your call"

These are decisions, not facts from the client. Change them in the code if the
committee says otherwise.

- **Waiting list order and offers.** A freed place goes to the first waiting booking
  that fits. If only member-plus-guest bookings are waiting and one place is free,
  it is offered to them in order. The offer holds the place for `claim_hours`. When
  an offer runs out it passes to the next in line, and wraps round to the start of
  the list if no one is after the last offer.
- **Close to the start.** Inside the late window, no place is handed out. Everyone
  waiting is emailed `place_free`, and the first to accept gets it. Organisers who
  are contacts are emailed `late_dropout` when a place is given up.
- **Accepting without a guest.** If there isn't room for both, accepting takes the
  place for the member alone and drops the guest.
- **Guests.** A guest can be added only to a place already held, and only if a seat
  is free. A waiting member can't add one. A guest can be removed on its own and the
  member keeps their place or spot in the queue.
- **Automatic moves are logged as `accept` with `by` null.** A place given to someone
  by the system, rather than by their own accept, is recorded that way.
- **Dropping out** sends `dropped_out` to the member, whether they had a place or
  were waiting. Only a dropout of someone with a place inside the late window also
  emails the organisers.
- **Organisers' late-dropout mail names the member** who gave up the place, so the
  organiser knows whom to phone. That is an email to organisers, not members.
- **Reminders.** Sent once per member per start time. A change of date sends a new
  one. Someone who gets a place after the reminder time is reminded at once.
- **Offers in the email** say accepting takes the place for the member alone.
- **Sessions** last 90 days from sign-in, and can be ended one at a time or all
  together. **Login links** last 7 days, can be used more than once, and a newer link
  does not cancel older ones. Each address gets at most 3 links an hour, whether or
  not it is a member; the reply is the same either way.
- **Login refusals:** 401 for a missing or expired session or link, 403 for a switched
  off account or a non-organiser calling an organiser action.
- **Removing a member** switches them off, removes them from future trips (passing on
  their places), and takes them off the contact lists. Erasing does that too and
  blanks their name, email, phone and guest names. Past trips show "Former member".
  The history keeps the action but loses the email addresses.
- **Trips** cannot be deleted, only cancelled. A cancelled trip keeps its bookings and
  can't be edited, joined or left. Changing a description or the contacts still works
  after the start; changing the title, date or places does not.
- **Contacts** must be current organisers. An organiser who is removed or stops being
  one comes off every list.
- **Welcome email** has a link to the login page, not a login link of its own.
- **Signing up again after the trip has started** is refused, even for someone already
  going, because sign-ups are closed by then.
- **Member emails** never name other members or give their phone numbers. The one
  exception is the organisers' late-dropout email described above.

## Not covered yet

- Organisers' phone numbers and the screens: someone else builds those.
- Any limit on how many trips a member can join, or any penalty for drop-outs.
- Anything beyond email for reminders (for example, texts).
