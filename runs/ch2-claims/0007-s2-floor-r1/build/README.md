# Garden claims

Back end for members to claim back what they spend on the garden. Python 3, standard library only.

    PORT=8000 DATA_DIR=data TREASURER_EMAIL=you@example.org python3 server.py
    python3 -m unittest          # tests

`TREASURER_EMAIL` is used only on the very first start, to create the first treasurer.

## API

JSON in and out. Errors are `{"error": "..."}` with a 4xx status. Apart from `/health` and the two
login calls, send `Authorization: Bearer <session>`.

| Call | Who | Body |
|---|---|---|
| `GET /health` | anyone | |
| `POST /login/request` | anyone | `{"email"}` |
| `POST /login` | anyone | `{"token"}` |
| `POST /logout` | member | |
| `GET /members` | treasurer | |
| `POST /members` | treasurer | `{"email", "name", "treasurer"}` |
| `DELETE /members/{id}` | treasurer | |
| `POST /claims` | member | `{"amount": "12.50", "description", "spent_on": "2027-01-09"}` |
| `GET /claims`, `GET /claims/{id}` | member: own; treasurer: all | |
| `POST /claims/{id}/approve`, `/paid` | treasurer | `{}` |
| `POST /claims/{id}/reject` | treasurer | `{"reason"}` |

Claims also carry `submitted_at`, `decided_at`, `decided_by`, `rejection_reason`, `paid_at` and
`paid_by` (member ids), which are `null` until they apply.

## Rules worth knowing

These were decided while building; change them if the group wants otherwise.

- **Have two treasurers.** Nobody can approve or reject their own claim, so with only one, that
  treasurer's claims wait until a second is added. (Marking your own approved claim paid is allowed.)
- Members see only their own claims.
- Login links work once, for 30 minutes. Sessions last 30 days.
- A claim goes `submitted` → `approved` → `paid`, or `submitted` → `rejected`. There is no undo or
  edit; a member sends a new claim instead.
- Amounts are over £0 and at most £100,000. The spending date cannot be in the future.
- Removing a member stops them logging in but keeps their claims, which can still be decided and
  paid. Adding the same email again restores them.
- To make an existing member a treasurer, remove them and add them again with `"treasurer": true`.
- You cannot remove yourself, so there is always a treasurer.
- Treasurers are not emailed about new claims; they need to check the list.

## Before real use

- **Email is not really sent.** Messages are written to `DATA_DIR/outbox/`. Connect a mail service
  in `garden/mail.py`, and clear out old files: they contain login links.
- The server listens on 127.0.0.1 only. Put an HTTPS web server in front of it.
- Nothing limits how often a login link can be requested; do that in the web server.
- Back up `DATA_DIR/garden.db`.

## Layout

`garden/web.py` (routes and HTTP), `auth.py`, `members.py`, `claims.py`, `validation.py`,
`store.py` (database schema), `mail.py`, `clock.py`.
