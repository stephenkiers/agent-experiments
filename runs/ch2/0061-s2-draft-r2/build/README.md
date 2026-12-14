# Walking club trips: back end

Members sign up for trips with limited places, drop out and join waiting lists.
Organisers set up trips and see who is coming. Python 3.9 or later, standard
library only.

## Running it

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

It listens on 127.0.0.1 only, so put a web server with HTTPS in front of it.
`ORGANISER_EMAIL` is used on the very first start, to create the first organiser.

**No email is actually sent.** Each message is written as a JSON file (`to`,
`subject`, `body`, `kind`) in `DATA_DIR/outbox/`. Something else has to send them.
Login links point at `https://club.example/login` (see `club/mail.py`); change
that when the screens have a real address.

Back up `DATA_DIR`: `club.db` holds everything. Stop the service before copying it.

## Settings

Optional, in `DATA_DIR/config.json`, read at start-up. These are the defaults:

```json
{
  "timezone": "Europe/London",
  "late_window_hours": 24,
  "reminder_days": 2,
  "reminder_hour": 9,
  "empty_place_alert_hours": 6,
  "club_contact": ""
}
```

`club_contact` gets organisers' mail for a trip with no contacts. If it is empty,
the first organiser's address is used.

For testing, `DATA_DIR/now.txt` (for example `2027-05-01T08:00:00Z`) overrides
the clock. Never leave one in a live data folder.

## The rules

- A booking is a member and optionally one named guest. They get places together
  or wait together.
- Signing up for a full trip puts you on the waiting list. Dropping out and
  rejoining puts you at the back.
- Until the last 24 hours, free places go down the list automatically. A pair
  that doesn't fit is passed over but keeps its place in the queue.
- In the last 24 hours, everyone waiting is emailed and the first to accept gets
  the place. Newcomers can't jump ahead of someone who could use it, and nor can
  a guest added to an existing place.
- A waiting member can add a guest without losing their position.
- Reminders go at 09:00 two days before to those with a place, or at once to
  anyone who gets a place later. A new start time means a new reminder.
- Contacts are emailed about places still empty 6 hours before (once per trip),
  and when a place or guest is given up in the last 24 hours. Someone leaving the
  waiting list doesn't count.
- Cutting places never removes anyone. Nothing changes on a trip that has started
  or been cancelled.
- Removed members are switched off, not deleted, so past trips still show them.

## API, for whoever builds the screens

JSON in and out. Refusals are a 4xx with `{"error": "a message fit to show"}`.
Everything except `/health` and the two login calls needs
`Authorization: Bearer <session>`.

| Call | Who | Body / notes |
|---|---|---|
| `GET /health` | anyone | |
| `POST /login/request` | anyone | `{email}`. Same reply whether or not they're a member |
| `POST /login` | anyone | `{token}`. Link lasts 7 days, session 90 |
| `GET /members` | organiser | current members, with their ids |
| `POST /members` | organiser | `{email, name, phone, organiser}` |
| `DELETE /members/{id}` | organiser | |
| `GET /trips` | member | upcoming; `?past=true` includes past ones |
| `GET /trips/{id}` | member | |
| `POST /trips` | organiser | `{title, starts_at, places}` |
| `PATCH /trips/{id}` | organiser | `title`, `starts_at`, `places`, `contacts` (organiser ids) |
| `POST /trips/{id}/cancel` | organiser | can't be undone |
| `POST /trips/{id}/signup` | member | `{}` or `{guest_name}`; `""` removes the guest |
| `POST /trips/{id}/dropout` | member | `{}` |
| `POST /trips/{id}/accept` | member | `{}`; takes an offered place |

Organisers can add `member_id` to the last three to act for someone else.

A trip has `id`, `title`, `starts_at`, `places`, `places_taken`, `cancelled` and
`me`: `{status: "going" | "waiting" | "offered" | "none"}`, plus `position` when
waiting and `guest_name` if there is one. `GET /trips/{id}` also has:

- for organisers: `going` and `waiting` (`member_id`, `name`, `phone`,
  `guest_name` if any) and `contacts`;
- for a member with a place: `going`, as `[{"name": "Mary O."}]`.

## Code and tests

| File | What is in it |
|---|---|
| `club/bookings.py` | places, waiting list, timed emails: start here |
| `club/trips.py`, `club/members.py` | trips; members and logins |
| `club/mail.py` | the wording of every email |
| `club/api.py` | routes and permissions |
| `club/store.py` | database schema and outbox |

Run the tests with `python3 -m unittest -v`. They start real servers on local ports.
