# Garden expense claims (back end)

Members claim back what they spent, treasurers approve or turn down claims and
mark them paid, and people are emailed as things happen. Python 3 standard
library only.

## Running it

    TREASURER_EMAIL=you@example.org PORT=8000 DATA_DIR=./data python3 server.py

| Variable | Meaning |
|---|---|
| `TREASURER_EMAIL` | Required. Made a treasurer on the very first start. |
| `PORT` | Listens on 127.0.0.1 at this port. Put a web server with HTTPS in front. |
| `DATA_DIR` | Everything is kept here. |
| `MAIL_COMMAND` | Optional. Shell command given each email as JSON (`to`, `subject`, `body`, `kind`) on standard input; non-zero exit means "try again". Without it, emails are written to `DATA_DIR/outbox/`. |

Tests: `python3 -m unittest discover -s tests`

## Looking after it

* **Back up** all of `DATA_DIR`. `garden.db` is the record; copy it with the
  server stopped, or take the `-wal` file with it.
* `DATA_DIR/claims/<number>.json` are readable copies, one per claim. Editing
  them changes nothing; they are rewritten at each start.
* **Categories:** edit `categories.txt`, one per line, then restart.
* **Money limits and days:** a treasurer changes these through `PUT /settings`.
* Do not leave a `now.txt` in a live `DATA_DIR`: it freezes the clock (tests only).
* The login link points at `https://garden.example/login?token=…`
  (`garden/messages.py`). The screens must post that token to `POST /login`.

## Calls

Send `Authorization: Bearer <session>` on everything except the first three.
A refusal is `{"reason": "...", "field": "..."}`; `field` only when one input is
at fault.

| Call | Who |
|---|---|
| `GET /health` | anyone |
| `POST /login/request` `{email}` | anyone |
| `POST /login` `{token}` | anyone |
| `POST /logout` | signed in |
| `POST /members` `{email, name, treasurer?, examiner?}` | treasurer |
| `DELETE /members/{id}` | treasurer |
| `POST /claims` `{amount or miles, description, spent_on, receipt?, category?}` | member, treasurer |
| `GET /claims[?status=]`, `GET /claims/{id}` | own claims; treasurer and examiner see all |
| `POST /claims/{id}/withdraw`, `.../resubmit` | the claim's owner |
| `POST /claims/{id}/approve`, `.../reject` `{reason}`, `.../paid` `{reference, paid_on?}` | treasurer |
| `GET /categories`, `GET /settings` | signed in |
| `PUT /settings` | treasurer |
| `GET /summary`, `GET /export/claims.csv` | treasurer, examiner |

## Choices worth knowing

* A claim sent again after rejection is not re-checked against the claim window.
* The evening digest goes at 18:00 UK time. If the server is down all evening,
  that day's digest is skipped.
* Each email is sent once. The exception: if the server is killed while
  `MAIL_COMMAND` is running, that one email is handed over again.
* Someone removed and then added again with the same address gets their old
  record and claims back.

## Where things are

| File | What is in it |
|---|---|
| `server.py` | Reads the environment and starts. |
| `garden/web.py` | Calls, who may make them, error replies. |
| `garden/claims.py` | Claim rules and states. |
| `garden/members.py` | Membership, login links, sessions. |
| `garden/mail.py`, `messages.py` | Sending and retrying; wording. |
| `garden/schedule.py` | Digest and overdue reminder. |
| `garden/reports.py`, `settings.py`, `categories.py` | Totals and CSV; limits; category list. |
| `garden/db.py`, `files.py`, `clock.py`, `money.py`, `validation.py` | Storage and basics. |
