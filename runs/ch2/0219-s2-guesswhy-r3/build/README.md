# Walking club trips service

Back end for trip sign-ups: members log in with an emailed link, sign up, drop out and wait for a
place; organisers manage trips, members and read the audit log. Python 3 standard library only.

    PORT=8000 DATA_DIR=/var/lib/club ORGANISER_EMAIL=you@example.com python3 server.py

Environment: `PORT`, `DATA_DIR`, `ORGANISER_EMAIL` (created as the first organiser), and optionally
`MAIL_SENDER` (see below). The endpoints in `CONTRACT.md` are implemented, plus: `POST /trips/{id}/accept`,
`POST /logout`, `GET /log`, `GET /mail/failures`, `GET /members`, `PATCH /members/{id}`.
Optional body fields: `member_id` (organisers acting for someone) and `guest_name` on sign-up,
`guest_only` on drop-out, `reason` on cancel, `contacts` (organiser ids) on `PATCH /trips/{id}`;
`?include_past=true` on `GET /trips`.

## Where things are
- `DATA_DIR/config.json`: every number the committee may change (late window, reminder day/hour,
  timezone, link lifetimes, rate limit, mail retries). Created on first start; read at start.
- `templates/<kind>.txt`: the wording of each email (`Subject: ...`, blank line, body; `$placeholders`).
  A missing or broken one falls back to built-in wording and is noted in `DATA_DIR/error.log`.
- `DATA_DIR/state.json`: all data, saved before each reply, so the folder alone is a full backup.
- `DATA_DIR/outbox/`: outgoing mail as JSON. To use a real mail service set
  `MAIL_SENDER=package.module:ClassName` (a class built with the data dir, with `send(mail)`).
- `DATA_DIR/error.log`: unexpected errors. Failed mail is listed at `GET /mail/failures` and retried.

## Code
`club/http.py` routes; `auth.py`, `members.py`, `trips.py` hold the rules (see the docstring in
`trips.py` for the waiting-list rules); `mail.py` templates/queue/senders; `store.py` persistence.
Tests: `python3 -m unittest discover -s tests` (in-process, no network needed).
