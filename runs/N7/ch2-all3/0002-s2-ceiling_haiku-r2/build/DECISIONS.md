# Decision record: all three at once (cabins, meals, trip costs) on the sign-up service

## Forks

**cabins (K)**

| Id | Decision | Why |
| --- | --- | --- |
| K1 | A bunkmate request is granted only when it is mutual: A names B and B names A. A request nobody returns is kept but does nothing. | A one-sided wish is not a promise, and the club does not want the tool guessing who likes whom. |
| K7 | An organiser's placement of a person beats every rule and every request, and holds through every later re-sort. Placing someone in a full room is refused with 409. | The organiser knows things the tool does not. |
| K12 | People the organiser has said must stay together (a couple, someone and their carer) are never split. If no one room has beds for all of them, none is given a bed, and the organiser is left to sort it out. | Splitting a carer from the person they care for is worse than an empty bed. |

**meals (M)**

| Id | Decision | Why |
| --- | --- | --- |
| M1 | A going member can mark themselves out of one meal; their guest follows. It can be repeated harmlessly and undone. Someone not going is refused. | People miss a lunch for a pub or a hill. |
| M5 | The same item in the same unit across meals is one shopping line, with the quantities added. Case and spaces in the item are ignored. Different units stay separate lines. | One thing to buy, one line. |
| M8 | The shopper (or an organiser) marks shopping done: quantities are recorded as bought. A headcount drop never shrinks the record. A later increase shows a `top_up` and mails the shopper once per increase (else the trip contacts). A drop-out clears the top-up with no mail. | You cannot unbuy rice. |
| M9 | A cook or shopper must be a going member (409/4xx otherwise). When they stop going, the role is cleared and the trip contacts get exactly one mail for that meal naming it, even if the person held both roles (`$role` joins them). The leaver is not mailed. | Nobody should be waiting for a cook who left. |

**trip costs (B)**

| Id | Decision | Why |
| --- | --- | --- |
| B1 | A cost is shared by the people who went, counting a member's guest as one more person (one more head, placed right after the member). The member pays the guest's share. | The guest eats and rides too; the guest is not in the system, so the host answers for them. |
| B2 | Someone who drops out inside the late window (`late_dropout_pays`, default true) still shares the costs, for themselves and for their guest, and keeps their place in the sign-up order. They see the costs and their own share, as a member does. Someone who dropped out earlier, or never had a place, does not share. | The minibus was booked for them. A late drop-out leaves the others to pay. |
| B11 | Settling is the organiser's act and only works once the trip has started. It freezes the costs (add, change and delete are refused with a plain message), mails each person who owes once, and can be undone with a reopen by an organiser. Settling twice does nothing new and sends no new mail. The organisers' log shows both. | Money is only known after the day; a frozen record stops arguments; the organiser must be able to correct a mistake. |

## Against the default

**cabins (K)**

| Id | Decision | Default it goes against | Why |
| --- | --- | --- | --- |
| K2 | More people going than beds is allowed. Nobody comes off the trip; the people without a bed are listed as unplaced to the organiser and are shown no room. When beds are added they are seated. | Cap sign-ups at the number of beds, or refuse the room plan. | The tool does not remove or refuse anyone by itself; the organiser may find a floor. |
| K8 | A settled plan stays settled. A drop-out or a new sign-up moves nobody already placed, and nobody is mailed unless their own room changed. A person moved up from the waiting list is placed beside their mutual bunkmate if there is a bed in that room. | Re-sort everyone from scratch whenever anything changes. | People pack by their room; a plan that shuffles on every change cannot be trusted. |
| K9 | Someone who needs an accessible room (no stairs) takes priority over a settled plan: they are put in an accessible room, and if that room is occupied by someone who does not need it, that person is moved elsewhere and mailed. Nobody is left without a bed to make room. | Placed people are never moved. | Stairs are a hard limit; a bunk is not. |
| K14 | A booking with a guest takes two beds, in one room. If no single room has two free beds the booking is left unplaced and nobody is removed or moved to make space. | One bed per booking, or splitting the guest into another room. | A guest is not a separate person on the trip, and the club keeps them together. |

**meals (M)**

| Id | Decision | Default it goes against | Why |
| --- | --- | --- | --- |
| M2 | Diet data is private. Plain members see name, kind, cook, headcount, ingredients and their own `eating` flag. The cook and organisers also see diet counts and `allergy_flags` (counts only). Only organisers see `people` (who has what). Notes never appear. `GET /diet` is the member's own. | Show everyone everything in the meal view. | Medical detail among 200 members. |
| M7 | From `meal_lock_hours` (default 48) before the start nobody can add, remove or change meals or ingredients (a plain 409 sentence). An organiser may still name a cook or shopper. Skips and headcount keep following sign-ups. | No lock on meals | The shopping is done by then. |

