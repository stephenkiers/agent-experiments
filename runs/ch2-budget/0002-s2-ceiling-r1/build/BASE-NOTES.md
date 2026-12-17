# The existing service

This folder is a working trip sign-up back end for a walking club (Python, standard library only).
`python3 server.py` starts it. Its HTTP contract is in `BASE-CONTRACT.md`; everything described
there works today and must keep working. The modules, in `club/`:

- `club/__init__.py`: The walking club's trip sign-up: rules, storage, mail and the web layer, kept apart.
- `club/access.py`: Logging in: emailed links and sessions, or a trusted header.
- `club/checks.py`: Reading the values in a request body, refusing in plain words when one is wrong.
- `club/clock.py`: Time: the club's clock (which the tests move through `now.txt`) and how times are written.
- `club/membership.py`: Who belongs to the club. Only organisers add members; nobody registers themselves.
- `club/notices.py`: Notices: what the club's rules want someone to be told. The post turns them into mail.
- `club/office.py`: The club office: the one door every request and every tick of the clock goes through.
- `club/places.py`: The club's rules for places on a trip: signing up, dropping out, the waiting list and offers.
- `club/post.py`: The post: turns notices into plain-text mail and delivers it.
- `club/records.py`: What the club keeps: members, trips, bookings, offers, the organiser log and failed mail.
- `club/refusals.py`: A refusal: something the club will not do, told in a plain sentence.
- `club/settings.py`: The club's settings: its own values from `DATA_DIR/config.json` and the server's environment.
- `club/startup.py`: Opening the club: read the settings, the templates and the saved records, or an import.
- `club/storage.py`: Keeping the club's records on disk and bringing them in from an export.
- `club/timed_work.py`: What happens at a set time, without anyone asking: reminders, lapsed offers, the late window and
- `club/views.py`: How a trip looks to whoever asks.
- `club/web.py`: JSON over HTTP: reads a request, calls the club office, writes the reply. No club rules here.
- `club/wording.py`: The wording of every mail: one text file per kind of mail in `templates/`, read at start.
- `club/costs.py`: The club's rules for trip costs: who may record, who shares, settling and reopening.
- `club/money.py`: Reading an amount as a person types it, and writing one out.
- `club/planning.py`: Who pays whom, in as few payments as it can; swap with `SETTLEMENT_PLANNER`.
- `club/plugins.py`: Loading a rule the club has swapped for its own.
- `club/splitting.py`: Dividing one cost between heads; swap with `COST_SPLITTER`.

## Trip costs

The calls in `CONTRACT.md`, plus (decided here):

- `GET /trips/{id}/costs/history` (organiser): `{"history": [{"at", "by", "action", "cost_id", "before", "after"}]}`.
- `POST /trips/{id}/settle` and `POST /trips/{id}/reopen` (organiser).

Settings in `config.json`: `currency_symbol` (default `£`) and `late_dropout_pays` (default true).
The mail to people who owe is `templates/owes.txt`, with `$name $amount $payee $trip_title
$trip_time $signed`. A settled trip keeps the figures as they were when it was settled.
A member's "own" cost is one they paid, whoever typed it in.

Tests: `python3 -m unittest discover tests`.
