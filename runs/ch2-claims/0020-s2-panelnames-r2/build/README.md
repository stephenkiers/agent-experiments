# Garden expense claims (back end)

Members send in claims, treasurers approve or turn them down and mark them paid, and people get
emails as things happen. Python 3.10 or later, standard library only.

    PORT=8000 DATA_DIR=./data TREASURER_EMAIL=you@example.org python3 server.py

It listens on 127.0.0.1 only. To reach it from elsewhere, put a web server with HTTPS in front.

## Settings for whoever hosts it

| Environment variable | Meaning |
|---|---|
| `PORT` | Port to listen on (required) |
| `DATA_DIR` | Folder for all data (required). Back this folder up; it holds `garden.db`. |
| `TREASURER_EMAIL` | The first treasurer. Only used on the very first start. |
| `SITE_URL` | Website in login links. Default `https://garden.example`. |
| `MAIL_COMMAND` | Program (and arguments, no shell) given each email as JSON on standard input; exit code 0 means sent. It is stopped after 30 seconds and retried. Without it, emails are written to `DATA_DIR/outbox/`. |

`categories.txt`, beside `server.py`, lists the claim categories, one per line. Restart the server
after editing it. `other` is always accepted.

A file `DATA_DIR/now.txt` overrides the clock. It is for testing; never leave one on the live
service.

## Calls

Every call except `/health`, `/login/request` and `/login` needs `Authorization: Bearer <session>`.
T = treasurer, E = examiner. A treasurer is also a member.

| Call | Who | Body |
|---|---|---|
| `GET /health` | anyone | |
| `POST /login/request` | anyone | `email` |
| `POST /login` | anyone | `token` |
| `POST /logout` | logged in | |
| `GET /members` | T | |
| `POST /members` | T | `email`, `name`, `treasurer`, `examiner` |
| `PATCH /members/{id}` | T | any of the above |
| `DELETE /members/{id}` | T | |
| `POST /claims` | members, not E | `amount` or `miles`, `description`, `spent_on`, `category`, `receipt` |
| `GET /claims`, `GET /claims/{id}` | logged in (members see only their own) | |
| `POST /claims/{id}/approve` | T, not own claim | |
| `POST /claims/{id}/reject` | T, not own claim | `reason` |
| `POST /claims/{id}/paid` | T, not own claim | `reference`, optional `paid_on` |
| `POST /claims/{id}/withdraw` | claimant | |
| `POST /claims/{id}/resubmit` | claimant | only what has changed |
| `GET /settings` | T, E | |
| `PUT /settings` | T | any of `receipt_from`, `second_approval_over`, `largest_claim`, `mileage_rate` (strings like `"12.50"`), `claim_window_days` (number) |
| `GET /export/claims.csv` | T, E | |

A refused call returns `{"reason": "...", "field": "..."}`. `reason` can be shown to the person;
`field` is there when one input is at fault. A duplicate claim also has `duplicate_of`.

## Rules worth knowing

- A claim over `second_approval_over` needs two different treasurers. The limit is read at each
  approval.
- Claims of `receipt_from` or more must say where the receipt is. Mileage claims need none.
- Claims must be sent within `claim_window_days` of spending, counted in UK dates.
- At 18:00 UK time each treasurer gets a list of claims waiting. A claim still unpaid 10 days after
  approval is mentioned to each treasurer once. Anything missed while the server was off is sent
  when it starts.
- Login links last 30 minutes, work once, and only the newest works. At most 5 an hour.
- Sessions last 30 days for members, 8 hours for treasurers and the examiner.
- Nothing is ever deleted automatically. Removed members' claims stay and can still be paid.

## The code

`server.py` starts `garden/app.py`. `web.py` handles HTTP and says who may call what; `claims.py`,
`members.py`, `settings.py` and `auth.py` hold the rules; `scheduled.py` does the timed emails;
`mail.py` delivers them; `db.py` has the database tables.

## Tests

    python3 -m unittest discover tests

They start real servers on local ports.
