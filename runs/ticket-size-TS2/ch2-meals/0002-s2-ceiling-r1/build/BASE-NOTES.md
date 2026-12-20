# The existing service

This folder is a working trip sign-up back end for a walking club (Python, standard library only).
`python3 server.py` starts it. Its HTTP contract is in `BASE-CONTRACT.md`; everything described
there works today and must keep working. The modules, in `club/`:

- `club/__init__.py`: The walking club's trip sign-up: rules, storage, mail and the web layer, kept apart.
- `club/access.py`: Logging in: emailed links and sessions, or a trusted header.
- `club/checks.py`: Reading the values in a request body, refusing in plain words when one is wrong.
- `club/clock.py`: Time: the club's clock (which the tests move through `now.txt`) and how times are written.
- `club/catering.py`: The club's rules for food: who eats what, what to buy, and who must be told.
- `club/meal_checks.py`: Reading meals and diets from a request body.
- `club/meal_office.py`: The office's desk for meals, diets and shopping (part of the club office).
- `club/meal_views.py`: How meals and shopping look to whoever asks; diets are private.
- `club/meals.py`: What the club keeps about food: meals and what has been bought.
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

## Meals

The calls are in `CONTRACT.md` and the decisions behind them in `DECISIONS.md`. Besides those:

- `POST /trips/{id}/meals/{meal_id}/attendance {"eating": false}` marks yourself (and your guest) out.
- `POST /trips/{id}/shopping/done` and `GET /trips/{id}/shopping/print`.
- `PUT /diet` replaces the whole entry: allergies or notes left out are cleared.
- Optional settings in `DATA_DIR/config.json`: `meal_lock_hours` (48), `meal_kinds`,
  `shopping_steps` (`{"g": 50, "ml": 50, "each": 1}`) and `diet_fallbacks`
  (`{"vegetarian": "vegan", "vegan": null}`). Add a diet to the last one to offer it.
  The last two may be given in part.
