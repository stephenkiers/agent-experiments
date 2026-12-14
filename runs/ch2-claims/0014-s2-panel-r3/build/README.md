# Garden expense claims

The back end for members' expense claims. Python 3 standard library only.

```sh
PORT=8000 DATA_DIR=./data TREASURER_EMAIL=you@example.org python3 server.py
```

| Variable | Meaning |
|---|---|
| `PORT` | Port to listen on (127.0.0.1 only) |
| `DATA_DIR` | Where everything is kept. **Back this folder up.** |
| `TREASURER_EMAIL` | The first treasurer. Only used on the very first start |
| `MAIL_COMMAND` | Optional. Each mail is piped to this shell command as JSON, instead of going to `DATA_DIR/outbox/`. A non-zero exit means "try again" |

`categories.txt` (beside `server.py`) lists the categories, one per line. Restart after editing it.

## Calls

Everything except `/health` and the two login calls needs `Authorization: Bearer <session>`.
Money is a string in pounds (`"12.50"`).

| Call | Who | Body |
|---|---|---|
| `POST /login/request`, `POST /login` | anyone | `email`; `token` |
| `POST /logout` | anyone logged in | |
| `GET /members` | treasurer, examiner | |
| `POST /members` | treasurer | `email`, `name`, `treasurer`, `examiner` |
| `PATCH /members/{id}` | treasurer | any of the above |
| `DELETE /members/{id}` | treasurer | |
| `GET /claims`, `GET /claims/{id}` | members see their own; treasurers and examiner see all | |
| `POST /claims` | members and treasurers | `amount` (or `miles`), `description`, `spent_on`, `category`, `receipt` |
| `POST /claims/{id}/withdraw` | the claimant, while submitted | |
| `POST /claims/{id}/resubmit` | the claimant, while rejected | only the fields that change |
| `POST /claims/{id}/approve` | a treasurer, not the claimant | |
| `POST /claims/{id}/reject` | treasurer, until paid | `reason` |
| `POST /claims/{id}/paid` | a treasurer, not the claimant | `reference`, optional `paid_on` |
| `GET /settings`; `PUT /settings` | anyone logged in; treasurer | `receipt_from`, `second_approval_over`, `largest_claim`, `mileage_rate` (money), `claim_window_days` (number) |
| `GET /categories` | anyone logged in | |
| `GET /export/claims.csv` | treasurer, examiner | optional `?year=2026` for April 2026 to March 2027, by date spent |

## Choices made where the group had not decided

Please check these; each is easy to change.

**Money and approvals**
- A treasurer cannot mark their own claim paid either. They may reject or withdraw it.
- A first approval stops counting if that treasurer is removed or steps down before the second.
- If a treasurer's claim needs more approvers than there are, it waits until one is appointed.
- A paid claim cannot be corrected, including a mistyped reference.
- A rejection cannot be reversed; the member resubmits. There is no deadline for that.
- A corrected spend date on resubmission must be within the time limit of the *first* submission.
- `paid_on` cannot be in the future or before the money was spent.

**Mileage.** The group mentioned a `mileage_rate` but not how mileage is claimed. A claim may
send `miles` instead of `amount`, worked out at the rate (starting at 45p, **please confirm**).
The receipt rule applies to these too.

**People**
- The examiner cannot send in claims, and cannot also be a treasurer.
- Adding a removed member's email again brings back the same person and their old claims.
- Every member needs their own email address. Records are never deleted; there is no
  retention period yet, which the group should decide.
- The first treasurer's name starts as the first part of their email; fix it with `PATCH /members/1`.

**Safeguards**
- Treasurers are emailed when treasurers or settings change, and the old address is told when
  someone's email is changed. A second treasurer does *not* have to agree to a change.
- At most 10 login links per address per hour.
- A digest missed because the server was off is sent later that day, not the next.

**Not built:** bank details, batch or part payments, claiming for someone else, blocking approval
of a household member's claim, other currencies, several groups.

## Code

`garden/web.py` lists the routes. `claims.py`, `members.py` and `settings.py` hold the rules,
`timed.py` the digest and reminders, `messages.py` the wording of every email, and `db.py` the
tables.

Tests: `python3 -m unittest discover tests` (starts real servers on spare local ports).
