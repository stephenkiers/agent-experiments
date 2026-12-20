# Meals, diets and shopping

The calls are in `CONTRACT.md`. The code is in `club/food.py` (who eats what, warnings, shopping),
`club/menu.py` (changes to meals and diets) and `club/timed_work.py` (the allergy mail).

## Choices made where the contract is silent

- Organisers plan meals. Anyone logged in can read meals and the shopping list.
- Only organisers see other people's diets, allergies and notes. They are in `GET /export` too, and
  are erased when a member is removed.
- A meal is for everyone with a place, guests included, not the waiting list. A cancelled trip
  feeds nobody, and its meals can be removed but not added or changed.
- `PUT /diet` keeps whatever it leaves out. Send `[]` or `""` to clear allergies or notes.
- `GET /diet` also returns `allergies` and `notes`.
- The shopping list omits items with nothing to buy and rounds `each` up to whole ones.

## Extra fields

- A meal may have `"suits": "vegetarian"` or `"vegan"`. Without it, vegetarians and vegans are
  warned about that meal.
- A meal may have `"instead_of": <meal id>`, making it the alternative dish. People who cannot eat
  the main dish move to it, and headcounts and shopping follow. Remove it before its main dish.
- For organisers, `GET /trips/{id}/meals` also gives each meal's `eaters` and `warnings`.

## Allergy mail (kind `allergy`, `templates/allergy.txt`)

Goes to the trip's contacts as soon as someone with a place is down to eat something they may be
allergic to, on trips not yet started. Each clash is mailed once.

## Limits

Matching is by words, not food knowledge: it will not know that satay holds peanuts or that bread
holds gluten unless the ingredient is tagged. Guests have no recorded diet. Organisers cannot enter
a diet for someone else.
