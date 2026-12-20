# Rooms and bunkmates

Added to the sign-up service. The calls in `BASE-CONTRACT.md` are unchanged. The rules are in
`club/cabins.py`, the sorting itself in `club/rooming.py`.

## Calls

| Call | Who | Body |
|---|---|---|
| `PUT /trips/{id}/rooms` | organiser | `{"rooms": [{"name", "beds", "accessible": false}]}` |
| `POST /trips/{id}/bunkmates` | member | `{"with": [emails], "accessible": false}`, either or both |
| `GET /trips/{id}/cabins` | logged in | |
| `POST /trips/{id}/cabins/together` | organiser | `{"member_ids": [...]}` |
| `POST /trips/{id}/cabins/place` | organiser | `{"member_id", "room"}`, `null` lifts it |

An organiser may add `"member_id"` to `bunkmates` to enter wishes for someone else. `with`
replaces that member's earlier list (`[]` withdraws it). A part left out is unchanged.

The organiser's view of the plan also has `unplaced`, `together` and `requests`.

## When rooms are sorted and mailed

**Rooms are sorted, and members mailed, as soon as you enter them.** A settled plan is not
reshuffled, so wishes and keep-together sets count best if they are in before the rooms are.
After that the plan is kept up to date until the trip starts.

## Decisions taken where the club had not said (worth checking)

- Together: a call naming two or more joins them with any set they are already in. A call naming
  **one** person releases them, which is how to correct a mistake.
- Together sets only move their own members. If only some are going, they get beds now; if the
  others join and no room can take them all, none of them has a bed.
- Placing one of a set by hand: the others follow if there is space, otherwise they are unplaced.
  Place each by hand to split them deliberately.
- Someone who cannot manage stairs, with no accessible bed to be had, is left unplaced.
- The accessible need is per trip and takes effect on the member's word.
- When beds run short, mutual wishes come first, then earlier sign-ups.
- Cutting beds or removing a room is accepted: only those affected move, and their hand
  placements there are dropped.
- Dropping out ends a hand placement. Leaving the club erases wishes and the accessible need.
- A cancelled or started trip keeps its plan. After the start you can still place people.
- Losing a bed sends a third mail, `roomlost`.

## Settings and wording

`max_bunkmates` (default 3) in `DATA_DIR/config.json`, read at start. Mail wording is in
`templates/roomed.txt`, `roomchanged.txt` and `roomlost.txt`, with `$name`, `$trip_title`,
`$trip_time`, `$room`, `$mates` and `$club_name`.
