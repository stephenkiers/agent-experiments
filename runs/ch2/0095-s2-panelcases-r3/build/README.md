# Walking club trip bookings

Back end only: JSON over HTTP, Python 3 (3.9 or later), standard library only.

    PORT=8000 DATA_DIR=data ORGANISER_EMAIL=chair@club.org python3 server.py

`ORGANISER_EMAIL` is used on the very first start only. Run the tests with `python3 -m unittest`.

## Running it

- **Data** is all in `DATA_DIR`. The service makes no backups, so copy that folder daily. After
  restoring an old copy, later changes are lost and some emails may be sent twice.
- **Errors** go to `DATA_DIR/server.log`. Nothing alerts anyone if the server stops.
- **Mail** is written to `DATA_DIR/outbox/`. To use a mail service, set
  `MAIL_SENDER=module:Class` (see `make_sender` in `club/mail.py`). Unsent mail is retried for
  24 hours and listed at `GET /mail/failures`.
- **Email wording** is in `templates/`. The first line is `Subject: ...`; words starting with `$`
  are filled in (write `$$` for a dollar sign). Changes apply to the next email. A missing or
  broken file falls back to the original wording, and the reason is logged.
- The server only listens on 127.0.0.1. Put an HTTPS proxy in front of it.

## Settings: `DATA_DIR/config.json`

Written with the defaults on first start. Restart after changing it; a mistake stops the start.

| Setting | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | Used for every time in emails |
| `late_window_hours` | 24 | Before a walk: free places are offered to all waiting, not given out |
| `claim_hours` | 24 | How long a lone place is held for a member with a guest |
| `reminder_days`, `reminder_hour` | 2, 9 | When the reminder goes, in club time |
| `guests_per_member` | 1 | 0 or 1 |
| `login_link_days` | 7 | |
| `login_links_per_hour` | 3 | Per address |
| `session_days` | 90 | Counted from login |
| `mail_retry_hours` | 24 | |
| `club_contact` | first organiser | Replies for a walk with no contacts |
| `login_url` | `https://club.example/login` | The screen that receives `?token=` |

## Booking rules

- A guest takes a place, and a member and guest always wait together.
- Free places go to the waiting list in order. A pair that doesn't fit is passed over, keeping
  its place. If only pairs are waiting for one place, it is held for the first of them to take
  alone; if they don't, it goes to the next, and after that to whoever signs up.
- In the late window everyone waiting is emailed and the first to accept gets the place. A held
  place stops being held when the late window starts.
- Fewer places never removes anyone. Nothing changes after a walk starts or is cancelled.

## API

Everything except `/health`, `/login/request` and `/login` needs `Authorization: Bearer <session>`.
A refusal is a 4xx with `{"error": "..."}`. Times are UTC; trips also give `starts_at_local`.

| Call | Who | Notes |
|---|---|---|
| `GET /health` | anyone | |
| `POST /login/request` `{email}` | anyone | Same reply for strangers |
| `POST /login` `{token}` | anyone | |
| `POST /logout`, `POST /logout/all` | member | This device, or all |
| `GET /members` | organiser | |
| `POST /members` `{email, name, phone, organiser}` | organiser | Re-adding a switched-off address restores the record |
| `PATCH /members/{id}` | organiser | Any of the same fields |
| `DELETE /members/{id}` | organiser | Switches off |
| `POST /members/{id}/erase` | organiser | Switched-off members only |
| `GET /trips`, `GET /trips?past=true` | member | Upcoming only, or all |
| `GET /trips/{id}` | member | Includes your `my_status`, `position`, `guest_name`, `held_for_you_until` |
| `POST /trips` `{title, starts_at, places}` | organiser | |
| `PATCH /trips/{id}` | organiser | Also `contacts`: organiser ids or emails |
| `POST /trips/{id}/cancel` | organiser | |
| `POST /trips/{id}/signup` `{guest_name?}` | member | Again to change the guest; `null` or `""` removes them |
| `POST /trips/{id}/dropout` `{guest_only?}` | member | |
| `POST /trips/{id}/accept` | member | |
| `GET /log` | organiser | `at`, `by`, `member`, `action`, `trip_id`, `details` |
| `GET /mail/failures` | organiser | |

Organisers add `member_id` to `signup`, `dropout` or `accept` to act for someone.

## Code

`club/bookings.py` holds the rules for places, waiting list and reminders. `trips.py` and
`members.py` handle their records, `web.py` the HTTP calls, `mail.py` the queue and sending.
