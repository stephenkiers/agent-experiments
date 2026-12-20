# Trip costs: extra calls and choices made

`CONTRACT.md` has the calls for costs and settlement. These are added to it.

| Call | Who | What it does |
|---|---|---|
| `POST /trips/{id}/settle` | organiser | Freezes the costs and mails those who owe. Only once the trip has started. Repeating it does nothing. |
| `POST /trips/{id}/reopen` | organiser | Lets costs change again. Settle again afterwards. |
| `GET /trips/{id}/costs/history` | organiser | Every add, change and delete: who, when, figures before and after. |

`GET .../costs` and `GET .../settlement` also say whether the trip is `settled`. Until it is, the
settlement shows what the figures would be today.

## Settings

- `config.json`: `late_dropout_pays` (default true), `currency_symbol` (default `£`).
- Environment: `COST_SPLITTER`, `SETTLEMENT_PLANNER`, each the name of a Python module. See
  `club/splitting.py` and `club/planning.py` for the one function each must have.

## The club's rules, as answered

People who went share each cost equally; a guest is one more head, paid by their host. Late
drop-outs still pay. Odd pennies go to the first in sign-up order. Members record only what they
paid and change only their own entries. Members see only their own share and payments. Those who
owe are mailed once.

## Choices the club has not made (change them if you disagree)

- An organiser may record any member as payer, whether or not they went. A non-member driver or the
  hut cannot be a payer: record whoever will hand the money on.
- "Your own" cost means one with you as payer, including one an organiser entered for you.
- Someone owed money who did not go (and is not on the waiting list) sees the costs they paid and
  their own lines of the settlement, and cannot add or change anything.
- On a cancelled trip, those who had places share what was spent, even if they drop out afterwards.
  It can be settled once its start time has passed.
- Removing someone from the club inside the late window counts as a late drop-out. Their name and
  balance stay on record.
- There is no way to mark someone as a no-show or add an unannounced walker: whoever held a place
  counts as having gone.
- Payments made are not recorded and nobody is chased. No bank details are stored or sent.
- Settled figures stay as they are if settings change. Reopening recalculates with today's settings
  and sends no new mail, so tell people yourself if their amount changes.
- Trips are not netted against each other.
