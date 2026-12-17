# Food on trips

The calls in `CONTRACT.md`, plus the choices made where it (and the club's answers) said nothing.

## Extra calls and fields

| Call | Who | What |
|---|---|---|
| `POST`/`PATCH` meal: `variants`, `cook`, `shopper` | organiser | `variants` is `{"vegan": [ingredients]}`; `cook` and `shopper` are member ids of people going, or null |
| `POST /trips/{id}/meals/{meal_id}/attendance` `{"eating": false}` | member going | organisers may add `member_id` |
| `POST /trips/{id}/shopping/done` | organiser, shopper | records what is bought; press again after a top-up |
| `DELETE /trips/{id}/shopping/done` | organiser, shopper | undoes a mistaken press |
| `PUT /trips/{id}/guest-diet` `{"diet", "allergies"}` | the member | organisers may add `member_id` |
| `PUT /diet` with `member_id` | organiser | for someone who phones; notes are not taken |

## Rules

- A guest with nothing recorded counts as diet `none` with no allergies. Organisers see `"recorded": false`
  for them, and for members who have never answered.
- `PUT /diet` without `allergies` or `notes` keeps the old ones; `[]` clears allergies.
- Allergy words ignore capitals and plurals, use `allergy_synonyms`, and are also looked for in ingredient
  names. This errs towards warning (a milk allergy flags "coconut milk").
- Allergy flags do not change the shopping: food is still bought for everyone until the meal is changed.
- From `meal_lock_hours` before the start, names, kinds and ingredients are fixed. Cook, shopper, attendance
  and shopping can change until the start. Started and cancelled trips are fixed and send no food mail.
- Food mails go to the trip's contacts (and cook or shopper) and are signed by the club, so they name nobody.
- Removing a member deletes their diet record. Notes are never in any view but their own, nor in `/export`
  (so they do not survive a restore from an export).

## Settings in `DATA_DIR/config.json`

| Setting | Default |
|---|---|
| `meal_lock_hours` | `24` |
| `meal_kinds` (replaces the list) | `["breakfast", "lunch", "dinner", "snack"]` |
| `diet_fallbacks` (adds to the default) | `{"vegetarian": "vegan", "vegan": null}` |
| `shopping_steps` (adds to the default) | `{"g": 50, "ml": 50, "each": 1}` |
| `allergy_synonyms` (adds to the default) | see `club/settings.py` |

Example: `{"diet_fallbacks": {"pescatarian": "vegetarian"}}`. If a diet or kind is later removed, saved entries
still load; someone on a removed diet is treated as eating the main ingredients (allergies are still checked).
