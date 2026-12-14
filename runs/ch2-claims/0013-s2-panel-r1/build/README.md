# Garden claims

Back end for members to claim back what they spent for the garden. Python 3.9+ standard
library only.

    PORT=8000 DATA_DIR=./data TREASURER_EMAIL=you@example.org python3 server.py
    python3 -m unittest discover tests

## Running it

| Variable | Meaning |
|---|---|
| `PORT` | Port on 127.0.0.1. Put the web host's HTTPS proxy in front of it. |
| `DATA_DIR` | Everything saved: `garden.db` and `outbox/`. **Back this up.** |
| `TREASURER_EMAIL` | The first treasurer. Only used when the database is empty. |
| `MAIL_COMMAND` | Optional. Run (through the shell) once per email, with the JSON on standard input. Nothing is written to `outbox/`. A non-zero exit is retried. |
| `SITE_URL` | Optional. Start of the login link; default `https://garden.example`. |

`categories.txt` holds the claim categories, one per line. Restart after editing it.
Claims already sent keep the category name they had.

`DATA_DIR/now.txt`, if present, overrides the clock. It is for testing: never create it
on the live server.

## API

JSON in and out. Every call except `/health`, `/login/request` and `/login` needs
`Authorization: Bearer <session>`. Refusals are 4xx with `{"error": "..."}`.
`CONTRACT.md` describes the core calls. Also:

| Call | Who | Notes |
|---|---|---|
| `POST /claims` | member, treasurer | Optional `category`, and `receipt` (where it is, in words). A duplicate is 409 with `duplicate_of`. |
| `POST /claims/{id}/paid` | treasurer | `reference` required; `paid_on` defaults to today. |
| `POST /claims/{id}/withdraw` | owner | While `submitted`. |
| `POST /claims/{id}/resubmit` | owner | While `rejected`. Send only the fields to change. |
| `POST /logout` | anyone | |
| `GET /members` | treasurer, examiner | Includes removed members. |
| `POST /members` | treasurer | `"examiner": true` adds the examiner. Adding a removed address brings that person back. |
| `PATCH /members/{id}` | treasurer | Any of `name`, `email`, `treasurer`, `examiner`. |
| `GET /settings` | anyone | Money is a string, days a number. |
| `PUT /settings` | treasurer | Send only what changes. |
| `GET /settings/history` | treasurer, examiner | Who changed what. |
| `GET /categories` | anyone | |
| `GET /export/claims.csv` | treasurer, examiner | All claims. `?year=2026` gives 1 April 2026 to 31 March 2027 by date spent. |

## Rules

**Claims** go `submitted` → `approved` → `paid`. A submitted or approved claim can be
rejected (with a reason) and then corrected and resubmitted under the same number.
A submitted claim can be withdrawn. Paid and withdrawn are final.

- Nobody approves or pays their own claim. With only one treasurer, that treasurer's
  claims wait until a second is appointed.
- Over `second_approval_over`, two different treasurers must approve. The limit is read
  at each approval. A first approval still counts if that treasurer later leaves.
- `largest_claim`, `receipt_from` and `claim_window_days` apply when a claim is sent or
  resubmitted. Resubmitting does not restart the time limit.
- "Today" means the date in the UK.

**People.** Members see only their own claims. Treasurers see all. The examiner sees all
and can change nothing, including sending claims. Removed members cannot log in, but their
claims can still be approved and paid and they are still emailed about them. There is
always at least one treasurer.

**Logging in.** A link lasts 30 minutes, works once, and replaces earlier ones; at most
10 an hour. Sessions last 8 hours for treasurers, 30 days for others. Changing someone's
role or email logs them out.

**Mail.** The member hears about approval, rejection and payment. Treasurers get a digest
at 18:00 UK time when claims are waiting, one warning per claim left approved and unpaid
for 10 days, and a `notice` when another treasurer changes the settings or the treasurers.

**Records** are never deleted, including removed members' names and addresses.

## Code

    server.py          entry point
    garden/web.py      routes, HTTP, start-up
    garden/claims.py   claim rules
    garden/members.py  membership
    garden/auth.py     login links and sessions
    garden/settings.py limits and categories
    garden/jobs.py     digest and overdue mail
    garden/mail.py     delivery
    garden/export.py   CSV
    garden/store.py    database tables
    garden/clock.py, fields.py, errors.py   small helpers
