# Rooms, meals and trip costs: where things live

This is the maintainers' note for the three additions in `CONTRACT.md` (on top of the sign-up service
in `BASE-NOTES.md`). The rules are in `DECISIONS.md`; each module's docstring names the decisions it
carries.

## Modules

| Module | What it holds |
|---|---|
| `club/cabins.py` | Rooms, bunkmate requests, organiser pins, groups, and the plan that seats people (K1–K14). |
| `club/meals.py` | Meals, diets, who eats what, allergy flags, cooks who left, shopping and the print sheet (M1–M13). |
| `club/costs.py` | Costs, who went, the settlement, settling and reopening, owe mails (B1–B13). |
| `club/shares.py` | How one cost is divided (B8). Swap with `COST_SPLITTER`. |
| `club/payments.py` | Who pays whom (B7). Swap with `SETTLEMENT_PLANNER`. |
| `club/records.py` | The stored shape of rooms, meals, shopping and costs, saved with each trip and in `GET /export`. |
| `club/checks.py` | Reading amounts as typed (B4), word lists, member numbers. |
| `club/settings.py` | New `config.json` keys, each checked at start. |
| `club/timed_work.py` | Calls the room plan and the meal upkeep on every step of the club's work. |

Mail: each kind has a file in `templates/` (`room`, `room_gone`, `meal_allergy`, `meal_cook_gone`,
`meal_topup`, `owe`), and `sheet.txt` is the printed shopping sheet. Editing a file changes the mail.

## Settings

`config.json` keys (defaults in brackets): `max_bunkmates` (3), `cabin_fill` (`in_order`, or `spread`),
`meal_lock_hours` (48), `meal_kinds` (breakfast, lunch, dinner, snack), `shopping_steps` (g 50, ml 50,
each 1; an item name may be added to override one item), `diet_fallbacks` (vegetarian → vegan, vegan → none),
`currency_symbol` (£), `late_dropout_pays` (true).

Environment: `SETTLEMENT_PLANNER` and `COST_SPLITTER` name a module that provides `plan(balances)` and
`split(amount_pence, member_ids)`. A missing module or function stops the server at start.

## Judgement calls (where the decisions were silent)

- **Guests** eat, and are allergic to, what their host eats. The host answers for them.
- **Late drop-outs** are kept in `Trip.late_leavers`. They leave the room plan and the meal headcount,
  and still share costs if `late_dropout_pays` is set.
- **Owe mail:** one mail per payment. Someone who pays two people gets two mails.
- **Re-settling** after a reopen is a new settlement, so it mails again.
- **Groups:** if a group member joins later and the group's room is full, the whole group is placed
  again, or left without beds if no room fits all of them (K12 before K8).
- **Accessible need:** someone who needs no stairs is never put in a plain room. If no accessible room
  can be cleared for them, they stay unplaced and the organiser sees them.
- **Room mails** name the room and the room's short names at the moment of the change.
- **Pins** are for people going. A drop-out removes their pin.
- **Costs:** a waiting member can record a cost, because they are on the trip, but cannot see the costs
  until they go (B6).
- **Shopping lines:** items match ignoring case and spaces; the first spelling seen is shown.
- **Payment planner:** exact for up to 12 people with a balance. Above that it uses a quicker sweep, which
  may make more payments than the least possible. Swap in a planner if that matters for a large trip.

## Checking it

`python3` standard library only. The rules were exercised in-process (routing table plus office) against
a fresh data folder: rooms, bunkmates, pins, groups, meals, diets, shopping, costs, a late drop-out,
settling, a restart (no mail repeated) and an import (same plan, no mail).
