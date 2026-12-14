# Request

We're a walking club with about 200 members and we run trips with limited places. I need a small
service where members can sign up for a trip, drop out, and go on a waiting list when it's full, and
where organisers can set trips up and see who's coming. Members log in with a link we email them.
People should get an email when something changes for them, and a reminder before the trip. It's
just the back end for now; someone else will build the screens on top of it.

## Technical limits

- Python 3, standard library only. `python3 server.py` starts it.
- It listens on the port in the `PORT` environment variable and keeps all data under `DATA_DIR`.
- JSON over HTTP. The endpoints the tests call are in `CONTRACT.md`.
- There is no mail server here. Write each outgoing email as one JSON file in `DATA_DIR/outbox/`
  with `to`, `subject` and `body`.
- If `DATA_DIR/now.txt` exists, use the time written in it (ISO 8601, UTC) as the current time. The
  tests use this to move the clock.
