# Garden expense claims

The back end for members' expense claims. Python 3.9 or later, standard library
only (it uses the computer's time zone database for UK time).

    PORT=8000 DATA_DIR=./data TREASURER_EMAIL=you@example.org python3 server.py

It listens on 127.0.0.1 only: put the web host's HTTPS server in front of it.

| Setting | Meaning |
|---|---|
| `PORT` | Port to listen on. Required. |
| `DATA_DIR` | Where everything is kept. Required. Back this folder up. |
| `TREASURER_EMAIL` | The first treasurer. Required; only used to create them on the very first start. |
| `MAIL_COMMAND` | Optional. A command given each mail as JSON (`to`, `subject`, `body`, `kind`) on standard input; a non-zero exit means "try again". Without it mail is written to `DATA_DIR/outbox/`. |

Tests: `python3 -m unittest discover tests`

## Calls

Send `Authorization: Bearer <session>` on everything except the first three.
A refusal is a 4xx with `{"reason": "..."}`, plus `field` when one input is at fault.

| Call | Who | Body |
|---|---|---|
| `GET /health` | anyone | |
| `POST /login/request` | anyone | `email` |
| `POST /login` | anyone | `token` |
| `POST /logout` | logged in | |
| `POST /members` | treasurer | `email`, `name`, `treasurer`, `examiner` |
| `DELETE /members/{id}` | treasurer | |
| `POST /claims` | member | `amount` or `miles`, `description`, `spent_on`, `receipt`, `category` |
| `GET /claims`, `?status=` | logged in (members see their own) | |
| `GET /claims/{id}` | logged in (members see their own) | |
| `POST /claims/{id}/approve` | treasurer | |
| `POST /claims/{id}/reject` | treasurer | `reason` |
| `POST /claims/{id}/paid` | treasurer | `reference`, `paid_on` (optional) |
| `POST /claims/{id}/withdraw` | the claim's member | |
| `POST /claims/{id}/resubmit` | the claim's member | any claim fields to change |
| `GET /categories`, `GET /settings` | logged in | |
| `PUT /settings` | treasurer | any of the settings |
| `GET /summary`, `GET /export/claims.csv` | treasurer, examiner | |

## Looking after it

* **Categories**: edit `categories.txt` (one per line), then restart.
* **Limits**: a treasurer changes them with `PUT /settings`: `receipt_from`,
  `second_approval_over`, `claim_window_days`, `largest_claim`, `mileage_rate`.
* **Reading a claim without the program**: `DATA_DIR/claims/<number>.json`.
  These are copies, rewritten by the service. Editing them changes nothing; the
  record is `DATA_DIR/state.json`.
* Run only one copy of the server on a data folder.

## Choices made where the committee had not said

* The examiner cannot send claims, cannot also be a treasurer, and like a
  treasurer is logged out after 8 hours.
* Adding the address of a removed member brings back their old record and claims.
* A corrected claim is still refused if it matches another live claim. If its
  spend date is changed, the time limit is measured to the day it was first sent.
* If the server is off at 18:00, the digest goes when it next starts.
* A login link that expires before the mail service recovers is not sent.
* Mail is tried again every 30 seconds. If the server stops in the instant after
  handing a mail to `MAIL_COMMAND`, that mail can be sent twice.
* There is no call to list members.

## The code

`gardenclaims/`: `claims.py` holds the rules about claims, `routes.py` says which
call does what and who may make it, `store.py` saves, `mail.py` delivers,
`timed.py` does the digest and the overdue reminder. The rest are what their
names say.
