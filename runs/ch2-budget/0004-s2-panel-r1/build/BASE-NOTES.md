# The existing service

This folder is a working trip sign-up back end for a walking club (Python, standard library only).
`python3 server.py` starts it. Its HTTP contract is in `BASE-CONTRACT.md`; everything described
there works today and must keep working. The modules, in `club/`:

- `club/__init__.py`: The walking club's trip sign-up: rules, storage, mail and the web layer, kept apart.
- `club/accounts.py`: Trip costs: who shares them, who may touch them, settling up.
- `club/money.py`: Reading typed amounts and writing them for members.
- `club/splitting.py`: How a cost is divided (swap with `COST_SPLITTER`).
- `club/planning.py`: Who pays whom (swap with `SETTLEMENT_PLANNER`).
- `club/parts.py`: Loading a swapped-in module.
- `club/access.py`: Logging in: emailed links and sessions, or a trusted header.
- `club/checks.py`: Reading the values in a request body, refusing in plain words when one is wrong.
- `club/clock.py`: Time: the club's clock (which the tests move through `now.txt`) and how times are written.
- `club/membership.py`: Who belongs to the club. Only organisers add members; nobody registers themselves.
- `club/notices.py`: Notices: what the club's rules want someone to be told. The post turns them into mail.
- `club/office.py`: The club office: the one door every request and every tick of the clock goes through.
- `club/places.py`: The club's rules for places on a trip: signing up, dropping out, the waiting list and offers.
- `club/post.py`: The post: turns notices into plain-text mail and delivers it.
- `club/records.py`: What the club keeps: members, trips, bookings, offers, the organiser log and failed mail.
- `club/refusals.py`: A refusal: something the club will not do, told in a plain sentence.
- `club/settings.py`: The club's settings: its own values from `DATA_DIR/config.json` and the server's environment.
- `club/startup.py`: Opening the club: read the settings, the templates and the saved records, or an import.
- `club/storage.py`: Keeping the club's records on disk and bringing them in from an export.
- `club/timed_work.py`: What happens at a set time, without anyone asking: reminders, lapsed offers, the late window and
- `club/views.py`: How a trip looks to whoever asks.
- `club/web.py`: JSON over HTTP: reads a request, calls the club office, writes the reply. No club rules here.
- `club/wording.py`: The wording of every mail: one text file per kind of mail in `templates/`, read at start.

## Trip costs

The calls are in `CONTRACT.md`. Besides those, there are three more:

| Call | Who | Does |
|---|---|---|
| `POST /trips/{id}/settle` | organiser | Once the trip has started: fixes the figures and mails each person who owes. Again: nothing new. |
| `POST /trips/{id}/reopen` | organiser | Lets costs be corrected. Settling again mails only those whose payments changed. |
| `GET /trips/{id}/costs/history` | organiser | Every add, change and delete: who, when, before and after. |

Rules worth knowing (the reasons are the client's answers in `ANSWERS.md`):

- Everyone with a place shares every cost, a guest as one more head paid by their member. No-shows pay.
- Giving up a place inside `late_window_hours` still pays if `late_dropout_pays` (default true) was on
  at the time. So does dropping out of a cancelled trip, or being removed from the club in that window.
- A cancelled trip's costs are shared by those who had places; settle it after its start time.
- A member enters only what they paid themselves, and changes only entries they both made and paid.
  Organisers can do anything, including naming anyone as payer.
- Members see the costs and total, but only their own share and payments. People who did not go see nothing.
- Amounts must be above zero; record a refund by lowering the cost it came from.
- Payments made are not recorded. After a correction the figures do not allow for money already handed over.
- Settings: `currency_symbol` (default `£`) and `late_dropout_pays` in `config.json`.
