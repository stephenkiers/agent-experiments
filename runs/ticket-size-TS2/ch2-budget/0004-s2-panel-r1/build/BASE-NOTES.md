# The existing service

This folder is a working trip sign-up back end for a walking club (Python, standard library only).
`python3 server.py` starts it. Its HTTP contract is in `BASE-CONTRACT.md`; everything described
there works today and must keep working. The modules, in `club/`:

- `club/__init__.py`: The walking club's trip sign-up: rules, storage, mail and the web layer, kept apart.
- `club/accounts.py`: The club's rules for a trip's money: who shares, who may record costs, and settling up.
- `club/access.py`: Logging in: emailed links and sessions, or a trusted header.
- `club/checks.py`: Reading the values in a request body, refusing in plain words when one is wrong.
- `club/clock.py`: Time: the club's clock (which the tests move through `now.txt`) and how times are written.
- `club/membership.py`: Who belongs to the club. Only organisers add members; nobody registers themselves.
- `club/money.py`: Money as whole pence: reading what a person typed and writing it back.
- `club/notices.py`: Notices: what the club's rules want someone to be told. The post turns them into mail.
- `club/office.py`: The club office: the one door every request and every tick of the clock goes through.
- `club/places.py`: The club's rules for places on a trip: signing up, dropping out, the waiting list and offers.
- `club/planning.py`: Who pays whom (replaceable with `SETTLEMENT_PLANNER`).
- `club/post.py`: The post: turns notices into plain-text mail and delivers it.
- `club/records.py`: What the club keeps: members, trips, bookings, offers, the organiser log and failed mail.
- `club/refusals.py`: A refusal: something the club will not do, told in a plain sentence.
- `club/settings.py`: The club's settings: its own values from `DATA_DIR/config.json` and the server's environment.
- `club/splitting.py`: Dividing one cost (replaceable with `COST_SPLITTER`).
- `club/startup.py`: Opening the club: read the settings, the templates and the saved records, or an import.
- `club/storage.py`: Keeping the club's records on disk and bringing them in from an export.
- `club/timed_work.py`: What happens at a set time, without anyone asking: reminders, lapsed offers, the late window and
- `club/views.py`: How a trip looks to whoever asks.
- `club/web.py`: JSON over HTTP: reads a request, calls the club office, writes the reply. No club rules here.
- `club/wording.py`: The wording of every mail: one text file per kind of mail in `templates/`, read at start.

## Trip costs

The calls are in `CONTRACT.md`. Three more, for organisers:

| Call | What it does |
|---|---|
| `POST /trips/{id}/settle` | Fixes the figures, locks the costs and mails each person who owes. Only once the trip has started; repeating it does nothing. Replies with the settlement. |
| `POST /trips/{id}/reopen` | Unlocks the costs so a mistake can be corrected. Settle again afterwards. |
| `GET /trips/{id}/costs/history` | Every add, change and delete: who, when, before and after. |

`GET /trips/{id}/settlement` also says `settled`: until it is true, the figures can still change.

Settings in `config.json`: `late_dropout_pays` (default true) and `currency_symbol` (default £).
Environment: `COST_SPLITTER` and `SETTLEMENT_PLANNER` name importable modules with
`split(amount_pence, member_ids)` and `plan(balances)`.

Choices made where the club had not said (change them if the club disagrees):

- A cancelled trip's costs are shared by those who held a place when it was called off.
- Someone who did not turn up still pays; there is no way to correct who went.
- Someone owed money who did not go can see their own share and payments, but not the costs.
- After reopening and settling again, only people whose payments changed are mailed.
- Repayments are not recorded, so a new mail after a correction asks people to sort out any difference.
- Mail names who to pay but gives no phone number or bank details.
- A member removed from the club stays in the accounts.
- Costs may be recorded before the trip, for deposits.

Tests: `python3 -m unittest discover tests`.
