# Garden expenses

Members claim back what they spent on the garden; treasurers approve, reject
and mark claims paid. This is the back end only (JSON over HTTP).

## Running it

Needs Python 3.9 or later with the system's time zone data (for UK time).
Nothing to install.

    PORT=8000 DATA_DIR=./data TREASURER_EMAIL=you@example.org python3 server.py

| Variable | Meaning |
|---|---|
| `PORT` | Port to listen on (127.0.0.1 only; put a web server in front for HTTPS) |
| `DATA_DIR` | Where everything is kept. **Back up this folder.** |
| `TREASURER_EMAIL` | Required. On the very first start this person is made a treasurer |
| `MAIL_COMMAND` | Optional. A command given each mail as JSON (`to`, `subject`, `body`, `kind`) on standard input; non-zero exit means "try again". Without it, mail is written to `DATA_DIR/outbox/` |

`categories.txt`, beside `server.py`, lists the claim categories, one per line.
Restart after editing it. The money limits and day counts are changed while
running, with `PUT /settings`.

## What is in DATA_DIR

- `garden.db` - the real record (SQLite).
- `claims/<number>.json` - a readable copy of each claim. Editing these changes
  nothing; they are rewritten from the database.
- `outbox/` - mail, when `MAIL_COMMAND` is not set.

## Calls

All but the first two logging-in calls and `/health` need
`Authorization: Bearer <session>`. A refusal is `{"reason": ..., "field": ...}`.

| Call | Who |
|---|---|
| `POST /login/request {email}`, `POST /login {token}`, `GET /health` | anyone |
| `POST /logout` | logged in |
| `GET /claims[?status=]`, `GET /claims/{id}` | logged in (members see only their own) |
| `POST /claims`, `POST /claims/{id}/withdraw`, `POST /claims/{id}/resubmit` | members and treasurers |
| `POST /claims/{id}/approve`, `/reject {reason}`, `/paid {reference, paid_on?}` | treasurers |
| `POST /members {email, name, treasurer?, examiner?}`, `DELETE /members/{id}` | treasurers |
| `GET /settings`, `GET /categories` | logged in |
| `PUT /settings` | treasurers |
| `GET /summary`, `GET /export/claims.csv` | treasurers and examiner |

## The code

| File in `garden/` | What it holds |
|---|---|
| `claims.py` | The rules for claims. Start here |
| `web.py` | HTTP, and the table of who may call what |
| `auth.py`, `members.py`, `settings.py`, `categories.py`, `reports.py` | What their names say |
| `jobs.py` | 18:00 digest and 10-day overdue reminder |
| `mailer.py`, `messages.py` | Sending mail (with retries), and its wording |
| `claim_store.py`, `db.py`, `files.py` | Storage |
| `clock.py`, `money.py`, `validate.py` | Time (`DATA_DIR/now.txt` overrides it), pence, input checks |

Tests (they start real servers on local ports):

    python3 -m unittest discover -s tests

## Choices worth knowing about

- Sending a rejected claim again does not re-apply the 60 day limit, even if
  the spend date is changed. It is refused if it now matches another live claim.
- Any logged-in person can read the settings. The examiner cannot send claims.
- Adding a removed member's address again brings back the same member.
- The first treasurer is named "Treasurer".
- A login mail still waiting to be sent is dropped if a newer link is asked for.
- If the server stops between `MAIL_COMMAND` succeeding and that being recorded,
  that one mail is sent again.
