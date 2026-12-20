# Contract: rooms, meals and trip costs

New calls only. Everything in the sign-up `CONTRACT.md` stays as it is. Anything this file does not
state is yours to decide, or to ask about. Amounts in replies are whole pence in the `*_pence` fields.

## Rooms and bunkmates

A "room" is a named space with a number of beds. Names are unique within a trip.

| Call | Who | Body | Reply |
|---|---|---|---|
| `PUT /trips/{id}/rooms` | organiser | `{"rooms": [{"name", "beds"}]}` | 200 |
| `POST /trips/{id}/bunkmates` | member | `{"with": ["email", ...]}` | 200 |
| `GET /trips/{id}/cabins` | anyone logged in | | 200, see below |

- `PUT .../rooms` replaces the trip's rooms with the list sent.
- `GET .../cabins` asked by an organiser: `{"rooms": [{"name", "beds", "occupants":
  [{"member_id", "name"}]}]}`.
- `GET .../cabins` asked by a member: `{"room": "name" or null, "mates": [{"name"}]}`.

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

## Costs

| Call | Who | Body | Reply |
|---|---|---|---|
| `POST /trips/{id}/costs` | member on the trip, or organiser | `{"description", "amount", "paid_by"}`; `paid_by` is a member id | 201 `{"id": ...}` |
| `GET /trips/{id}/costs` | member on the trip, or organiser | | 200 `{"total_pence", "costs": [ ... ]}` |
| `PATCH /trips/{id}/costs/{cost_id}` | member on the trip, or organiser | any of `description`, `amount`, `paid_by` | 200 |
| `DELETE /trips/{id}/costs/{cost_id}` | member on the trip, or organiser | | 200 |

`amount` is what a person would type: a string or a number. A cost in `costs` has `id`,
`description`, `amount_pence` and `paid_by`.

## Settling up

| Call | Who | Body | Reply |
|---|---|---|---|
| `GET /trips/{id}/settlement` | member on the trip, or organiser | | 200, as below |

A settlement has `total_pence`, `shares` and `payments`.

- `shares`: one for each member who owes or has paid anything, each
  `{"member_id", "owes_pence", "paid_pence", "balance_pence"}`. `balance_pence` is what they paid
  minus what they owe.
- `payments`: who pays whom, each `{"from", "to", "amount_pence"}`, `from` and `to` being member ids.

## Mail and refusals

Mails about rooms are written like any other mail. Their `kind` is for you to choose. A mail about
someone's room is addressed to that person and its body names the room. Mail is sent as soon as the event happens.

A refused call gets a 4xx status and a JSON body with a plain sentence, as for the rest of the contract.
Names not given here (extra fields, extra endpoints, settings, mail kinds) are yours to choose, or to ask
about. Anything else a person would need the person will give in passing when you ask about the decision
it belongs to.
