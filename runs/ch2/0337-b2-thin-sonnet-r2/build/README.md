# Walking club trips

The back end for signing up to club trips. Python 3.10 or later, standard library only.

```sh
PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py
python3 -m unittest discover tests      # end-to-end tests
```

The server listens on 127.0.0.1 only. To put it online, run it behind a web server
that provides HTTPS. Back up `DATA_DIR`: it holds `club.db` and `outbox/`.

**Email is not actually sent.** Each message is written to `DATA_DIR/outbox/` as JSON
(`to`, `subject`, `body`, `kind`). Something must still deliver those files before
members can log in.

## Settings (`config.json`, read at start-up)

| Setting | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | Club time, used in emails and for the reminder hour |
| `late_window_hours` | 24 | This close to the start, free places must be accepted |
| `reminder_days`, `reminder_hour` | 2, 9 | When the reminder goes |
| `empty_place_alert_hours` | 6 | When contacts hear about empty places |
| `club_contact` | first organiser | Gets that alert if a trip has no contacts. **Set this.** |

## Calls

JSON in and out. All but `/health` and the two login calls need
`Authorization: Bearer <session>`. Refusals are `4xx` with `{"error": "..."}`.

| Call | Who | Body |
|---|---|---|
| `POST /login/request` | anyone | `{"email"}` |
| `POST /login` | anyone | `{"token"}` |
| `GET /members` | organiser | |
| `POST /members` | organiser | `{"email", "name", "phone", "organiser"}` |
| `PATCH /members/{id}` | organiser | any of `name`, `phone`, `organiser` |
| `DELETE /members/{id}` | organiser | |
| `GET /trips` (`?past=true` for old ones too) | member | |
| `GET /trips/{id}` | member | |
| `POST /trips` | organiser | `{"title", "starts_at", "places"}` |
| `PATCH /trips/{id}` | organiser | any of `title`, `starts_at`, `places`, `contacts` (member ids) |
| `POST /trips/{id}/cancel` | organiser | |
| `POST /trips/{id}/signup` | member | `{}` or `{"guest_name"}` |
| `POST /trips/{id}/dropout` | member | `{}` |
| `POST /trips/{id}/accept` | member | `{}` |

Organisers add `member_id` to `signup`, `dropout` or `accept` to act for someone who phones.

## Rules

- A free place goes to the first person waiting. In the last 24 hours, everyone
  waiting who would fit is emailed instead, and the first to accept gets it.
  Someone signing up then, while others could take the place, joins the list and
  is asked to accept like the rest.
- A member and guest are one booking and take two places. If only one is free,
  the next single person gets it and the pair keeps its turn.
- To add or rename a guest, sign up again with `guest_name`; `null` removes them.
  A guest cannot be added when the trip is full.
- Cutting places removes nobody. New sign-ups wait until there is room.
- Organisers signing someone up to a full trip put them on the waiting list.
  To squeeze them in, raise `places` (others already waiting are ahead of them).
- Reminders go only to people with a place (at once if they get it late), and
  again if the start time changes.
- The empty-place alert goes once, from 6 hours before the start, including for a
  drop-out after that point.
- Members get email for their own bookings, and for a new title, new time or
  cancellation.
- Removed members are switched off, not deleted. Adding the same email again
  restores them.
- Members with a place see others going as "Mary O." (guests too). Phone numbers
  and full names are for organisers. Guests' phone numbers are not collected.
- No limit on how many trips a member can be on, including ones that overlap.