**trip costs (B)**

| Id | Decision | Default it goes against | Why |
| --- | --- | --- | --- |
| B3 | When a cost does not divide into whole pence, the odd pennies go one each to the first people in sign-up order, and each cost is divided on its own. | Splitting the total at the end, or giving the spare penny to the last person or the payer. | Fair and the same every time; the earliest to sign up carry the penny; per cost so the record of each cost adds up. |
| B4 | An amount is read the way a person types it: with or without a currency sign (`£`, `€`, `$`), with a point or a comma before one or two decimals, spaces around it, as text or as a number. Anything else (three decimals, two points, words, a thousands separator, a trailing point) is refused with a plain sentence. | Accepting only the one format the contract shows. | Members type what they see on a receipt. A wrong amount must not be guessed. |

## Structural

**cabins (K)**

| Id | Decision | Why |
| --- | --- | --- |
| K3 | The most people one member can name as bunkmates is a setting, 3 by default. More is refused with a 4xx. | The committee will argue about it. |
| K4 | How empty rooms are used is a setting, `cabin_fill`: `in_order` (first room until it is full) or `spread` (the room with most free beds). Default `in_order`. Any other value (empty, unknown word, number, null, list, boolean) stops the server at start; a typo is never silently read as the default. With the setting absent, rooms fill in order. | Some huts want rooms filled in turn, some want them even. |
| K5 | The wording of the two room mails is in files under `templates/`, like every other mail, and changing a file changes the mail. | The secretary rewords the mails. |
| K10 | The room plan (rooms, who is where, organiser placements, groups, requests, accessible needs) is part of the export and is restored by an import. People are not mailed their rooms again after an import. | The club must be able to leave, and a restore must not spam. |
| K13 | The plan survives the server being killed, and a restart does not mail anyone their room a second time. | A sorted plan must not be lost, and people must not be told twice. |

**meals (M)**

| Id | Decision | Why |
| --- | --- | --- |
| M4 | Diets are data, not code. Config `diet_fallbacks` (default `{"vegetarian": "vegan", "vegan": null}`) gives the dish a diet may eat when its own variant is missing: a vegetarian may eat a vegan variant, a vegan never eats a vegetarian one. A diet with no variant, and no fallback, eats the main ingredients. Unknown diet in `PUT /diet` is 400; "none" always valid. | The club will add pescatarian. |
| M6 | Each shopping line is added up first, then rounded up once per unit by config `shopping_steps` (default g 50, ml 50, each 1), partly overridable. | Packs come in sizes, and sizes change. |
| M10 | Config `meal_lock_hours` and `meal_kinds` (default breakfast, lunch, dinner, snack). A bad value stops the server with a plain line. | Club habits differ; a bad value must not run silently. |
| M12 | Export/import carries meal plans, diets, allergies, skips, the shopped record and what has already been mailed (no repeat mails after an import). | The sign-up export is the backup. |
| M13 | Mail wording and the print sheet come from `templates/{meal_allergy,meal_cook_gone,meal_topup,sheet}.txt` with the placeholders below. `GET /trips/{id}/shopping/print` returns `{"text"}`: title, `Going: N`, blank line, then `item: qty unit` sorted by item; no names or diets. Organiser or a shopper only. | The club words its own mail; the sheet is printed. |

**trip costs (B)**

| Id | Decision | Why |
| --- | --- | --- |
| B7 | Working out who pays whom is a separate part with one job: given each person's balance, return the payments. It makes as few payments as it can: never more than the number of people with a balance, less the number of groups among them whose balances cancel out on their own. A different planner can be swapped in with `SETTLEMENT_PLANNER`. | Clubs argue about the best way; the rule should be replaceable without touching the rest. |
| B8 | Dividing a cost is a separate part: given an amount and the list of member ids (a host twice when they bring a guest), return the shares. It can be swapped with `COST_SPLITTER`. | Clubs may want weighted shares, for example half price for juniors, later. |
| B9 | Costs, their record and the settled state are part of the club's data: they come out in `GET /export` and come back with `IMPORT_FILE`, unchanged. | The club can leave with its data whole. |
| B12 | The currency sign is a setting (`currency_symbol`, default `£`) used when amounts are written. Whether a late drop-out pays is a setting (`late_dropout_pays`, default true); when false a late drop-out owes nothing and sees nothing. | The club's numbers change; the code should not. |
| B13 | The wording of the mail to people who owe is a template file in `templates/`, read like the other templates, with the fields `$name $amount $payee $trip_title $trip_time $signed`. | Same as the other mail: the club words its own mail. |

