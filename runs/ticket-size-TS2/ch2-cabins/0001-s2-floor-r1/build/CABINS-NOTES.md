# Rooms for hut weekends

The calls in `CONTRACT.md`, plus what was decided where it was silent.

## For the organiser

- A trip gets a room plan once you `PUT /trips/{id}/rooms`. Sending `[]` removes the rooms.
- The plan then keeps itself up to date: sign-ups, moves off the waiting list, drop-outs, guests,
  wishes and changes to the rooms. People are mailed when their own room is given or changed
  (`kind` `room`), or if they lose their bed (`noroom`). Changes of room-mates are not mailed.
- To step in: `PUT /trips/{id}/cabins/{member_id}` with `{"room": "name"}`. They stay there until
  you send `{"room": null}`, which lets the club move them again. Others may be shuffled to make
  space; the move is refused if someone would be left without a bed.
- `GET .../cabins` also lists `unplaced` (people with a place but no bed), and for each person
  `guest_name`, `pinned` and `asked_for` (member numbers).
- Once the trip starts the plan only changes when you change it.
- Beds do not limit sign-ups: set the trip's `places` to match the beds. A guest needs a bed.

## How people are sorted

- A member and their guest always share a room, even if that means neither gets a bed.
- A wish is not a promise, and one-sided wishes count. Nothing else (such as who is a man or a
  woman) is taken into account: use a move if it matters.
- Sending `bunkmates` again replaces the earlier list; `[]` clears it. Members may send it before
  they have a place. Addresses that are not members' are refused.
- Members see room-mates as "Mary O.", as elsewhere in the service.
