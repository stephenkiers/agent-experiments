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
- `club/cabins.py`: The club's rules for rooms: wishes, organisers' moves, keeping the plan sorted and telling people.
- `club/roomsort.py`: The sorting itself: who goes in which room. Pure arithmetic, no club records.

## Rooms (`CONTRACT.md`)

Choices made where the contract is silent:

- Everyone with a place gets a bed if one can be found; a guest has a bed in their host's room.
  People waiting have none.
- The plan is always up to date and visible. Room mails (`room`, `noroom`) go out at the reminder
  time (at latest 12 hours before the start); after that, anyone whose room changes is told at once,
  and nobody already told is moved just to meet a wish.
- If beds run short, earlier sign-ups come first; organisers see the rest under `without_a_bed`.
  Nobody is mailed about never having had a bed, so organisers should check the plan.
- Wishes need a booking, replace earlier ones, and are forgotten if the member drops out. Unknown
  addresses are refused. One-sided wishes count; mutual ones count twice.
- `PUT /trips/{id}/cabins/{member_id}` with `{"room": "name"}` lets an organiser fix someone's room;
  `{"room": null}` hands them back to the sorting. A pin gives way if the room is removed or shrunk.
- Members see each other as "Mary O.", as elsewhere. Rooms freeze when a trip starts or is cancelled.
