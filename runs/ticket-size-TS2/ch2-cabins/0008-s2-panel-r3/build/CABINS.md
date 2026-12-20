# Rooms on hut trips

Adds to `BASE-CONTRACT.md`. The calls are in `CONTRACT.md` and below; the rules are described at
the top of `club/sorting.py`.

## Running a hut trip

Rooms are filled **as soon as there are rooms and people with places**, and each person is mailed
their room at once. After that they stay put. So a wish only shapes the plan for someone who has
no bed yet: **add the rooms after people have signed up and named each other** (and after marking
couples and carers). Anything later can be fixed by placing people by hand.

## Calls

| Call | Who | Body |
|---|---|---|
| `PUT /trips/{id}/rooms` | organiser | `{"rooms": [{"name", "beds", "accessible"}]}` |
| `POST /trips/{id}/bunkmates` | member (organiser may add `member_id`) | `{"with": [emails], "accessible": true}`, either part alone |
| `POST /trips/{id}/cabins/together` | organiser | `{"member_ids": [...]}` |
| `POST /trips/{id}/cabins/place` | organiser | `{"member_id", "room"}`; `"room": null` lifts it |
| `GET /trips/{id}/cabins` | anyone logged in | |

The organiser's view also lists `unplaced`, `together`, `placed_by_hand` and `need_accessible`.
A guest is shown with their host's `member_id` and `"guest": true`.

Settings in `DATA_DIR/config.json`: `cabin_fill` (`in_order`, the default, or `spread`) and
`max_bunkmates` (3).

## Decisions taken where the club had not said

- A together group stays in one room or has no beds, even if that means moving or unbedding the
  group after it was told (someone joins it, a room shrinks, or it is marked late). Other people
  are never moved to make space for it.
- A new together group replaces any group sharing a member; posting one person dissolves theirs.
- A member and their guest are never split.
- If someone cannot manage stairs and no accessible bed can be found, they (and their group) are
  unplaced. The need is recorded per trip; `"accessible": false` withdraws it.
- A hand placement may put someone upstairs, but never overfills (409). If the room is removed the
  placement is dropped. If it shrinks, placements keep their beds longest.
- Someone who loses their bed but is still going is mailed (`no_room`). Drop-outs and cancellations
  get no extra room mail.
- The reminder names the room.
- Once a trip starts or is cancelled the plan is frozen and room changes get a 409.
- There are no unisex, age, bed-type or per-night rules.
