# Contract

The tests talk to the server only through what is written here. Anything this file does not state
is yours to decide, or to ask about.

## Starting

- `python3 server.py` from the repository root. Python 3 standard library only.
- `PORT`: the port to listen on, on 127.0.0.1.
- `DATA_DIR`: everything the server saves goes under this folder. It may not exist yet.
- `ORGANISER_EMAIL`: the email address of the club's first organiser. That person exists as an
  organiser from the first start.
- `GET /health` answers 200 once the server is ready.

## General

- Request and reply bodies are JSON. A call that is refused gets a 4xx status and a JSON body.
- Times sent by the tests are ISO 8601 in UTC, for example `2027-05-01T08:00:00Z`.
- **Clock.** If `DATA_DIR/now.txt` exists, the time written in it (same format) is the current time,
  and it is read afresh whenever the time is needed. The tests move the clock by rewriting this file.
- **Timed work.** Anything the server does at a set time (a reminder, for example) must happen within
  2 seconds of the clock reaching that time, without any request being made.
- **Mail.** Each outgoing email is one JSON file in `DATA_DIR/outbox/` with `to` (one address),
  `subject`, `body` and `kind`. `kind` is `"login"` for a login link, `"reminder"` for a reminder
  before a trip, and any other word you choose for anything else.

## Logging in

| Call | Body | Reply |
|---|---|---|
| `POST /login/request` | `{"email": "..."}` | 200. The email that is sent has a link in its body of the form `https://club.example/login?token=<token>`. |
| `POST /login` | `{"token": "<token>"}` | 200 `{"session": "...", "member_id": ..., "organiser": true or false}` |

Every other call carries `Authorization: Bearer <session>`.

## Members

| Call | Who | Body | Reply |
|---|---|---|---|
| `POST /members` | organiser | `{"email", "name", "phone", "organiser": false}` | 201 `{"id": ...}` |
| `DELETE /members/{id}` | organiser | | 200 |

## Trips

| Call | Who | Body | Reply |
|---|---|---|---|
| `POST /trips` | organiser | `{"title", "starts_at", "places"}` | 201 `{"id": ...}` |
| `PATCH /trips/{id}` | organiser | any of `title`, `starts_at`, `places` | 200 |
| `POST /trips/{id}/cancel` | organiser | | 200 |
| `GET /trips` | anyone logged in | | 200 `{"trips": [ ... ]}` |
| `GET /trips/{id}` | anyone logged in | | 200, the trip |
| `POST /trips/{id}/signup` | member | `{}` | 200 `{"status": "going"}` or `{"status": "waiting", "position": 1}` |
| `POST /trips/{id}/dropout` | member | `{}` | 200 |

A trip, wherever it is returned, has `id`, `title`, `starts_at`, `places` and `places_taken`.

`GET /trips/{id}` asked by an organiser also has:

- `going`: the people with a place, each `{"member_id", "name", "phone"}`;
- `waiting`: the people waiting, in order, each `{"member_id", "name", "phone"}`.

## My trips

`GET /me/trips` (any member) answers 200 `{"trips": [...]}`: the trips the caller has a booking on
that have not started and are not cancelled, soonest first. Each has `id`, `title`, `starts_at`,
`meeting_point` and `status` (`going`, `waiting` or `offered`); when not `going` it also has
`position`, counted from 1.
