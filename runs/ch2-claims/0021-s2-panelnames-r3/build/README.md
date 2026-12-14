# Garden expense claims

The back end for members' expense claims. Python 3.9 or later, standard library only.

```sh
PORT=8000 DATA_DIR=data TREASURER_EMAIL=you@example.org python3 server.py
```

It listens on 127.0.0.1, so the screens (or a web server in front) run on the same machine.

| Environment variable | What it is |
|---|---|
| `PORT`, `DATA_DIR` | Required. All data is kept under `DATA_DIR`; back up that folder. |
| `TREASURER_EMAIL` | The first treasurer. Needed only for the very first start. |
| `SITE_URL` | Website address used in log-in links. Default `https://garden.example`. |
| `MAIL_COMMAND` | If set, each email is given to this shell command as JSON on standard input (`to`, `subject`, `body`, `kind`). A non-zero exit means try again. If not set, emails are written to `DATA_DIR/outbox/`. |

For testing, a time such as `2027-01-10T18:00:00Z` in `DATA_DIR/now.txt` replaces the clock.

## The rules

**Claims**

- `submitted` → `approved` → `paid`. A paid claim can never change.
- Over `second_approval_over`, two different treasurers must approve. The limit is read at each
  approval.
- A treasurer cannot approve, reject or pay their own claim.
- A submitted or approved claim can be rejected, with a reason. Its owner can correct it and send
  it again; it keeps its number and needs its approvals afresh. There is no deadline for this.
- The owner can withdraw a claim while it is `submitted`.
- A claim must be sent within `claim_window_days` of the spending, and be no more than
  `largest_claim`. From `receipt_from` upwards it must say where the receipt is, unless it is for
  mileage.
- The same member, amount, date and description as a live claim is refused as a duplicate.
- Numbers are year and count (`2027-001`) and are never reused.

**People**

- Members see their own claims. Treasurers see all and manage members and settings.
- The examiner sees all claims, the summary, settings and export, and changes nothing.
- There is always at least one treasurer. Removing someone keeps their claims, which are still
  paid. Adding the same email address again restores them.
- Log-in links last 30 minutes, work once, and at most 5 can be asked for in an hour. A
  treasurer's session lasts 8 hours; anyone else's lasts 30 days.

**Timed emails** (UK time)

- At 18:00 each treasurer gets a list of claims waiting for a decision, if there are any.
- A claim approved 10 days ago and still unpaid is chased once.

## Calls

Send and receive JSON. After logging in, add `Authorization: Bearer <session>`. A refused call
returns `{"reason": "..."}`, plus `field` when one input is at fault and `duplicate_of` for a
duplicate claim. Money is a string in pounds, such as `"12.50"`.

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
| `GET /claims`, `GET /claims/{id}` | logged in | |
| `POST /claims` | not the examiner | `amount` or `miles`, `description`, `spent_on`, `category`, `receipt` |
| `POST /claims/{id}/approve` | treasurer | |
| `POST /claims/{id}/reject` | treasurer | `reason` |
| `POST /claims/{id}/paid` | treasurer | `reference`, optional `paid_on` |
| `POST /claims/{id}/withdraw` | the claim's owner | |
| `POST /claims/{id}/resubmit` | the claim's owner | only the details that change |
| `GET /categories` | logged in | |
| `GET /settings` | treasurer, examiner | |
| `PUT /settings` | treasurer | any of `receipt_from`, `second_approval_over`, `largest_claim`, `claim_window_days`, `mileage_rate` |
| `GET /summary` | treasurer, examiner | gives `waiting`, `owed`, and `paid` (this April–March year) |
| `GET /export/claims.csv` | treasurer, examiner | optional `?year=2026`: spent April 2026 to March 2027 |

## Categories

Edit `categories.txt` (one per line) and restart. Claims already sent keep their old category name.

## Where things are

| File | Contents |
|---|---|
| `garden/web.py` | Routes and who may call them |
| `garden/claims.py` | Claim rules |
| `garden/members.py`, `garden/auth.py` | People, roles, logging in |
| `garden/scheduled.py` | Digest and overdue notices |
| `garden/notices.py` | Wording of every email |
| `garden/mail.py` | Delivery |
| `garden/settings.py`, `garden/reports.py` | Settings, summary and export |
| `garden/db.py` | Database tables |

Tests start real servers on local ports: `python3 -m unittest`.
