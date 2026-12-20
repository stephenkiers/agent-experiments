# The existing service

This folder is a working trip sign-up back end for a walking club (Python, standard library only).
`python3 server.py` starts it. Its HTTP contract is in `BASE-CONTRACT.md`; everything described
there works today and must keep working. The modules, in `club/`:

- `club/__init__.py`: The walking club's trip sign-up: rules, storage, mail and the web layer, kept apart.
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

The calls are in `CONTRACT.md`; what members and organisers can do is summed up at the top of
`club/costs.py`. Three modules were added:

- `club/costs.py`: recording costs, who shares them, the settlement, settling and reopening.
- `club/sharing.py`: the swappable parts, how one cost is divided and who pays whom.
- `club/money.py`: reading typed amounts and writing them in mails.

Calls added beyond `CONTRACT.md` (all need a session):

| Call | Who | Reply |
|---|---|---|
| `POST /trips/{id}/settle` | organiser, once the trip has started or is cancelled | 200, the settlement |
| `POST /trips/{id}/reopen` | organiser | 200 |
| `GET /trips/{id}/costs/history` | organiser | 200 `{"history": [...]}` |

The cost list and settlement replies also carry `settled` and `names` (member number to short name).

Settings in `DATA_DIR/config.json`: `late_dropout_pays` (default `true`) and `currency_symbol`
(default `£`). Environment: `COST_SPLITTER` and `SETTLEMENT_PLANNER`, each the name of a module
replacing that part (see `club/sharing.py`).

Choices made where the club had not said:

- A cancelled trip's costs (a lost deposit, say) are shared by those who had a place when it was
  cancelled.
- Settling again after a correction mails only the people whose payments changed.
- Settled figures stay as they were, whatever settings change later. Reopening works them out afresh.
- A member removed from the club keeps their costs and debts.
- A guest taken off inside the late window is still paid for, as a late drop-out would be.
- Late drop-outs from before this feature was installed were not recorded, so they are not charged.
- Not built: recording who has paid, refunds (lower the cost instead), club subsidies, payment
  reminders, netting across trips.
