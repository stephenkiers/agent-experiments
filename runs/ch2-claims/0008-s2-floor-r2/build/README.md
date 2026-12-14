# Garden expenses

Back end for members to claim back what they spend on the garden. Python 3, standard library only.

```sh
PORT=8000 DATA_DIR=./data TREASURER_EMAIL=you@example.org python3 server.py
python3 -m unittest discover tests      # the tests
```

| Setting | Meaning |
|---|---|
| `PORT` | Port on 127.0.0.1 |
| `DATA_DIR` | Where everything is kept |
| `TREASURER_EMAIL` | First treasurer. Only used when there are no members yet |
| `PUBLIC_URL` | Start of the login link. Default `https://garden.example` |

## Before real use

- **Email is not delivered.** Messages are written to `DATA_DIR/outbox/`; something has to send them.
- **Set `PUBLIC_URL`** to where the screens live. They should take the `token` from
  `/login?token=...` and send it to `POST /login`.
- **HTTPS.** The service listens on this machine only. Put a web server with HTTPS in front,
  serving the screens and the API from the same address (no CORS headers are sent).
- **Add a second treasurer.** Nobody can approve or reject their own claim.
- **Back up `DATA_DIR`** and keep it private: the outbox holds working login links.

## API

Bodies are JSON. Refusals are `{"error": "..."}` with a 4xx status. Send
`Authorization: Bearer <session>` on everything except `/health` and the two login calls.

| Call | Who | Body |
|---|---|---|
| `POST /login/request` | anyone | `email` |
| `POST /login` | anyone | `token` |
| `POST /logout` | member | |
| `GET /members` | treasurer | |
| `POST /members` | treasurer | `email`, `name`, `treasurer` |
| `DELETE /members/{id}` | treasurer | |
| `GET /claims` | member (own claims; treasurers see all) | |
| `GET /claims/{id}` | member (same rule) | |
| `POST /claims` | member | `amount`, `description`, `spent_on` |
| `POST /claims/{id}/approve` | treasurer | |
| `POST /claims/{id}/reject` | treasurer | `reason` |
| `POST /claims/{id}/paid` | treasurer | |

## Rules we chose

The request did not settle these, so check them with the treasurer.

- A claim goes `submitted` → `approved` or `rejected`; `approved` → `paid`. No step can be undone,
  and a claim cannot be edited or withdrawn. A rejected one can be sent in again as a new claim.
- Members see only their own claims.
- A claim is at most £10,000.00 and cannot be dated in the future. There is no time limit for claiming.
- Treasurers are emailed about new claims.
- A login link works once, for 30 minutes. A member can have five unused links at a time.
- A login lasts 30 days.
- Removing a member ends their access but keeps their claims, which can still be decided and paid.
  Adding the same email again restores them. The only treasurer cannot be removed.
- To change someone's name or treasurer status, remove them and add them again.
- The service does not hold bank details or receipts.
