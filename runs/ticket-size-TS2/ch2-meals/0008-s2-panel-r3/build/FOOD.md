# Food on trips

Adds meals, diets and shopping to the sign-up service. The calls are in `CONTRACT.md`; this is
what an organiser or the next maintainer needs on top of it.

## Extra calls and fields

- A meal may also have `variants` (`{"vegan": [ingredients]}`, each a complete list for that diet),
  `cook` and `shopper` (member numbers of people with a place, or `null`).
- `GET /trips/{id}/meals` adds `diet_counts` and `allergy_flags` (`[{"allergen", "count"}]`) for
  organisers and that meal's cook, and a `people` list for organisers.
- `POST /trips/{id}/meals/{meal_id}/attendance` with `{"eating": false}` (or `true`).
- `POST /trips/{id}/shopping/done` records what was bought; after that each line has a `top_up`.
  `DELETE` on the same address undoes a tick made by mistake.
- Organisers may add `member_id` to `PUT /diet` or to attendance, for someone who phones.
- Mail kinds: `meal_allergy`, `meal_cook_gone`, `meal_top_up` (wording in `templates/`).

## Settings (`DATA_DIR/config.json`, then restart)

| Setting | Default | Meaning |
|---|---|---|
| `meal_lock_hours` | 48 | Meals and ingredients are fixed from this long before the start. |
| `shopping_steps` | `{"g": 50, "ml": 50, "each": 1}` | Each shopping line is rounded up to these. |
| `diet_fallbacks` | `{"vegetarian": ["vegan"]}` | What a diet may eat when it has no variant of its own. |
| `diets` | `[]` | Extra diet names. Any diet named in `diet_fallbacks` counts too. |

To add pescatarian: `{"diet_fallbacks": {"pescatarian": ["vegetarian", "vegan"]}}`.

## Limits to know about

- **Allergy checking is a safety net, not a guarantee.** It reads each ingredient's `allergens` and
  its name, and knows a few equivalents (`club/food.py`). It cannot know that pesto holds nuts
  unless someone lists it.
- **Guests have nothing recorded.** They are counted as eating the main dish. Ask the host about
  allergies. `people` shows who brings a guest.
- **A member who has filled nothing in** shows `"recorded": false` and is counted as eating anything.
- After the lock, a new allergy clash is still mailed, but has to be sorted out outside the app.
- Notes are only ever shown to their writer. They are saved on disk but left out of `/export`, so a
  club restored from an export has no notes. Removing a member deletes their diet, allergies and notes.
