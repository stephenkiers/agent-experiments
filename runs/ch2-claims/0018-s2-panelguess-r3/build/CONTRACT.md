# Contract

The tests talk to the server only through what is written here. Anything this file does not state
is yours to decide, or to ask about.

## Starting

- `python3 server.py` from the repository root. Python 3 standard library only.
- `PORT`: the port to listen on, on 127.0.0.1.
- `DATA_DIR`: everything the server saves goes under this folder. It may not exist yet.
- `TREASURER_EMAIL`: the email address of the group's first treasurer. That person exists as a
  treasurer from the first start.
- `GET /health` answers 200 once the server is ready.

## General

- Request and reply bodies are JSON. A call that is refused gets a 4xx status and a JSON body.
- A call with no session, or a session that is no longer good, gets 401.
- A call may carry fields you do not use. Do not refuse a call for that.
- Dates are written `2027-01-09`. Times are ISO 8601 in UTC, for example `2027-01-10T12:00:00Z`.
- **Clock.** If `DATA_DIR/now.txt` exists, the time written in it (same format) is the current time,
  and it is read afresh whenever the time is needed. The tests move the clock by rewriting this file.
- **Timed work.** Anything the server does at a set time must happen within 2 seconds of the clock
  reaching that time, without any request being made.
- **Mail.** Each outgoing email is one JSON file in `DATA_DIR/outbox/` with `to` (one address),
  `subject`, `body` and `kind`. `kind` is `"login"` for a login link, `"approved"` when a member is
  told a claim was approved, `"rejected"` when they are told it was turned down, `"paid"` when they
  are told it was paid, and any other word you choose for anything else.

## Logging in

| Call | Body | Reply |
|---|---|---|
| `POST /login/request` | `{"email": "..."}` | 200. The email that is sent has a link in its body of the form `https://garden.example/login?token=<token>`. |
| `POST /login` | `{"token": "<token>"}` | 200 `{"session": "...", "member_id": ..., "treasurer": true or false}` |

Every other call carries `Authorization: Bearer <session>`.

## Members

| Call | Who | Body | Reply |
|---|---|---|---|
| `POST /members` | treasurer | `{"email", "name", "treasurer": false}` | 201 `{"id": ...}` |
| `DELETE /members/{id}` | treasurer | | 200 |

## Claims

| Call | Who | Body | Reply |
|---|---|---|---|
| `POST /claims` | member | `{"amount", "description", "spent_on"}` | 201 `{"id": ...}` |
| `GET /claims` | anyone logged in | | 200 `{"claims": [ ... ]}` |
| `GET /claims/{id}` | anyone logged in | | 200, the claim |
| `POST /claims/{id}/approve` | treasurer | `{}` | 200 |
| `POST /claims/{id}/reject` | treasurer | `{"reason": "..."}` | 200 |
| `POST /claims/{id}/paid` | treasurer | `{}` | 200 |

A treasurer is a member too and can send in claims.

`amount` is sent as a string in pounds, for example `"12.50"`. `spent_on` is the date the money was
spent.

A claim, wherever it is returned, has:

- `id`: the value `POST /claims` gave back. The tests use it in the path as it stands;
- `member_id`: whose claim it is;
- `amount`: pounds as a string with two decimals, for example `"12.50"`;
- `description` and `spent_on`, as sent;
- `status`: `"submitted"` when it comes in, then `"approved"` or `"rejected"`, and `"paid"` once it
  has been marked paid.
