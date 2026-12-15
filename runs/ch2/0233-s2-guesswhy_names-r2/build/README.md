# Walking club trip service

Back end for trip sign-ups, waiting lists, login-by-emailed-link and reminders. Standard library only.

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

- `DATA_DIR/config.json` holds the committee's numbers (created with defaults on first start; see `club/config.py`).
- `templates/` holds the wording of every email (see `templates/README.md`).
- `MAIL_SENDER=<module>` swaps the sender: the module needs `send(message)`; default writes `DATA_DIR/outbox/*.json`.
- Errors go to `DATA_DIR/server.log`. Data is in `DATA_DIR/state.json`; back that folder up.
- Tests: `python3 -m unittest discover tests`

Code map: `api.py` routes calls; `trips.py`, `members.py`, `auth.py` hold the rules; `bookings.py` holds
the waiting-list/late-window/reminder logic; `mailer.py` queues, retries and sends mail; `context.py`
makes each call all-or-nothing.
