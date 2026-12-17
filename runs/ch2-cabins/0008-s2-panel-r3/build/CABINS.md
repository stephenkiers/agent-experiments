# Rooms on hut weekends

`CONTRACT.md` describes the basic calls and `ANSWERS.md` what the club asked for. This file says
how the service behaves where the choice was left to us, so the committee can change its mind.

## Calls

| Call | Who | Body |
|---|---|---|
| `PUT /trips/{id}/rooms` | organiser | `{"rooms": [{"name", "beds", "accessible": false}]}` |
| `POST /trips/{id}/bunkmates` | member (organiser may add `member_id`) | `{"with": [emails], "accessible": true}`, either part alone |
| `POST /trips/{id}/cabins/together` | organiser | `{"member_ids": [...]}` |
| `POST /trips/{id}/cabins/place` | organiser | `{"member_id", "room"}`; `"room": null` lifts it |
| `GET /trips/{id}/cabins` | anyone logged in | |

The organiser's view also has `unplaced`, `together`, `wishes`, `announced` and `announce_at`,
and marks each occupant's phone, guest, accessible need and hand placement.

## Settings (`DATA_DIR/config.json`)

| Setting | Default | Meaning |
|---|---|---|
| `cabin_fill` | `in_order` | `in_order` fills rooms in turn; `spread` uses the emptiest |
| `max_bunkmates` | 3 | how many people one member may name |
| `rooms_days` | 7 | days before the trip (at `reminder_hour`) when rooms are announced |

Mail wording is in `templates/room.txt`, `room_lost.txt` and `unplaced.txt`.

## Choices made

- **Draft, then settled.** The plan is made as soon as there are rooms, and both organisers and
  members can see it. Until it is announced, a new mutual wish or group may re-sort it (a sign-up
  or drop-out never does). At the announcement it is re-sorted only if that seats or pairs more
  people. No approval is needed. After that, nobody is moved just to meet a wish.
- **Mail** goes to someone only when their own room changes, including losing it. The trip's
  contacts are mailed when someone new is without a bed after the announcement.
- **Accessible need** is said for each trip. If no accessible bed can be found, someone new is left
  unplaced; someone who already has a bed keeps it.
- **Together groups** apply to one trip. Listing people again replaces their old group; a list of
  one frees that person; an empty list clears all groups. If only some of a group have a place,
  those are seated; one who joins later and does not fit beside them is left unplaced.
- **Guests** need the second bed in the same room. If adding a guest overfills a room, that member
  is moved to where both fit (not away from a group or a hand placement), or left unplaced.
- **Wishes** can be sent by any member until the trip starts. Roommates are not moved to follow
  someone who moves for an accessible room.
- **Started or cancelled** trips are frozen: no changes and no room mail.

## Not done

No "keep apart" requests, printable door list, saved hut layouts or different rooms per night.
