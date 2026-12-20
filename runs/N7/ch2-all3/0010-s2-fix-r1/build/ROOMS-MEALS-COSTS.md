# Rooms, meals and trip costs

This adds to the sign-up service described in `BASE-NOTES.md`. The calls are in `CONTRACT.md`, the
client's decisions in `DECISIONS.md` (K = rooms, M = meals, B = costs, X = across all three).

## Where things are

| Module | What it does |
|---|---|
| `club/plans.py` | Plain records kept per trip (room plan, meals, shopping, costs). JSON in and out. No rules. |
| `club/cabins.py` | Rooms and bunkmates: `arrange` seats people after every change; organiser placements, groups, accessible rooms. |
| `club/meals.py` | Diets and fallbacks, headcounts, shopping lists and top-ups, allergy checks, cook/shopper roles, the print sheet. |
| `club/costs.py` | Recording costs, who may see or change them, the settlement, the cost history, the settle/reopen mail. |
| `club/money.py` | Reading an amount as typed, dividing a cost (default splitter), working out payments (default planner). |
| `club/timed_work.py` | Calls `cabins.arrange` and `meals.arrange` for each open trip, on every change and on every tick. |
| `club/office.py` | The methods the web layer calls for all of the above. Same `_work` lock and save as before. |
| `club/web.py` | The routes (the table at the end of `_routes`). |
| `templates/` | Wording of the room, meal and owe mails, and `sheet.txt` for the printed shopping list. |
| `tests/test_rooms_meals_costs.py` | 27 tests through the office. Run: `python3 -m unittest discover -s tests -v` |

Templates are read again each time a batch of mail is written, so an edited file changes the next mail.

## Settings

`DATA_DIR/config.json` (all optional; bad values stop the server at start with one plain line):

- `max_bunkmates` (3), `cabin_fill` (`in_order` or `spread`)
- `meal_lock_hours` (48), `meal_kinds` (breakfast, lunch, dinner, snack)
- `shopping_steps` (`g` 50, `ml` 50, `each` 1; any unit given overrides only that unit)
- `diet_fallbacks` (`{"vegetarian": "vegan", "vegan": null}`; `none` is always a diet)
- `currency_symbol` (`£`), `late_dropout_pays` (true)

Environment: `COST_SPLITTER` (a module with `split(amount_pence, member_ids)`) and
`SETTLEMENT_PLANNER` (a module with `plan(balances)`), both loaded at start.

## Choices where the decisions were silent

- **Accessible need** is recorded per trip, by the member themselves (`POST /trips/{id}/bunkmates`
  with `"accessible": true`).
- **Bunkmates** need a booking on the trip. A new list replaces the old one; the limit counts every
  address named, known or not.
- **Room mails:** `room_placed` (you have a bed) and `room_moved` (your room changed, or you lost your
  bed; the body then says the organiser will find you one). Both name the room and the room-mates by
  short name.
- **Costs visibility:** someone who did not go is refused with 403 (not an empty 200). "Went" means
  going, or a late drop-out who still pays.
- **Payer:** a member may only name themselves as payer; the organiser may name anyone who is a member.
- **Meal cook and shopper** are one member each. Both must be going; a plain member sees the cook's
  short name and no diet detail.
- **Allergy counts** are people with the allergen, counting a guest with their host.
- **Shopping lines** are keyed by the item with case and all spaces removed, plus the unit.
- **Default payments planner** finds the most groups that cancel out and settles each on its own. On
  very large, very mixed trips it takes small groups first and may then use a few more payments.
- **A new mutual request** moves one or both of the two who asked, if beds are free; nobody else moves.
- **Groups** are made with `POST /trips/{id}/cabins/together` (`member_ids`, at least two) and
  taken apart with `DELETE /trips/{id}/cabins/together/{member_id}`.
- **Log:** meal add/change/remove and "finished the shopping" go in `/log`; cost history is separate
  (`GET /trips/{id}/costs/history`, organisers only).

## Not verified here

The sandbox used to build this would not let the server bind a port, so the HTTP layer was checked by
its route table (each sample path resolves to one handler; each handler calls an existing office
method) rather than by real requests. The rules themselves are covered by the test file.
