# Food on trips

Adds to the service described in `BASE-NOTES.md`; the calls the client named are in `CONTRACT.md`.

## Modules (in `club/`)

- `meals.py`: what is kept (meals, ingredients, diets).
- `food.py`: the rules (who eats what, allergy clashes, shopping, top-ups, lost cooks and shoppers).
- `meal_checks.py`: reading request bodies.
- `meal_desk.py`: the office methods for the food calls.

## Calls beyond `CONTRACT.md`

| Call | Who | Notes |
|---|---|---|
| meal `variants`, `cook`, `shopper` | organiser | `variants` is `{"vegan": [ingredients]}`; `cook` and `shopper` are member numbers or null |
| `PUT /members/{id}/diet` | organiser | for someone who can't use the service |
| `POST /trips/{id}/meals/{mid}/attendance` | going member, or organiser with `member_id` | `{"eating": false}` |
| `POST /trips/{id}/shopping/done` | organiser or shopper | covers the whole trip; again after a top-up |
| `DELETE /trips/{id}/shopping/done` | organiser or shopper | undoes a mistake (forgets all that was marked bought) |
| `GET /trips/{id}/shopping/print` | organiser or shopper | `text` is the sheet to print |

## Settings (`DATA_DIR/config.json`, then restart)

What you write is added to the defaults, entry by entry.

```json
{
  "diet_fallbacks": {"pescatarian": "vegetarian"},
  "shopping_steps": {"g": 500},
  "allergen_groups": {"nuts": ["peanut", "almond", "pine nut"]},
  "trip_length_days": 3
}
```

A diet exists if it is `none` or listed in `diet_fallbacks`. Food mail stops `trip_length_days`
after a trip starts.

## Decisions worth knowing

- **Allergens are only what organisers tag** on an ingredient; item names are not read.
  Spelling is matched loosely (`Peanuts` = `peanut`) and groups come from `allergen_groups`.
- Guests and members who never gave a diet count as `unknown` and eat the main ingredients. Their
  allergies are not known, so nothing flags for them.
- Diet `notes` are accepted but **not stored**, since nobody is allowed to read them.
- Diets and allergies are deleted when a member is removed. They are in `GET /export`
  (organisers only) so that a restore does not lose them, so treat export files as medical data.
- Leaving out `allergies` when saving a diet keeps the old ones; `[]` clears them.
- Not built: reusing meals, meal dates, prices, automatic emailing of the list, asking members to
  fill in their diet. The club may want to tell members who can see their diet, or ask consent.
