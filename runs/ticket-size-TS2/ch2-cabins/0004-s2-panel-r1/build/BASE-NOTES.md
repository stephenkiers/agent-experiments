# The existing service

This folder is a working trip sign-up back end for a walking club (Python, standard library only).
`python3 server.py` starts it. Its HTTP contract is in `BASE-CONTRACT.md`; everything described
there works today and must keep working. The modules, in `club/`:

- `club/__init__.py`: The walking club's trip sign-up: rules, storage, mail and the web layer, kept apart.
- `club/cabins.py`: Rooms on weekend trips: wishes, organiser marks and placements, telling members.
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
- `club/schedule.py`: When things fall due, in club time.
- `club/sorting.py`: Who sleeps where: the room-sorting arithmetic, with no records or mail.
- `club/settings.py`: The club's settings: its own values from `DATA_DIR/config.json` and the server's environment.
- `club/startup.py`: Opening the club: read the settings, the templates and the saved records, or an import.
- `club/storage.py`: Keeping the club's records on disk and bringing them in from an export.
- `club/timed_work.py`: What happens at a set time, without anyone asking: reminders, lapsed offers, the late window and
- `club/views.py`: How a trip looks to whoever asks.
- `club/web.py`: JSON over HTTP: reads a request, calls the club office, writes the reply. No club rules here.
- `club/wording.py`: The wording of every mail: one text file per kind of mail in `templates/`, read at start.

## Rooms (cabins)

A trip uses rooms once an organiser sends `PUT /trips/{id}/rooms`
(`{"rooms": [{"name", "beds", "accessible"}]}`); other trips are unaffected.

**When members hear.** The plan is a draft, re-sorted on every change, until `cabin_announce_days`
(default 3) before the trip at `reminder_hour`, or until `POST /trips/{id}/cabins/announce`.
Organisers see the draft in `GET /trips/{id}/cabins`; members see no room yet. From then on people
stay put, and only someone whose own room changes is mailed (`room`, `roomchanged`).

**What the sorting does.** In order of weight: hand placements; together groups are never split
(if they cannot fit, none of them gets a bed); step-free people only get accessible rooms (others
may be moved to another bed, otherwise they are listed as unplaced); when beds run short the last
to sign up go without; mutual bunkmates share where possible; then the fill rule.

**Calls.**
- Member: `POST /trips/{id}/bunkmates` with `with` (emails) and/or `accessible` (true/false). What
  is left out is unchanged. Allowed until the trip starts.
- Organiser: `cabins/together` and `cabins/apart` (`member_ids`); `cabins/place` (`member_id`,
  `room`; `null` lifts it); `cabins/announce`.
- The organiser's `GET cabins` also lists `unplaced`, `together` and `wishes`.

**Settings** in `config.json`: `max_bunkmates` (3), `cabin_fill` (`in_order` or `spread`),
`cabin_announce_days` (3). Mail wording: `templates/room.txt`, `roomchanged.txt`, `roomlost.txt`
(the last is sent with kind `roomchanged`).

**Limits.** There are no unmet-wish notices and no mail to someone who never had a bed; check
`unplaced`. Wishes and step-free needs are held per trip and kept with the trip's records.
