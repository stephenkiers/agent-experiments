# Walking club trips service

The back end for trip sign-ups: members log in with an emailed link, sign up, drop out and
wait for places. Organisers set trips up and see who's coming. It uses only the Python 3
standard library.

```
PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py
python3 -m unittest discover tests        # end-to-end tests
```

- All data is kept in `DATA_DIR/state.json`, which is rewritten atomically after each change.
- Outgoing emails go to `DATA_DIR/outbox/`, one JSON file each (`to`, `subject`, `body`, `kind`, `sent_at`).
- If `DATA_DIR/now.txt` exists, the time in it is "now". It is reread every time.
- A background thread checks every 0.25 s for reminders and alerts that are due.

## Layout

| File | What it does |
|---|---|
| `server.py` | Entry point: builds the service and serves HTTP on 127.0.0.1:`PORT`. |
| `club/app.py` | Wiring: builds the service from the environment and starts the scheduler. |
| `club/api.py` | The route table and the JSON request/reply handling. |
| `club/service.py` | **All the club's rules.** Start here. |
| `club/store.py` | Locking, saving, rollback and the outbox. |
| `club/config.py` | Settings and their defaults. |
| `club/timeutil.py` | Time parsing and formatting, and the `now.txt` clock. |

## Settings

Defaults are in `club/config.py`. Settings in `config.json` (next to `server.py`) override them,
and settings in `DATA_DIR/config.json` override both.

| Setting | Default | Meaning |
|---|---|---|
| `late_window_hours` | 24 | In this window before the start, nobody is moved up automatically (see below). |
| `reminder_days`, `reminder_hour` | 2, 9 | Reminders go out this many days before the trip, at this hour in club time. |
| `empty_place_alert_hours` | 6 | If a place is empty this many hours before the start, the trip's contacts are emailed. This happens once per trip. |
| `timezone` | Europe/London | Club time, used for reminders and for times in emails (24-hour HH:MM). |
| `club_contact` | `ORGANISER_EMAIL` | Organiser mail goes here when a trip has no contacts. |
| `club_name`, `login_url` | | Used in email text and in the login link. |
| `login_link_days`, `session_days` | 7, 90 | How long login links and sessions last. Login links can be used more than once. |

## API

Bodies are JSON. Errors are a 4xx status with `{"error": "..."}`. Every call except
`/health` and `/login*` needs `Authorization: Bearer <session>`.

| Call | Who | Notes |
|---|---|---|
| `GET /health` | anyone | |
| `POST /login/request` `{email}` | anyone | Always 200, so nobody can use it to find out who is a member. |
| `POST /login` `{token}` | anyone | → `{session, member_id, organiser, expires_at}` |
| `POST /logout` | logged in | Ends this session. |
| `GET /me` | logged in | Your own member record. |
| `GET /members[?include_removed=true]` | organiser | |
| `POST /members` `{email, name, phone, organiser}` | organiser | 201 `{id}`. Re-adding a removed member's email switches them back on with the same id. |
| `POST /members/import` `{members: [...]}` | organiser | Bulk add. → `{created: [...], skipped: [{row, reason}]}` |
| `GET /members/{id}` | organiser, or self | |
| `PATCH /members/{id}` | organiser (any field), or self (`name`, `phone`) | |
| `DELETE /members/{id}` | organiser | Switches the member off (see below). |
| `POST /trips` `{title, starts_at, places, description?, meeting_point?, contacts?}` | organiser | 201 `{id}`. `contacts` defaults to the creator. |
| `PATCH /trips/{id}` | organiser | Any of the fields above. |
| `POST /trips/{id}/cancel` | organiser | |
| `GET /trips[?include_past=true]` | logged in | Trips that haven't started (cancelled ones included), soonest first. |
| `GET /trips/{id}` | logged in | |
| `POST /trips/{id}/signup` `{guest_name?, member_id?}` | member | → `{status: "going"}` or `{status: "waiting", position}`. Repeat with `guest_name` to add or rename a guest. |
| `POST /trips/{id}/dropout` `{guest_only?, member_id?}` | member | `guest_only: true` removes just the guest. |
| `POST /trips/{id}/accept` `{member_id?}` | member | Takes a free place offered during the late window. |

Only organisers may send `member_id`, to act for a member who phoned in. That member is
emailed.

**What a trip shows.** Everyone sees `id, title, starts_at, places, places_taken,
waiting_count, cancelled, started, description, meeting_point`, plus `me` (your own
`status`, `position` and `guest_name`).

- **Organisers** also see `going` and `waiting` (in order) as `{member_id, name, phone, guest_name}`, plus `contacts`.
- **Members who have a place** see `going` as `[{"name": "Mary O."}, {"name": "Tom B.", "guest_of": "Mary O."}]`.
- **Everyone else** sees only the counts. Phone numbers appear only in organiser views.

## The rules

- **Moving people up.** Outside the late window, a freed place goes automatically to the
  first person waiting whose booking fits. That person is emailed (`moved_up`). A member and
  their guest are one booking. If only one place is free, a waiting pair keeps its spot at the
  front and the place goes to the next single person.
- **Late window** (the last `late_window_hours`). Nobody is moved up automatically. Everyone
  waiting whose booking fits is emailed (`place_free`), and the first to `accept` gets the
  place. Free places in this window are first come, first served, so a new sign-up also takes
  one straight away. The trip's contacts are emailed about drop-outs in this window
  (`late_dropout`).
- **Sign-ups and drop-outs** are open until the trip starts. Signing up again after dropping
  out puts you at the back of the queue. You can't add a guest to a full trip; the request is
  refused and your own place stays as it was. Organisers follow the same rules when they sign
  someone up. To squeeze someone in, raise `places`.
- **Places.** Reducing `places` below the number going leaves the trip over-full. Nobody is
  removed. Increasing `places` moves people up.
- **Reminders** go out at `reminder_days`/`reminder_hour` club time, and only to people with a
  place. Anyone who gets a place after that time is reminded at once, one time only. If the
  start time moves, everyone booked is emailed (`trip_changed`). If the new reminder time is
  still in the future, everyone going will be reminded again then.
- **Empty-place alert** (`empty_place`). This goes to the trip's contacts the first time a place
  is empty within `empty_place_alert_hours` of the start, even if people are waiting. It is sent
  once per trip, or once again if the start time is moved later.
- **Cancelling** a trip emails everyone going or waiting. The trip stays in the list with
  `cancelled: true`.
- **Other emails.** Changes to the time or meeting point email everyone booked. Changes to the
  title, description or places don't send an email. Members get a confirmation (`booking`) for
  every sign-up, drop-out or guest change, whether they made it or an organiser did.
- **Removing a member** logs them out and stops them logging in. It also removes them from
  trip contact lists and frees their places on trips that haven't started (people waiting move
  up as usual). Past trips keep their name and phone for the club's history. The last
  organiser cannot be removed or demoted.
- **No limits** on overlapping trips or on how many trips one member can be on at once.
  Organisers can sign up like anyone else.
