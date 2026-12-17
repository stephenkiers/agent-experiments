# Contract: meals (additions)

Everything in the sign-up `CONTRACT.md` stays as it is. This file only adds. Anything it does not
state is yours to decide, or to ask about.

## Meals

| Call | Body | Reply |
|---|---|---|
| `POST /trips/{id}/meals` | `{"name": "...", "kind": "dinner", "ingredients": [{"item": "rice", "per_person": 100, "unit": "g"}]}` | 201 `{"id": N}` |
| `GET /trips/{id}/meals` | none | 200 `{"meals": [{"id", "name", "kind", "ingredients", "headcount"}]}` |
| `PATCH /trips/{id}/meals/{meal_id}` | any of the fields above | 200 |
| `DELETE /trips/{id}/meals/{meal_id}` | none | 200 |

- `unit` is one of `g`, `ml`, `each`. `per_person` is a number.
- An ingredient may also carry `"allergens": ["peanut"]`, a list of words.
- `headcount` is the number of people the meal is for.

## Diets

| Call | Body | Reply |
|---|---|---|
| `PUT /diet` | `{"diet": "none"}`, `"vegetarian"` or `"vegan"`; optionally `"allergies": ["peanut"]` (a list of words) and `"notes": "free text"` | 200 |
| `GET /diet` | none | 200 `{"diet": "..."}` |

## Shopping

| Call | Reply |
|---|---|
| `GET /trips/{id}/shopping` | 200 `{"items": [{"item", "quantity", "unit"}]}` |

Mail is sent as soon as the event happens.

A refused call gets a 4xx status and a JSON body with a plain sentence, as for the rest of the contract.
Names not given here (extra fields, extra endpoints, settings, mail kinds) are yours to choose, or to ask about.
