# Walking club trips

Back end for signing up to club trips, with a waiting list and email notices.
Python 3 (3.9 or later), standard library only.

## Running

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

It listens on 127.0.0.1 only. Run the tests with `python3 -m unittest discover tests`.

At **every** start, the address in `ORGANISER_EMAIL` is made an organiser (and
brought back if that person had been removed). So a typing mistake is fixed by
correcting it and restarting; then remove the wrong address. When that person
steps down, change the setting too, or the next restart reinstates them.

## Settings

Copy `config.example.json` to `DATA_DIR/config.json` and restart. Everything is
optional; the values in the example are the defaults.

| Setting | Meaning |
|---|---|
| `timezone` | The club's local time, used in emails. **Check this.** |
| `site_url` | Address of the screens. Login links are `<site_url>/login?token=...` |
| `late_window_hours` | No automatic promotion this close to the start |
| `reminder_days`, `reminder_hour` | The reminder goes this many days before, at this local hour |
| `dropout_notice_hours` | Organisers are emailed about drop-outs this close to the start |
| `backup_dir` | Where backups go; empty means `DATA_DIR/backups` |
| `backups_kept` | How many daily backups to keep |

## Code

| File | What is in it |
|---|---|
| `club/web.py` | Routes, HTTP, start-up, the timer |
| `club/auth.py` | Login links and sessions |
| `club/members.py` | Members and organisers |
| `club/trips.py` | Creating, changing, cancelling and showing trips |
| `club/signups.py` | Sign-ups, drop-outs, the waiting list |
| `club/reminders.py` | The reminder |
| `club/roster.py` | Shared look-ups: who is on which trip |
| `club/emails.py` | Wording of every email |
| `club/audit.py` | Record of organisers' actions |
| `club/store.py`, `club/schema.py` | Database, mail outbox, upgrades |
| `club/backup.py` | Daily backup |
| `club/config.py`, `club/clock.py`, `club/fields.py` | Settings, time, input checks |

To store something new, add a step to the end of `MIGRATIONS` in
`club/schema.py`. It runs at the next start, after a backup is taken.

## API

`CONTRACT.md` describes the main calls. In addition:

| Call | Who | Body |
|---|---|---|
| `GET /me`, `PATCH /me` | member | `name`, `phone` |
| `POST /logout`, `POST /logout/all` | member | |
| `GET /members` (`?former=true` for those who left) | organiser | |
| `PATCH /members/{id}` | organiser; members for their own name and phone | `email`, `name`, `phone`, `organiser` |
| `POST /members/{id}/logout` | organiser | |
| `POST /trips/{id}/accept` | member on the waiting list | |
| `POST /trips/{id}/signups` | organiser | `member_id` |
| `DELETE /trips/{id}/signups/{member_id}` | organiser | |
| `GET /audit` | organiser | |

- Trips also take `meeting_place` and `description` when created or changed.
- `PATCH /trips/{id}` and `POST /trips/{id}/cancel` take a `note`, which is emailed
  to everyone signed up. A `PATCH` with only a note just sends the message.
- `GET /trips` lists coming trips; `GET /trips?past=true` lists past ones.
- Trips also carry `cancelled`, `over_full`, `my_status` and `my_position`.
- Refused calls reply `{"error": "..."}`.

## Rules

- **Late window.** In the last 24 hours nobody is moved up automatically and
  organisers do not choose. Everyone waiting is emailed; the first to accept gets
  the place. This also applies when an organiser adds someone who is already waiting.
- **Fewer places.** Nobody loses a place. The trip is over-full, and nobody moves
  up until the numbers are below the new limit.
- **Reminder.** One, only to people with a place: 09:00 two days before. Anyone who
  gets a place after that is sent it at once.
- **Login.** At most 3 links per address per hour. A link works for 7 days, more
  than once. A login lasts 90 days.
- **Ending logins.** Signing out everywhere, removing a member or changing their
  email address also cancels their login links.
- **Removing a member** makes them a former member: no login, off coming trips, past
  trips unchanged. Adding the same address again brings them back.
- One member per email address (ignoring case and spaces).
- There is always at least one organiser.
- Nothing can be changed about a trip that has started or been cancelled.

## Backups

A copy of the database is made each day (date in UTC) as
`club-YYYY-MM-DD.db`, and another before any upgrade. By default they sit on the
same disk as the data, which **will not survive a disk failure**: set
`backup_dir` to another disk or a synced folder.

To restore:

1. Stop the server.
2. Keep the damaged `DATA_DIR/club.db` somewhere else, and delete
   `DATA_DIR/club.db-journal` if it exists.
3. Copy the chosen backup to `DATA_DIR/club.db`.
4. Start the server.

Anything since that backup is lost, so reminders may be sent again, and logins
ended or members removed since then come back. Check the latter.

## Running it for real

- **Sending mail.** Emails are written to `DATA_DIR/outbox/` as JSON. Something else
  must send them and then delete them.
- **HTTPS.** Put a web server that provides HTTPS in front of this one.
- **Screens.** No CORS headers are sent, so serve the screens from the same address.
- **Time.** Remove `DATA_DIR/now.txt` if it exists; it overrides the real clock.
