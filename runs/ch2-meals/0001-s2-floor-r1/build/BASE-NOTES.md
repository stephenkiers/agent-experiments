# The existing service

This folder is a working trip sign-up back end for a walking club (Python, standard library only).
`python3 server.py` starts it. Its HTTP contract is in `BASE-CONTRACT.md`; everything described
there works today and must keep working. The modules, in `club/`:

- `club/__init__.py`: The walking club's trip sign-up: rules, storage, mail and the web layer, kept apart.
- `club/access.py`: Logging in: emailed links and sessions, or a trusted header.
- `club/checks.py`: Reading the values in a request body, refusing in plain words when one is wrong.
- `club/clock.py`: Time: the club's clock (which the tests move through `now.txt`) and how times are written.
- `club/food.py`: Food on trips: meals, diets, the shopping list and allergy warnings.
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

## Food on trips

The calls are in `CONTRACT.md`. Choices made where it says nothing:

- **Who can do what.** Organisers plan meals and see the shopping list. Any member can list a trip's
  meals and is shown clashes with their own allergies only. Each member sets their own diet.
- **Extra call.** `GET /trips/{id}/diets` (organisers): who is eating, their diet, allergies and
  notes, and the guests to ask.
- **Extra ingredient field.** `"diets": ["vegetarian", "vegan"]` gives an ingredient to those diets
  only. Without it, everyone gets it.
- **Headcount** is the places taken, guests included. Guests have no recorded diet and count as `none`.
- **`PUT /diet`** keeps the old allergies and notes if they are left out. Send `[]` or `""` to clear.
- **Allergy mail** (kind `allergy`) goes to the trip's contacts as soon as a clash appears on a trip
  that has not started, whatever caused it. Each clash is told once.
- **Allergy matching** compares words. It cannot know what is in a food whose allergens were not
  entered, so it is a help and not a guarantee.
- **Shopping** adds up like items with the same unit; `each` is rounded up. It does not convert units.
- **Privacy.** A removed member's diet is deleted. `GET /export` includes diets, so keep export files safe.

Run the tests with `python3 -m unittest discover tests`.
