# Garden claims

The back end for members' expense claims. Python 3.9 or later, standard library only.

```sh
PORT=8000 DATA_DIR=./data TREASURER_EMAIL=you@example.org python3 server.py
python3 -m unittest discover tests     # end-to-end tests
```

## Hosting

| Variable | Meaning |
|---|---|
| `PORT` | Port to listen on, on 127.0.0.1 only. Put the web host's HTTPS proxy in front. |
| `DATA_DIR` | Where everything is kept (`garden.db`, `outbox/`). **Back this up.** |
| `TREASURER_EMAIL` | The first treasurer. Only used when there are no members yet. |
| `MAIL_COMMAND` | Optional. A shell command given each email as JSON (`to`, `subject`, `body`, `kind`) on standard input. Exit status 0 means accepted; anything else is retried. Nothing is then written to `outbox/`. |
| `BASE_URL` | Optional. Address used in login links (default `https://garden.example`). |

`categories.txt`, beside `server.py`, lists the categories, one per line. Restart after editing
it. Old claims keep the category name they were sent with.

If `DATA_DIR/now.txt` exists it is used as the current time. It is for testing only.

## Calls

JSON in and out. All but `/health` and the two login calls need `Authorization: Bearer <session>`.
A refusal is a 4xx with `{"error": "..."}`.

| Call | Who | Body |
|---|---|---|
| `POST /login/request` | anyone | `email` |
| `POST /login` | anyone | `token` |
| `POST /logout` | logged in | |
| `GET /members` | treasurer, examiner | |
| `POST /members` | treasurer | `email`, `name`, `treasurer` or `examiner` |
| `DELETE /members/{id}` | treasurer | |
| `POST /claims` | member, treasurer | `amount` or `miles`; `description`, `spent_on`; `category`, `receipt` |
| `GET /claims`, `GET /claims/{id}` | logged in (members see their own) | |
| `POST /claims/{id}/approve` | another treasurer | |
| `POST /claims/{id}/reject` | another treasurer | `reason` |
| `POST /claims/{id}/paid` | another treasurer | `reference`; `paid_on` |
| `POST /claims/{id}/withdraw` | the claimant | |
| `POST /claims/{id}/resubmit` | the claimant | any claim fields to change |
| `GET /export/claims.csv` | treasurer, examiner | |
| `GET /settings`, `GET /categories` | logged in | |
| `PUT /settings` | treasurer | any of the settings |

## Rules worth knowing

- Nobody approves, rejects or marks as paid their own claim. A lone treasurer's claim waits
  until there is another treasurer.
- Claims over `second_approval_over` need two treasurers.
- To change someone's role or name, remove them and add them again with the same email; their
  claims stay with them. A new email address makes a new person.
- The last treasurer cannot be removed.
- The daily list goes at 18:00 UK time; approved claims unpaid for 10 days are chased once.
  Neither time is a setting.

## Code

`garden/web.py` routes requests, `claims.py` and `members.py` hold the rules, `timed.py` the
scheduled work, `mail.py` delivery, `db.py` the tables. Every request runs as one transaction
under one lock, which is ample for a group this size.
