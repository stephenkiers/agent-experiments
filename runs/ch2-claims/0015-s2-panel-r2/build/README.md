# Garden expense claims

The back end for members to claim back what they spent on the garden. Python 3.9
or later, standard library only.

    PORT=8000 DATA_DIR=./data TREASURER_EMAIL=you@example.org python3 server.py
    python3 -m unittest discover tests

It listens on 127.0.0.1 only. Put a web server with HTTPS in front of it.

## Running it

| Variable | Meaning |
|---|---|
| `PORT` | Port to listen on (default 8000). |
| `DATA_DIR` | Where everything is kept (default `data`). **Back this folder up.** |
| `TREASURER_EMAIL` | The first treasurer. Needed only on the very first start. |
| `MAIL_COMMAND` | If set, each mail is given to this shell command as JSON on standard input. Otherwise mails are written to `DATA_DIR/outbox/`. A failed command is retried every minute. |

`categories.txt` holds the categories, one per line. **Restart after editing it.**

## Rules

- A claim is `submitted`, then `approved` or `rejected`, then `paid`. Paid is final.
- A member may withdraw a `submitted` claim, or correct and resubmit a `rejected` one.
  An approved claim can still be rejected until it is paid.
- No treasurer can approve, or mark as paid, their own claim.
- Over `second_approval_over`, two different treasurers must approve. The limit is
  the one in force when each approval is given. An approval from someone who has since
  stopped being a treasurer no longer counts towards an undecided claim.
- A claim must be first sent within `claim_window_days` of the spending.
- The same member, amount, date and description is refused as a duplicate.
- Members see their own claims; treasurers and the examiner see all. The examiner
  changes nothing and cannot claim.
- Removed members cannot log in; their claims stay and can still be paid. Adding the
  same email again brings the same person back. There must always be one treasurer.
- Login links last 30 minutes, work once, and only the newest works (10 an hour at
  most). Sessions last 8 hours for treasurers, 30 days for others.
- At 18:00 UK time treasurers get one digest of undecided claims. A claim approved
  but unpaid for 10 days is chased once.

## API

JSON in and out. All but `/health` and the two `/login` calls need
`Authorization: Bearer <session>`. Refusals are 4xx with `{"error": "..."}`.

| Call | Who | Body |
|---|---|---|
| `POST /login/request` | anyone | `email` |
| `POST /login` | anyone | `token` |
| `POST /logout` | logged in | |
| `GET /members` | treasurer, examiner | |
| `POST /members` | treasurer | `email`, `name`, `treasurer`, `examiner` |
| `PATCH /members/{id}` | treasurer | any of the above |
| `DELETE /members/{id}` | treasurer | |
| `GET /categories`, `GET /settings` | logged in | |
| `PUT /settings` | treasurer | any of `receipt_from`, `second_approval_over`, `largest_claim`, `mileage_rate` (strings, pounds), `claim_window_days` |
| `GET /claims`, `GET /claims/{id}` | logged in | |
| `POST /claims` | not the examiner | `amount` (or `miles`), `description`, `spent_on`, `category`, `receipt` |
| `POST /claims/{id}/resubmit` | claim's owner | only the fields to change |
| `POST /claims/{id}/withdraw` | claim's owner | |
| `POST /claims/{id}/approve` | treasurer | |
| `POST /claims/{id}/reject` | treasurer | `reason` |
| `POST /claims/{id}/paid` | treasurer | `reference`, optional `paid_on` |
| `GET /export/claims.csv` | treasurer, examiner | optional `?year=2026` (spent 1 April 2026 to 31 March 2027) |

## Code

`garden/web.py` has the routes and permissions, `claims.py` the claim rules,
`members.py` people and logins, `settings.py` the limits, `timed.py` the scheduled
mail, `mail.py` delivery, `db.py` the tables.
