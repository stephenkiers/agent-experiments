# Garden expense claims

The back end for members to claim back what they spend on the garden. Python 3 standard library
only; nothing to install.

## Running it

    TREASURER_EMAIL=you@example.org PORT=8000 DATA_DIR=data python3 server.py

| Variable | Meaning | Default |
|---|---|---|
| `TREASURER_EMAIL` | The first treasurer. Needed on the first start only; ignored afterwards. | none |
| `PORT` | Port to listen on, on 127.0.0.1. | 8000 |
| `DATA_DIR` | Where everything is kept. | `data` |

Tests: `python3 -m unittest discover tests`

## Before real use

- **Email is not actually sent.** Each message is written to `DATA_DIR/outbox/`. Something needs
  to deliver those files (or `garden/mail.py` needs to talk to a mail server).
- **Put it behind HTTPS.** It only listens on this machine, so run a web server in front of it.
- **Add a second treasurer.** Nobody can approve their own claim.
- **Back up `DATA_DIR`.** It holds the whole record. Copy it while the server is stopped.
  Login links sit in the outbox in plain text, so keep it private and clear out old mail.

## Rules

- A claim goes `submitted` → `approved` → `paid`, or `submitted` → `rejected`. Nothing else is
  allowed, and a decision cannot be undone. A rejected claim can be sent in again as a new one.
- Members see only their own claims. Treasurers see all of them.
- A treasurer cannot approve or reject their own claim. They can mark it paid once someone else
  has approved it.
- A rejection needs a reason, which is emailed to the member.
- Amounts are more than £0 and at most £10,000. The spending date cannot be in the future.
- Treasurers are emailed when a claim comes in; the member is emailed when it is approved, turned
  down or paid.
- Login links work once and last 30 minutes. Sessions last 30 days. A member can have at most
  five unused links at a time.
- Removing a member logs them out and stops them logging in. Their claims stay, and can still be
  decided and paid. Adding the same email again brings the same member back.
- The only treasurer cannot be removed.
- To make an existing member a treasurer (or stop them being one), remove them and add them again
  with the `treasurer` value you want. Their id and claims are kept.

## API

Bodies are JSON. Refusals have a 4xx status and `{"error": "..."}`. Apart from health and logging
in, send `Authorization: Bearer <session>`.

| Call | Who | Body |
|---|---|---|
| `GET /health` | anyone | |
| `POST /login/request` | anyone | `{"email"}` |
| `POST /login` | anyone | `{"token"}` → `{"session", "member_id", "treasurer"}` |
| `POST /logout` | member | |
| `GET /members` | treasurer | |
| `POST /members` | treasurer | `{"email", "name", "treasurer"}` |
| `DELETE /members/{id}` | treasurer | |
| `POST /claims` | member | `{"amount": "12.50", "description", "spent_on": "2027-01-09"}` |
| `GET /claims`, `GET /claims/{id}` | member | |
| `POST /claims/{id}/approve` | treasurer | |
| `POST /claims/{id}/reject` | treasurer | `{"reason"}` |
| `POST /claims/{id}/paid` | treasurer | |

The login email links to `https://garden.example/login?token=...`. The screens should serve that
page and `POST` the token to `/login`. Change `LINK` in `garden/auth.py` to the real address.

## Code

| File | What is in it |
|---|---|
| `server.py` | Start-up |
| `garden/web.py` | Routes, permissions, JSON |
| `garden/auth.py` | Login links and sessions |
| `garden/members.py`, `garden/claims.py` | The rules above |
| `garden/validate.py` | Input checks |
| `garden/db.py`, `garden/mail.py`, `garden/clock.py` | Storage, email, time |
