# The existing service

This folder is a working trip sign-up back end for a walking club (Python, standard library only).
`python3 server.py` starts it. Its HTTP contract is in `BASE-CONTRACT.md`; everything described
there works today and must keep working. The modules, in `club/`:

- `club/__init__.py`: The walking club's trip sign-up: rules, storage, mail and the web layer, kept apart.
- `club/access.py`: Logging in: emailed links and sessions, or a trusted header.
- `club/cabins.py`: The club's rules for rooms: wishes, groups, placing by hand, and telling people.
- `club/checks.py`: Reading the values in a request body, refusing in plain words when one is wrong.
- `club/clock.py`: Time: the club's clock (which the tests move through `now.txt`) and how times are written.
- `club/membership.py`: Who belongs to the club. Only organisers add members; nobody registers themselves.
- `club/notices.py`: Notices: what the club's rules want someone to be told. The post turns them into mail.
- `club/office.py`: The club office: the one door every request and every tick of the clock goes through.
- `club/places.py`: The club's rules for places on a trip: signing up, dropping out, the waiting list and offers.
- `club/post.py`: The post: turns notices into plain-text mail and delivers it.
- `club/records.py`: What the club keeps: members, trips, bookings, offers, the organiser log and failed mail.
- `club/refusals.py`: A refusal: something the club will not do, told in a plain sentence.
- `club/seating.py`: Who sleeps where: the sorting itself, with what wins when things clash.
- `club/settings.py`: The club's settings: its own values from `DATA_DIR/config.json` and the server's environment.
- `club/startup.py`: Opening the club: read the settings, the templates and the saved records, or an import.
- `club/storage.py`: Keeping the club's records on disk and bringing them in from an export.
- `club/timed_work.py`: What happens at a set time, without anyone asking: reminders, lapsed offers, the late window and
- `club/views.py`: How a trip looks to whoever asks.
- `club/web.py`: JSON over HTTP: reads a request, calls the club office, writes the reply. No club rules here.
- `club/wording.py`: The wording of every mail: one text file per kind of mail in `templates/`, read at start.

## Rooms on hut weekends

`CONTRACT.md` holds the client's core calls and `ANSWERS.md` what the client said about them.

### Calls

| Call | Who | Body |
|---|---|---|
| `PUT /trips/{id}/rooms` | organiser | `{"rooms": [{"name", "beds", "accessible": false}]}` |
| `POST /trips/{id}/bunkmates` | member (organiser may add `member_id`) | `with` (emails) and/or `accessible`; what is left out is unchanged |
| `GET /trips/{id}/cabins` | anyone logged in | organisers: the whole plan; members: their own room |
| `POST /trips/{id}/cabins/place` | organiser | `{"member_id", "room"}`; `null` lifts the placement |
| `POST /trips/{id}/cabins/together` | organiser | `{"member_ids": [...]}`; overlapping groups merge |
| `DELETE /trips/{id}/cabins/together` | organiser | `{"member_ids": [...]}` takes those people out of their groups |
| `POST /trips/{id}/cabins/send` | organiser | none; tells members their rooms now |

### Settings (`DATA_DIR/config.json`)

- `cabin_fill`: `in_order` (default) or `spread`.
- `max_bunkmates`: how many people a member may name (default 3).
- `room_mail_days`: rooms are sent this many days before the trip, at `reminder_hour` (default 3).

### Choices made where the client left it open

- Until rooms are sent the plan is a draft: re-sorted on every change, visible to organisers only.
  Members see `"room": null`. After sending, people stay put and later wishes move nobody.
- With too few beds, those who got their place on the trip first get them.
- A guest sleeps in the same room as the member who brought them, and takes a bed.
- Someone who needs an accessible room and cannot have one is left `unplaced`, not put upstairs.
- A group is made of those of its people who have a place; it does not wait for the others.
- A wish too big for one room is split, keeping as many pairs together as the sorter can find.
  It tries a few orders and swaps; it does not search every possibility.
- A member who was told a room and loses it is mailed. The trip's contacts are mailed when someone
  is newly without a bed after sending.
- A hand placement ends if the member leaves the trip, or the room is removed or shrunk past it.
- Wishes and accessible needs belong to one trip. They are kept, and are part of the export.
- Nothing about rooms changes once a trip has started or been cancelled.
- There are no rules about sex, age or family. Organisers use placing and groups for those.
  Anyone can tick "accessible"; the organiser view shows who has.

