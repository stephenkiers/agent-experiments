# Trip sign-up for a walking club

The back end only: JSON over HTTP, Python 3.9 or later, standard library only.

```sh
PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py
python3 -m unittest          # tests; they need no network port
```

It listens on `127.0.0.1` only. To serve members, put a web server with HTTPS in front of it.

**Before going live:** mail is only *written* to `DATA_DIR/outbox/` until you
provide a sender (see `MAIL_SENDER`), and the login link points at the
placeholder `https://club.example/login` (`LOGIN_LINK` in `club/mail.py`).

## Settings (environment)

| Name | Meaning |
|---|---|
| `PORT`, `DATA_DIR` | Required. |
| `ORGANISER_EMAIL` | The first organiser. Their name is taken from the address. |
| `AUTH=header` | Trust the `X-Member-Email` header instead of emailing links. Only safe if nothing but your sign-on service can reach the server: anyone who can is able to claim to be anybody. |
| `MAIL_SENDER` | An importable Python module with `send(message)`. `message` has `id`, `to`, `subject`, `body`, `kind`, `reply_to`. Raise an exception if sending fails. |
| `IMPORT_FILE` | A file saved from `GET /export`, loaded if `DATA_DIR` has no data yet. |

## The club's values: `DATA_DIR/config.json`

Every key is optional. It is read at start; a mistake stops the server with a message.

```json
{"club_name": "Walking Club", "timezone": "Europe/London", "reminder_days": 2,
 "reminder_hour": 9, "late_window_hours": 24, "guest_limit": 1,
 "empty_place_alert_hours": 6, "claim_hours": 24, "club_contact": "secretary@example.org"}
```

`guest_limit` is 0 or 1. If `club_contact` is absent, `ORGANISER_EMAIL` is used.

## Email wording: `templates/`

One file per kind of mail: a `Subject:` line, a blank line, the text. Words such as
`$name` or `$trip_title` are filled in (the full list is `KINDS` in `club/mail.py`).
Write `$$` for a dollar sign. Restart after editing. A mistake stops the server
with a message.

## Calls

All but the first three need `Authorization: Bearer <session>`. Refusals carry a
`message` that can be shown to the member as it is.

| Call | Who | Notes |
|---|---|---|
| `GET /health` | anyone | |
| `POST /login/request` `{"email"}` | anyone | Same reply for members and strangers; 3 links an hour. |
| `POST /login` `{"token"}` | anyone | Link lasts 7 days, session 90. |
| `GET /trips` | member | Soonest first. Add `?include_past=true` for trips that have started. |
| `GET /trips/{id}` | member | `me` is `going`, `waiting` (with `position`), `offered` or `none`. Organisers also get `contacts`, `going`, `waiting`. |
| `POST /trips/{id}/signup` `{"guest_name"?}` | member | Send again with a guest's name to add one. |
| `POST /trips/{id}/dropout` `{}` | member | The guest leaves too. |
| `POST /trips/{id}/accept` `{}` | member | Take an offered place. |
| `POST /trips` `{"title","starts_at","places"}` | organiser | A time with no offset is club time. |
| `PATCH /trips/{id}` | organiser | `title`, `starts_at`, `places`, `contacts` (organiser ids). |
| `POST /trips/{id}/cancel` | organiser | |
| `GET /members` | organiser | Includes former members (`active: false`). |
| `POST /members` `{"email","name","phone","organiser"}` | organiser | Adding a former member brings them back. |
| `DELETE /members/{id}` | organiser | Switches them off; history is kept. |
| `GET /log`, `GET /mail/failures`, `GET /export` | organiser | |

Organisers may add `member_id` to `signup`, `dropout` and `accept` to act for someone.

## How places work

- A freed place goes to the first person waiting who fits. A member with a guest
  needs two, so someone alone may go ahead of them.
- If one place is free and only pairs are waiting, each is offered it in turn for
  `claim_hours`, to take without the guest.
- In the last `late_window_hours`, nothing is automatic: everyone waiting is told
  and the first to accept gets it.
- Cutting places removes nobody. Nothing changes once a trip has started.

## Where things are

| File | What is in it |
|---|---|
| `club/places.py` | The waiting list, offers, reminders and alerts. Start here. |
| `club/trips.py`, `club/members.py` | What each request does. |
| `club/views.py` | Who is shown what. |
| `club/api.py` | Routes and HTTP. |
| `club/auth.py`, `club/mail.py`, `club/postbox.py` | Logging in and email. |
| `club/store.py`, `club/transfer.py` | The data file, export and import. |

## Looking after it

- Everything is in `DATA_DIR/state.json`. Back up the whole folder. Run one server per folder.
- To move elsewhere, save `GET /export`, and copy `config.json` and `templates/`
  too. The export holds names and phone numbers, so keep it private.
- Timed work runs a few times a second. After a stop, anything overdue for a trip
  that has not started is done at the next start, once.
- A failed email is listed at `GET /mail/failures` and is not retried. Login links
  are removed from that list.
- `DATA_DIR/now.txt`, if present, replaces the current time. It is for testing;
  never leave one in a live folder.
