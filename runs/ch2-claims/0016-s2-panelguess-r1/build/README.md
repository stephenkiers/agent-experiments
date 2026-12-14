# Garden expense claims

The back end for members claiming back what they spent on the garden. JSON over
HTTP, Python 3.9 or later, standard library only.

## Running it

    PORT=8000 DATA_DIR=./data TREASURER_EMAIL=you@example.org python3 server.py

It listens on 127.0.0.1 only, so put the web host's HTTPS front end before it.

| Variable | Meaning |
|---|---|
| `PORT` | Port to listen on (required) |
| `DATA_DIR` | Where everything is kept (required). **Back this folder up.** |
| `TREASURER_EMAIL` | The first treasurer. Only used on the very first start. |
| `MAIL_COMMAND` | Shell command that gets each mail as JSON (`to`, `subject`, `body`, `kind`) on standard input. Exit 0 means sent; anything else is retried. Without it, mails are written to `DATA_DIR/outbox/`. |
| `LOGIN_URL` | Address put in login emails. Default `https://garden.example/login`. |

`categories.txt`, beside `server.py`, lists the categories, one per line. Restart
after editing it. Old claims keep the name they were sent with.

If `DATA_DIR/now.txt` exists it is used as the current time. It is for testing
only; never leave one on the live server.

## The calls

Send `Authorization: Bearer <session>` with everything except `/health` and the
two login calls. A refusal is a 4xx with `{"error": "..."}`, fit to show to the
person.

| Call | Who | Body |
|---|---|---|
| `GET /health` | anyone | |
| `POST /login/request` | anyone | `email` |
| `POST /login` | anyone | `token` |
| `POST /logout` | logged in | |
| `GET /members` | treasurer | |
| `POST /members` | treasurer | `email`, `name`, `treasurer`, `examiner` |
| `PATCH /members/{id}` | treasurer | any of the same four |
| `DELETE /members/{id}` | treasurer | |
| `GET /categories` | logged in | |
| `GET /claims`, `GET /claims/{id}` | logged in | members see only their own |
| `POST /claims` | member, treasurer | `amount` or `miles`; `description`, `spent_on`, `category`, `receipt` |
| `POST /claims/{id}/withdraw` | claimant | |
| `POST /claims/{id}/resubmit` | claimant | only the fields to change |
| `POST /claims/{id}/approve` | treasurer | |
| `POST /claims/{id}/reject` | treasurer | `reason` |
| `POST /claims/{id}/paid` | treasurer | `reference`, `paid_on` (default today) |
| `GET /settings` | treasurer, examiner | |
| `PUT /settings` | treasurer | any of the settings below |
| `GET /export/claims.csv` | treasurer, examiner | `?year=2026` for April 2026 to March 2027 |

A claim also carries `member_name`, `submitted_at`, `reason`, `paid_on`,
`reference`, `approvals` and `history`.

Settings (starting values): `receipt_from` "10.00", `second_approval_over`
"100.00", `largest_claim` "500.00", `claim_window_days` 60, `mileage_rate`
"0.45".

**For whoever builds the screens:** a payment reference and date cannot be
corrected once saved, so ask the treasurer to check them before sending.

## The rules

- `submitted` → `approved` → `paid`. A claim can be `rejected` until it is paid,
  then corrected and resubmitted. A `submitted` claim can be `withdrawn`.
- No treasurer can approve, reject or pay their own claim. If there aren't enough
  others, it waits until one is appointed.
- Over `second_approval_over`, two different treasurers must approve.
- The examiner reads everything and changes nothing.
- The last treasurer cannot be removed or demoted.
- Each day at 18:00 UK time treasurers get a list of undecided claims. A claim
  still unpaid 10 days after approval gets one reminder.
- Nothing is ever deleted automatically.

## Finding your way around the code

| File | What is in it |
|---|---|
| `garden/web.py` | The list of calls and who may make each |
| `garden/claims.py` | Claim rules |
| `garden/accounts.py` | Members, login, sessions |
| `garden/settings.py` | Changeable limits |
| `garden/schedule.py` | Daily digest and overdue reminder |
| `garden/mail.py` | Email wording and delivery |
| `garden/export.py` | CSV |
| `garden/fields.py` | Checking input; money is whole pence |
| `garden/db.py` | Database layout |

Tests: `python3 -m unittest discover tests`. The database is created on first
start; there is no migration tool, so a change to `db.py` needs any new columns
adding to an existing `claims.db` by hand.
