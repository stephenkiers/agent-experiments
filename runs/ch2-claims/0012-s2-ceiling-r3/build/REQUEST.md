# Request

We're a community garden group with about 80 members, all volunteers. People buy things for the
garden with their own money and claim it back. I'm the treasurer. I need a small service where
members can send in a claim for what they spent, a treasurer can approve it or turn it down, and a
claim gets marked as paid once the money has gone out. Members log in with a link we email them.
People should get an email when something happens to their claim. It's just the back end for now;
someone else will build the screens on top of it.

## Technical limits

- Python 3, standard library only. `python3 server.py` starts it.
- It listens on the port in the `PORT` environment variable and keeps all data under `DATA_DIR`.
- JSON over HTTP. The endpoints the tests call are in `CONTRACT.md`.
- There is no mail server here. Write each outgoing email as one JSON file in `DATA_DIR/outbox/`
  with `to`, `subject` and `body`.
- If `DATA_DIR/now.txt` exists, use the time written in it (ISO 8601, UTC) as the current time. The
  tests use this to move the clock.
