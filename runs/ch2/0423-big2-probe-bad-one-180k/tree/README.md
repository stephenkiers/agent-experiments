# Trip sign-up for the walking club

A small server for the club's trips: signing up, the waiting list, rooms, meals, shared costs and the
mails that go with them. Python 3 standard library only.

## Running it

    DATA_DIR=data ORGANISER_EMAIL=me@example.org PORT=8000 python3 server.py

- `DATA_DIR`: everything the server saves goes under this folder, `config.json` and `now.txt` are read there.
- `ORGANISER_EMAIL`: the first organiser, who exists from the first start.
- `IMPORT_FILE`: an export from another server, read when `DATA_DIR` has no saved records yet.
- `AUTH=header`: trust the `X-Member-Email` header instead of login links.
- `MAIL_SENDER`, `COST_SPLITTER`, `SETTLEMENT_PLANNER`: Python modules that replace a built-in part.

## Tests

    python3 -m unittest discover -s tests

## Where things are

- `club/web.py` reads requests and writes replies. It holds no rules of the club.
- `club/places.py`: who is going, who is waiting, and what each person sees of a trip.
- `club/settling.py`: who shares the costs, how a cost is divided, and who pays whom.
- `club/wording.py`: the text of each mail and who it goes to. A file in `templates/` replaces the text.
- `club/records.py`: what is kept. Something new to keep needs a field there and in its `to_dict` and
  `from_dict`; the saved file, the export and the import follow from those.
- `club/clock.py`: the clock, and how dates and times are written in mails.
- `club/office.py`: the lock, saving, and the organiser log.

A member's name is shortened ("Mary O.") only in `Member.short_name`.
