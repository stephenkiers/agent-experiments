# Walking club trip service

Back end only; JSON over HTTP (see CONTRACT.md for the calls, ANSWERS.md for the club's rules).

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

- `DATA_DIR` holds everything (`state.json`, `outbox/`, `config.json`, `server.log`); copying it is the backup.
- `DATA_DIR/config.json` holds the club's numbers; it is created with defaults on first start and read at start.
- `templates/` holds the email wording (see `templates/README.md`).
- `MAIL_SENDER=some_module` swaps the outbox for any importable module with `send(message)`.

Layout: `server.py` (start-up) and `club/` — `api.py` (routes), `trips.py` (sign-ups, waiting list,
late window, reminders), `members.py`, `auth.py`, `mail.py`, `store.py`, `config.py`, `clock.py`.

Tests: `python3 -m unittest discover -s tests` (from the repo root, with `PYTHONPATH=.:tests`). They start the real
server; set `CLUB_TEST_INPROCESS=1` to skip the socket where binding a port isn't allowed.
