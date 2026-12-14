# Garden expense claims

The back end for members to claim what they spent on the garden, and for
treasurers to approve, reject and pay those claims. Python 3.9 or later, standard
library only (it uses the system time zone database for UK time).

## Running it

    PORT=8000 DATA_DIR=./data TREASURER_EMAIL=you@example.org python3 server.py

| Variable | Meaning |
|---|---|
| `PORT` | Port to listen on, on 127.0.0.1. Put a web server with HTTPS in front of it. |
| `DATA_DIR` | Where everything is saved. **Back this folder up.** |
| `TREASURER_EMAIL` | The first treasurer. Only used when the database is new. |
| `MAIL_COMMAND` | Optional. Run once per email with `{to, subject, body, kind}` as JSON on standard input. It is run by the shell. A non-zero exit or 30s timeout is retried. Without it, mail is written to `DATA_DIR/outbox/`. |

`categories.txt` holds the claim categories, one per line. Treasurers edit it;
**restart the server** afterwards. `other` is always accepted.

## Calls

Bodies are JSON. Every call except `/health` and the two login calls needs
`Authorization: Bearer <session>`. A refusal is a 4xx with `{"error": "..."}`,
written to be shown to the person.

| Call | Who | Body |
|---|---|---|
| `POST /login/request` | anyone | `email` |
| `POST /login` | anyone | `token` |
| `POST /logout` | logged in | |
| `GET /members` | treasurer | |
| `POST /members` | treasurer | `email`, `name`, optional `treasurer`, `examiner` |
| `PATCH /members/{id}` | treasurer | any of `email`, `name`, `treasurer`, `examiner` |
| `DELETE /members/{id}` | treasurer | |
| `GET /claims`, `GET /claims/{id}` | logged in (members see their own) | |
| `POST /claims` | member, treasurer | `amount` or `miles`, `description`, `spent_on`, optional `category`, `receipt` |
| `POST /claims/{id}/withdraw` | the claimant | |
| `POST /claims/{id}/resubmit` | the claimant | only the fields that change |
| `POST /claims/{id}/approve` | another treasurer | |
| `POST /claims/{id}/reject` | another treasurer | `reason` |
| `POST /claims/{id}/paid` | treasurer | `reference`, optional `paid_on` |
| `GET /settings` | logged in | |
| `PUT /settings` | treasurer | any of the settings |
| `GET /export/claims.csv` | treasurer, examiner | |

## The rules

**Claims** go `submitted` → `approved` → `paid`. A submitted claim can be
withdrawn. A submitted or approved one can be rejected, and then corrected and
sent again under the same number. Paid and withdrawn are final.

- Nobody approves or rejects their own claim.
- Over `second_approval_over` (£100.00) needs two different treasurers.
- At or over `receipt_from` (£10.00) needs a note of where the receipt is. Mileage never does.
- `largest_claim` is £500.00; `claim_window_days` is 60; `mileage_rate` is £0.45.
- The same person, amount, date and description is refused as a duplicate (409, `duplicate_of`).

**Members.** Removing someone ends their access but keeps their claims, which can
still be paid. Adding the same address again restores them. There is always at
least one treasurer. The examiner reads claims, settings and the export, and
changes nothing.

**Timed mail.** A list of waiting claims goes to treasurers at 18:00 UK time.
A reminder goes once when a claim has been approved for 10 days and not paid.

## Finding your way round

| File in `claims_service/` | Holds |
|---|---|
| `web.py` | Routes and who may call them |
| `claims.py` | Claim rules |
| `members.py`, `auth.py` | Member list; login and sessions |
| `settings.py` | Limits and their defaults |
| `schedule.py` | The daily list and overdue reminder |
| `mail.py` | Mail queue and delivery |
| `db.py`, `app.py`, `clock.py`, `money.py`, `export.py` | Storage, wiring, time, amounts, CSV |

Each request is one database transaction, and requests run one at a time, which
is plenty for a group this size. For testing, `DATA_DIR/now.txt` (such as
`2027-01-10T12:00:00Z`) overrides the clock.

## Tests

    python3 -m unittest discover tests
