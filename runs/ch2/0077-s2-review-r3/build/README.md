# Walking club trips: back end

Members log in by emailed link, sign up for trips, drop out and join waiting
lists. Organisers manage members and trips. Python 3.9 or later, standard library
only, on Linux or macOS.

    PORT=8000 DATA_DIR=data ORGANISER_EMAIL=you@example.org python3 server.py

The server listens on 127.0.0.1 only, so put a web server with HTTPS in front of it.
After the first start, fill in your own name and phone (`PATCH /members/1`).

## Settings: `DATA_DIR/config.json`

The file is optional, as is each setting in it. Edits take effect without a
restart. A broken edit is ignored and shows in `/health`.

```json
{
  "timezone": "Europe/London",
  "late_window_hours": 24,
  "reminder_days": 2,
  "reminder_hour": 9,
  "login_url": "https://club.example/login",
  "trip_url": "",
  "club_name": "The walking club",
  "club_contact": "",
  "wording": {"reminder": {"subject": "See you soon: {title}", "text": "Hi {name}, ..."}},
  "backup_dir": "backups",
  "backups_kept": 30
}
```

- **Set `timezone` if the club is not on UK time.** Emails use it; the API is always UTC.
- `trip_url` adds a link to trip emails; `{id}` becomes the trip's number.
- `wording` replaces the subject or opening text of any email. The names are the
  keys of `TEMPLATES` in `club/mail.py`; `{name}`, `{title}` and `{club_name}`
  can be used. Times, links and lists are added for you.

## Mail

There is no mail server. Each email is written to `DATA_DIR/outbox/` as a JSON
file (`to`, `subject`, `body`, `kind`). **Something else has to send them and then
delete them.** The files contain working login links, so keep the folder private.

## API

`CONTRACT.md` has the basic calls. "Self" means the member concerned.

| Call | Who | Notes |
|---|---|---|
| `GET /me` | member | |
| `POST /logout` | member | Ends this session only |
| `POST /members/{id}/signout` | self, organiser | Ends all sessions and login links |
| `GET /members` | organiser | |
| `POST /members` | organiser | `phone` is required |
| `PATCH /members/{id}` | organiser; self | `email`, `name`, `phone`, `organiser`; self: `name`, `phone` |
| `POST /members/import` | organiser | See below |
| `GET /trips`, `GET /trips?when=past` | member | Upcoming (soonest first) or past (latest first) |
| `POST /trips`, `PATCH /trips/{id}` | organiser | Also `meeting_point`, `distance`, `difficulty`, `cost`, `what_to_bring`, `description`; PATCH takes a `message` |
| `POST /trips/{id}/cancel` | organiser | Takes a `message` |
| `POST /trips/{id}/message` | organiser | `{"message"}` to everyone signed up |
| `POST /trips/{id}/accept` | member | Take a free place from the waiting list |
| `POST`, `DELETE /trips/{id}/members/{member_id}` | organiser | Put a member on a trip, or take them off |
| `GET /history` | organiser | Newest first; `?trip_id=`, `?member_id=`, `?before=` (200 a page) |
| `GET /health` | anyone | 503 with a list of `problems` when something needs attention |

Trips also carry `cancelled` and `you` (`null`, or `status`, `position` and
`can_accept`). Refusals are `{"error": "..."}` with a 4xx status.

### Importing the member list

Send `{"csv": "email,name,phone,organiser\n..."}` (the `organiser` column is
optional: yes or no), or `{"members": [{...}]}`. Good rows are added and sent a
welcome email. The reply lists `added` and `failed` rows with reasons; row 1 is
the first member. Fix the failed rows and send just those again.

## How it behaves

**Places and waiting lists**
- First come, first served. Free places go to the first person waiting.
- **In the last 24 hours** nothing is handed out. Everyone waiting is emailed and
  the first to accept gets the place. Organisers are emailed about late changes
  made by anyone but themselves.
- Cutting the places removes nobody. While more people are going than there are
  places, sign-ups are refused. An organiser can take people off.
- A trip cannot be changed, joined or left once it has started or been cancelled.
  Cancelled trips stay in the lists, marked.

**Before a trip** (09:00, two days ahead, by default)
- People going get a reminder, people waiting are told they have no place, and
  organisers get the list with phone numbers and email addresses.
- Someone who joins or gets a place after that time gets only the email saying so.

**Logging in**
- A link works for 7 days, more than once. 3 per address per hour.
- A session lasts 90 days.
- Changing someone's email or removing them ends their sessions and links.

**Members**
- Removing someone switches them off. Past trips still show them.
- There is always at least one organiser. Organisers are told when that list changes.

## Looking after it

Watch `/health`: it reports emails that cannot be written, reminders or backups
that are failing, and a broken `config.json`. It cannot tell whether your mail
sender is working.

Stop the service before either command below.

### Locked out, or the organiser's address is wrong

    DATA_DIR=data python3 server.py recover-organiser you@example.org

This makes that address an organiser. Add `--revoke-others` if someone who
should not have access does; it removes organiser access from everyone else.

Changing `ORGANISER_EMAIL` and restarting also works. If the old account was
never used (no name, phone or actions), its address is corrected; otherwise the
new address becomes an additional organiser.

### Backups and restoring

A copy is made each day in `DATA_DIR/backups/`, and before any upgrade of the
database. The last 30 daily copies are kept. **They are on the same disk as the
data**, so copy them elsewhere, or point `backup_dir` at another disk.

    DATA_DIR=data python3 server.py restore data/backups/club-2027-05-01.db

Then start the service. Unsent emails in the backup are dropped, reminders already
due are treated as sent, and everyone must log in again. The replaced database is
kept in `DATA_DIR/replaced-.../`. **Anything done since the backup is lost**,
including removals of members, so check those. Empty or check `outbox/` too.

## For maintainers

| File | What is in it |
|---|---|
| `server.py` | Startup and the two commands |
| `club/app.py` | Background work and health |
| `club/web.py` | Routes (the `ROUTES` table), permissions, JSON |
| `club/trips.py` | Trips, places, waiting lists |
| `club/members.py` | Members, organisers, import, recovery |
| `club/auth.py` | Login links and sessions |
| `club/reminders.py` | What goes out before a trip |
| `club/mail.py` | Email wording |
| `club/db.py` | Tables, upgrades, mail queue |
| `club/backups.py` | Backup and restore |

To change the database, add a step to `MIGRATIONS` in `club/db.py`; never edit an
old one.

    python3 -m unittest discover tests

The tests start real servers on local ports.
