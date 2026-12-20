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
- `club/settlement.py`: Splitting a trip's costs and working out who pays whom.
- `club/settings.py`: The club's settings: its own values from `DATA_DIR/config.json` and the server's environment.
- `club/startup.py`: Opening the club: read the settings, the templates and the saved records, or an import.
- `club/storage.py`: Keeping the club's records on disk and bringing them in from an export.
- `club/timed_work.py`: What happens at a set time, without anyone asking: reminders, lapsed offers, the late window and
- `club/views.py`: How a trip looks to whoever asks.
- `club/web.py`: JSON over HTTP: reads a request, calls the club office, writes the reply. No club rules here.
- `club/wording.py`: The wording of every mail: one text file per kind of mail in `templates/`, read at start.

## Trip costs

The calls are in `CONTRACT.md`; the splitting rules are at the top of `club/settlement.py`.
Choices made where the contract is silent:

- "On the trip" means having a place; people waiting neither see nor share the costs.
- A guest's share is owed by the member who brought them.
- The settlement is worked out afresh from the current costs and places. A cancelled trip keeps the
  places as they stood when it was cancelled. Dropping out before a trip removes your share, and so
  does leaving the club; anything you paid is still owed to you.
- Amounts may be typed as `12.5`, `"£1,200.00"` or `"80p"`, above zero and up to £100,000.
- Every cost added, changed or deleted is in the organisers' log (`GET /log`), whoever did it.
- Shares also carry a short `name`, since members have no other way to read member numbers.
- No mail is sent about money, and the service does not record that a payment has been made.

Tests for the money: `python3 -m unittest discover tests`.
