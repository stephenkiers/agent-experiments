# Cabins: how it behaves

The calls in `CONTRACT.md`, plus those below. `club/seating.py` sorts, `club/cabins.py` holds the rules.

| Call | Who | Body |
|---|---|---|
| `POST /trips/{id}/bunkmates` | member | `{"with": [emails]}` and/or `{"accessible": true}`; what is left out is unchanged |
| `PUT /trips/{id}/rooms` | organiser | rooms may carry `"accessible": true` |
| `POST /trips/{id}/cabins/place` | organiser | `{"member_id", "room"}`; `"room": null` lifts it |
| `POST /trips/{id}/cabins/together` | organiser | `{"member_ids": [...]}`; overlapping groups merge; one id alone leaves its group |

The organiser's `GET .../cabins` also gives phones, guests, who was placed, who needs an accessible
room, the groups, and `unplaced`. Look at `unplaced` before the trip.

Settings in `DATA_DIR/config.json`: `max_bunkmates` (3), `cabin_fill` (`in_order` or `spread`).
Mail wording: `templates/room.txt` and `templates/room_changed.txt`.

## Choices made where the record was silent

- The plan is sorted as things happen, not once at the end.
- A new mutual request between people already in different rooms moves only those two (and anyone
  kept together with them), and only into free beds.
- Someone who needs an accessible room and cannot be given one is left unplaced rather than sent
  upstairs. If they already had a bed, they keep it (`needs_accessible` shows in a room that is not).
- Someone who loses their bed (rooms cut, guest added, group too big) is **not** mailed: there are
  only the two room mails. They appear in `unplaced`.
- A placement that can no longer be honoured (room removed or cut, guest added with no bed spare,
  group grown too big for it) is dropped.
- A guest is not listed among room-mates.