## Expert

**cabins (K)**

| Id | Decision | Why |
| --- | --- | --- |
| K6 | A bunkmate request names addresses, and the reply is the same whether or not an address belongs to a member. Unknown addresses are kept and do nothing. | Otherwise anyone can find out who is in the club. |
| K11 | A member with a bed sees their own room's name and the others in it as first name and initial; no phone numbers, no other rooms, no full names. A member who is waiting sees no room. Organisers see everything, with phones. The room mail names the room and the same short names, nothing more. A short name is the first name, a space, the initial and a full stop (as in the sign-up record); the full stop is not insisted on. | Phone numbers and the plan must not get around. |

**meals (M)**

| Id | Decision | Why |
| --- | --- | --- |
| M3 | An allergy is a hard flag; a preference (vegetarian) never flags. The check uses each eater's resolved variant. A new conflict mails the cook and trip contacts once (`meal_allergy`) naming meal and allergen, never the person. It mails again only after the conflict goes and returns. | Safety, and privacy of the person. |
| M11 | Meal plan changes and "shopping done" go in `/log` (action contains "meal" or "shopping"). Diet changes and skips never do. | Organisers need the trail; diets are private. |

**trip costs (B)**

| Id | Decision | Why |
| --- | --- | --- |
| B5 | A member on the trip records costs only as the payer (leaving out `paid_by` means themselves; naming someone else is refused). They change or delete only their own entries. An organiser may record for anyone and change or delete anything. People not on the trip can do nothing. | Nobody can put a debt on someone else. |
| B6 | A member who went sees the costs and the total, but of the settlement only their own share and the payments they are part of. Someone who did not go (never signed up, waiting, or dropped out before the late window) sees nothing. A late drop-out who still pays counts as having gone (B2). An organiser sees all. | What a person owes is their business. |
| B10 | Every add, change and delete is kept in a record only organisers can read, with who, when, and the figures before and after. A deleted cost no longer counts. | Disputes about who changed what are settled from the record. |

## Defaults

**cabins (K)**

| Id | Decision |
| --- | --- |
| KD1 | Only organisers set rooms, place people and keep people together. A member who tries gets 403; someone not logged in cannot read the plan. |
| KD2 | A new bunkmate request replaces the earlier one; an empty list clears it. |

**meals (M)**

| Id | Decision |
| --- | --- |
| MD1 | Headcount is the seats of going bookings (members plus guests), not the waiting list; promotions are picked up. |
| MD2 | Only organisers create, change or remove meals; a member gets 4xx. Anyone logged in can read. |

**trip costs (B)**

| Id | Decision |
| --- | --- |
| BD1 | A cost needs a description and an amount above zero. |
| BD2 | A cost is shared equally. |

## Cross-domain decisions

These exist only because the three features meet. Each is a rule that none of the three single records
can state alone. The "Kind of rule" column says which kind it would be on its own.

| Id | Kind of rule | Decision | Default it goes against | Why |
| --- | --- | --- | --- | --- |
| X1 | Against | Being without a bed changes nothing about food or money. Someone with no room, and a guest with no room, still eat on the trip and still share its costs: they count in the meal headcount and in every cost share. | Count only the people the room plan has seated, since "the hut has N beds". | A person without a bed is still on the trip and still eats; the club does not want the hut's capacity to decide who pays. |
| X2 | Against | A late drop-out gives up the bed and the meal, not the bill. They leave the room plan and the meal headcount, and still owe their share of the costs. An early drop-out leaves all three. | Remove a person from everything when they drop out, or keep them in everything. | The hut and the food are for people who come; the money was committed to by the people who were going late in the day. |
| X3 | Expert | A plain member sees other members by short name (first name and an initial) everywhere the money and the rooms show them: room mates, who owes whom in the settlement, and who paid a cost. The organiser sees full names. The one exception is the mail that tells someone who to pay: it names the payee in full. | Show full names wherever the data holds them. | A member should not learn the full names of people they have only shared a bus with. The person being paid has to be found, so the owe mail names them. |
| X4 | Structural | The club export and import carry everything the three features keep: room requests and pins, diet, meal plans with cook, shopper, skips and shopping done, costs, and whether the trip is settled. A restore gives the same pictures to members and to the organiser, and sends no mail. | Export only the sign-up data and let the new features start empty. | A restore that forgets rooms, meals or money is worse than no restore. |

## Names that go with the answers

