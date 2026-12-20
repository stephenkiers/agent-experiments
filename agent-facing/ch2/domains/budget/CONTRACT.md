# Contract: trip costs

New calls only. Everything in the sign-up contract is unchanged. Anything this file does not state
is yours to decide, or to ask about. Amounts in replies are whole pence in the `*_pence` fields.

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

## Mail

Mail is sent as soon as the event happens.
