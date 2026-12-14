# Garden claims

Back end for members to claim back what they spend on the garden. JSON over HTTP.
Python 3.9 or later, standard library only.

## Running it

    PORT=8000 DATA_DIR=data TREASURER_EMAIL=you@example.org python3 server.py

| Variable | Meaning |
|---|---|
| `PORT` | Port to listen on (127.0.0.1 only; put the web host's HTTPS proxy in front). |
| `DATA_DIR` | Where everything is kept. **Back this folder up**; it holds personal details. |
| `TREASURER_EMAIL` | The first treasurer. Only used on the very first start. |
| `MAIL_COMMAND` | Optional. Each email is given to this command as JSON on standard input. It is run without a shell. Failure (non-zero exit, or over 30 seconds) is retried every 60 seconds until it works. Unset: emails are written to `DATA_DIR/outbox/`. |

The first treasurer asks for a login link with their address, then adds everyone else.

## What is kept

- `DATA_DIR/garden.db` – the SQLite database, which is the real record.
- `DATA_DIR/claims/<number>.json` – one readable copy of each claim, with its history.
  It is rewritten from the database, so editing it changes nothing.
- `categories.txt` (beside `server.py`) – one category per line. Restart after editing.
  Claims already sent keep their old category name.

## The calls

Every call except health and the two login calls needs `Authorization: Bearer <session>`.
A refusal is `{"reason": "...", "field": "..."}` (`field` only when one input is at fault).

| Call | Who | Body |
|---|---|---|
| `GET /health` | anyone | |
| `POST /login/request` | anyone | `email` |
| `POST /login` | anyone | `token` |
| `POST /logout` | logged in | |
| `GET /members` | treasurer, examiner | |
| `POST /members` | treasurer | `email`, `name`, `treasurer`, `examiner` |
| `PATCH /members/{id}` | treasurer | any of the same four |
| `DELETE /members/{id}` | treasurer | |
| `POST /claims` | member, treasurer | `amount` or `miles`; `description`, `spent_on`, `category`, `receipt` |
| `GET /claims`, `GET /claims/{id}` | logged in (members see their own) | |
| `POST /claims/{id}/withdraw` | claimant | |
| `POST /claims/{id}/resubmit` | claimant | only what has changed |
| `POST /claims/{id}/approve` | another treasurer | |
| `POST /claims/{id}/reject` | another treasurer | `reason` |
| `POST /claims/{id}/paid` | another treasurer | `reference`, `paid_on` (optional) |
| `POST /claims/{id}/correct-payment` | another treasurer | `reference`, `paid_on` |
| `GET /categories` | logged in | |
| `GET /settings` | logged in | |
| `PUT /settings` | treasurer | any of the five settings |
| `GET /export/claims.csv` | treasurer, examiner | optional `?financial_year=2026` (April to March) |

"Another treasurer" means not the person whose claim it is.

A claim's history words are fixed. Correcting a payment adds a second `paid` entry whose
`details.changes` shows the old and new values; it does not mean the money went twice.

## The code

| File in `garden/` | What is in it |
|---|---|
| `web.py` | The calls, who may make them, start-up |
| `claims.py` | The claim rules |
| `members.py`, `auth.py` | People, roles, login links and sessions |
| `settings.py` | The five limits |
| `timed.py` | The 18:00 (UK) digest and the 10-day overdue reminder |
| `mail.py` | Outbox or `MAIL_COMMAND` |
| `export.py` | The CSV |
| `app.py`, `db.py`, `clock.py`, `fields.py` | Transactions, tables, time, input checking |

## Tests

    python3 -m unittest discover tests

They start the real server on a spare local port.