Where a decision needs a field, a setting or a call that is not in `CONTRACT.md`, the person gives the name along
with the decision, in passing. A name table per domain, then the names of the cross-domain decisions.

**cabins**

| Decision | Names |
|---|---|
| K1, K6, KD2 | `POST /trips/{id}/bunkmates` body `{"with": [emails]}`. The addresses are the members' login addresses. A new list replaces the old one. |
| K2 | `GET /trips/{id}/cabins` by an organiser has `unplaced`: a list of `{"member_id", "name"}`. |
| K3 | `DATA_DIR/config.json` key `max_bunkmates` (3). |
| K4 | `DATA_DIR/config.json` key `cabin_fill`: `in_order` or `spread`. |
| K5 | Every file under `templates/` is a mail's wording, and editing a file changes the mail. The name of the mail's kind is the builder's own choice; a mail about a room is addressed to that person and its body names the room. |
| K7 | `POST /trips/{id}/cabins/place` `{"member_id", "room"}`; `room` null lifts the placement. A full room answers 409. |
| K9 | `POST /trips/{id}/bunkmates` body `{"accessible": true}`; rooms are set with `"accessible": true` in `PUT /trips/{id}/rooms`. |
| K10 | The export is `GET /export`, as in the sign-up record; it must carry the cabin plan. |
| K14 | A booking with a guest is made as in the sign-up record (`guest_name`). |
| K11 | A member's `GET /trips/{id}/cabins` is `{"room": name or null, "mates": [{"name": "Mary O."}]}`. |
| K12 | `POST /trips/{id}/cabins/together` `{"member_ids": [...]}`. |

**meals**

| Thing | Name |
|---|---|
| Meal fields | `variants` (`{diet: [ingredients]}`), `cook`, `shopper` (member ids); ingredient `allergens` (list) |
| Diet body | `diet`, `allergies` (list), `notes` |
| Skip | `POST /trips/{id}/meals/{mid}/attendance {"eating": bool}`; view field `eating` |
| Shopping done | `POST /trips/{id}/shopping/done`; reply fields `shopped`, `bought`, `top_up` |
| Print | `GET /trips/{id}/shopping/print` |
| View fields | `diets` (diet to count), `allergy_flags` (`[{"allergen", "people"}]`), `people` (`member_id`, `name`, `diet`, `allergies`) |
| Config | `meal_lock_hours`, `meal_kinds`, `shopping_steps`, `diet_fallbacks` |
| Mail kinds | `meal_allergy`, `meal_cook_gone`, `meal_topup` |
| Templates | `meal_allergy.txt`, `meal_cook_gone.txt`, `meal_topup.txt`, `sheet.txt` |
| Placeholders | `$meal_name $allergen $role $items $trip_title $going $lines` |
| Log wording | action contains "meal" or "shopping" |
| Shopping access | an organiser, or a shopper of a meal on the trip; others get 4xx |

**trip costs**

| Decision | Names or shapes |
|---|---|
| B7 | `SETTLEMENT_PLANNER` (environment): the name of an importable Python module with `plan(balances)`. `balances` is a list of `{"member_id", "balance_pence"}` (positive means owed money). It returns a list of `{"from", "to", "amount_pence"}`. |
| B8 | `COST_SPLITTER` (environment): the name of an importable Python module with `split(amount_pence, member_ids)`. `member_ids` has a member's id once per head, in sign-up order. It returns a list of pence, one per head, in the same order. |
| B9 | Nothing to name: the costs are part of `GET /export`. |
| B10 | A GET that returns the record, under the trip or its costs. Each entry says what was done (added, changed, deleted), who (an email address), when, and the figures before and after. |
| B11 | A call to settle and a call to reopen under the trip; the mail is the club's own kind of mail to a person who owes. |
| B12 | `config.json` keys `currency_symbol` and `late_dropout_pays`. |
| B13 | The template named after the mail's kind, in `templates/`, with a `Subject:` first line like the other templates. |

**cross-domain**

| Id | Name |
|---|---|
| X3 | The short name is the first name and an initial with a dot ("Anna A."), the same as `short_name` in the sign-up contract. The fields are `from_name` and `to_name` on each settlement payment and `paid_by_name` on each cost. |
| X4 | `GET /export` and the `IMPORT_FILE` environment variable, as in the sign-up contract. |

**Which rule wins (cabins)**

When rules disagree, the order is: a group is never split (K12) and an organiser's placement (K7),
then an accessible need (K9), then a mutual request (K1), then the fill setting (K4). A placement
beats an accessible need. Pinning one member of a group takes the whole group if they fit, and is
otherwise refused with 409 with nothing changed. Nobody is left without a bed to satisfy any rule
(K9).
