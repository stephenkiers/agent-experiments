# Rooms and bunkmates

The calls in `CONTRACT.md`, plus the choices made where neither it nor the client's answers settle
the matter. Change any the club would rather have otherwise.

## Code

- `club/cabins.py`: what is kept for each trip.
- `club/sorting.py`: the sorting, a pure function; its order of priorities is at the top.
- `club/rooming.py`: what members and organisers may do, announcing and mailing.

## When people are told

The plan is a draft, re-sorted whenever anything changes, until it is announced: `cabin_announce_days`
(default 3) before the trip at `reminder_hour`, or with `POST /trips/{id}/cabins/announce`. Members can
see their draft room in the meantime. After that it is settled. Rooms added to a trip already inside
those days are announced at once.

Mails: `room`, `room_changed`, and `room_lost` (had a room, now no bed). Placeholders: `$name`,
`$trip_title`, `$trip_time`, `$room`, `$old_room`, `$mates`, `$signed`.

## Calls added beyond the contract

| Call | Who | Body |
|---|---|---|
| `POST /trips/{id}/cabins/place` | organiser | `{"member_id", "room"}`; `null` lifts the pin |
| `POST /trips/{id}/cabins/together` | organiser | `{"member_ids": [...]}` |
| `POST /trips/{id}/cabins/apart` | organiser | `{"member_ids": [...]}`: undoes the above |
| `POST /trips/{id}/cabins/announce` | organiser | |

`bunkmates` takes `with`, `accessible`, or both; what is left out is unchanged, `[]` or `false` clears.
An organiser may add `member_id` to record it for a member.

The organiser's cabins view also has `unplaced`, `requests` (with `unmet`), `together`, `announced`,
and phone, guest, pin and accessibility on each person.

## Settings (`DATA_DIR/config.json`)

`max_bunkmates` (3), `cabin_fill` (`in_order` or `spread`), `cabin_announce_days` (3).

## Choices made

- Wishes, accessible need, pins and groups belong to one trip. Dropping out keeps them, unused.
- With no accessible bed to be had, a member who cannot manage stairs is left unplaced, not put upstairs.
- A mutual pair that fits no room is split; a member and guest never are.
- A closed or smaller room re-houses only the people it affects; a pin to a removed room is dropped.
- Organisers are not mailed about the plan; `unplaced` in the view is where to look.
- Not done: "never share" pairs, rooms per night, saved hut layouts, printable lists.
