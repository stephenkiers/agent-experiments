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
- `club/larder.py`: What is kept about food: meals, diets and what has been bought.
- `club/kitchen.py`: The rules for food: who eats what, allergy clashes, shopping and top-ups.
- `club/allergens.py`: Loose matching of free-typed allergy words against ingredients.
- `club/food_desk.py`: The food side of the club office (meals, diets, shopping, attendance).
- `club/food_views.py`: Who sees what about food.
- `club/food_checks.py`: Reading food values from a request body.

## Meals

Extra calls beyond `CONTRACT.md`:

- `POST /trips/{id}/meals/{meal_id}/attendance` `{"eating": false}`. An organiser may add `member_id`.
- `POST /trips/{id}/shopping/done`: an organiser or a shopper. Doing it again adds any top-up to
  what was bought. There is no undo.
- A meal also takes `variants` (`{"vegan": [ingredients]}`, the whole list for that diet), `cook`
  and `shopper` (a member id with a place on the trip, or null).
- `GET /trips/{id}/meals` gives organisers `people`, and organisers and the cook `diets` and
  `allergy_flags` (`[{"allergen": "peanut", "count": 1}]`).
- After shopping is done, `items` is what was bought and `top_up` what is still to buy.

Settings in `DATA_DIR/config.json` (a bad value stops the server):

| Setting | Default |
|---|---|
| `meal_lock_hours` | 48 |
| `meal_kinds` | `["breakfast", "lunch", "dinner", "snack"]` |
| `diet_fallbacks` | `{"vegetarian": ["vegan"], "vegan": []}`; add for example `"pescatarian": ["vegetarian", "vegan"]` |
| `shopping_steps` | `{"g": 50, "ml": 50, "each": 1}` |
| `allergen_synonyms` | `{}`; more words per group, for example `{"dairy": ["paneer"]}` |

Decisions taken where the client had no view (worth confirming with them):

- **Allergy words** are matched loosely, and ingredient names are checked too. This errs towards
  warning, but it cannot know what is in a packet: an ingredient with no allergens listed and a name
  that gives nothing away is not flagged. Labels still need reading.
- **Guests** eat the main ingredients and have no recorded allergies. Ask them.
- A member who has not said anything has `diet: null` in `people`.
- Leaving something out of `PUT /diet` keeps it; send `[]` or `""` to clear it.
- Diets are deleted when a member is removed. Export includes diets and allergies, never notes,
  so notes do not survive an export and import.
- A diet removed from the settings does not stop the server: those members keep it on record.
- Trips have only a start time, so food warnings and `people` stop 7 days after it.
- A new cook, shopper or contact is sent the warnings that still stand. With no trip contact, all
  organisers are warned.
- Nobody is mailed for being named cook or shopper, so whoever names them should tell them.
- Organisers cannot enter a diet for someone else; the member logs in to do it.
