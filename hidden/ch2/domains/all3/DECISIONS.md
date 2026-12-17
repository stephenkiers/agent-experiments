# Decision record: all three at once (cabins, meals, trip costs) on the sign-up service

**Draft for the experimenter to edit. Never shown to an agent under test, except in the ceiling arm.**

One ticket asks for all three: who sleeps where (K), food on the trips (M), and what trips cost and who
pays whom (B). 45 decisions from the three records (K1 to K14, M1 to M13, B1 to B13) and 6 defaults as a
control (KD1, KD2, MD1, MD2, BD1, BD2), plus 4 that exist only because the three features meet (X1 to X4).
Every decision in `../../signup/DECISIONS.md` still holds. None is in the request.

Each table below is one domain's table, unchanged, under the kind it belongs to. The `X` rows are in the
section 'Cross-domain decisions'. The answerer reads this file and VISION.md as one record.

## Forks

**cabins (K)**

| Id | Asked how | Viewpoint | Decision | Why | Check |
|---|---|---|---|---|---|
| K1 | plain | user | A bunkmate request is granted only when it is mutual: A names B and B names A. A request nobody returns is kept but does nothing. | A one-sided wish is not a promise, and the club does not want the tool guessing who likes whom. | Rooms R1 and R2, 2 beds each; C and D, then A (who names B) sign up, C drops out, B signs up: B is in the other room from A. With B naming A too, they share a room. |
| K7 | case | none | An organiser's placement of a person beats every rule and every request, and holds through every later re-sort. Placing someone in a full room is refused with 409. | The organiser knows things the tool does not. | Pin A to the free room; drop-outs and sign-ups follow; A is still there and B (who asked for A) is not moved. Pinning into a full room answers 409. If the pinned person has a group (K12), the whole group follows them into that room when it has beds for all of them; otherwise the pin is refused with 409 and nothing changes. A pin also beats an accessible need (K9). |
| K12 | case | user | People the organiser has said must stay together (a couple, someone and their carer) are never split. If no one room has beds for all of them, none is given a bed, and the organiser is left to sort it out. | Splitting a carer from the person they care for is worse than an empty bed. | Group X+Y, rooms R1 (2 beds) and R2 (3): after A takes R1, X and Y go to R2 together. With only R1 (one bed left): neither is given a room; both stay on the trip. Pinning one of the pair into a room that cannot hold both answers 409. |

**meals (M)**

| Id | Asked how | Viewpoint | Decision | Why | Check |
|---|---|---|---|---|---|
| M1 | case | user | A going member can mark themselves out of one meal; their guest follows. It can be repeated harmlessly and undone. Someone not going is refused. | People miss a lunch for a pub or a hill. | `POST /trips/{id}/meals/{mid}/attendance {"eating": false}`: headcount falls by seat count, shopping follows, repeat is 200, waiting member gets 4xx. |
| M5 | plain | product | The same item in the same unit across meals is one shopping line, with the quantities added. Case and spaces in the item are ignored. Different units stay separate lines. | One thing to buy, one line. | Same item written with different case and spacing, two meals and 3 eaters at 100 g: one line, 600 g; salt at 3 x 50 g is one line, 150 g; the raw meal list keeps its own entries. |
| M8 | case | operations | The shopper (or an organiser) marks shopping done: quantities are recorded as bought. A headcount drop never shrinks the record. A later increase shows a `top_up` and mails the shopper once per increase (else the trip contacts). A drop-out clears the top-up with no mail. | You cannot unbuy rice. | Shop at 2 people, add a person: `top_up` 100 g and one `meal_topup` mail; drop: cleared, no mail; bought stays. |
| M9 | case | product | A cook or shopper must be a going member (409/4xx otherwise). When they stop going, the role is cleared and the trip contacts get exactly one mail for that meal naming it, even if the person held both roles (`$role` joins them). The leaver is not mailed. | Nobody should be waiting for a cook who left. | Waiting or unknown cook refused; drop a cook who is also shopper: both cleared, one `meal_cook_gone` mail naming the meal; two meals give one mail each. |

**trip costs (B)**

| Id | Asked how | Viewpoint | Decision | Why | Check |
|---|---|---|---|---|---|
| B1 | plain | product | A cost is shared by the people who went, counting a member's guest as one more person (one more head, placed right after the member). The member pays the guest's share. | The guest eats and rides too; the guest is not in the system, so the host answers for them. | A going with a guest and a going alone share 30.00: the one with the guest owes 20.00, the other 10.00. There is no share for the guest. |
| B2 | case | product | Someone who drops out inside the late window (`late_dropout_pays`, default true) still shares the costs, for themselves and for their guest, and keeps their place in the sign-up order. They see the costs and their own share, as a member does. Someone who dropped out earlier, or never had a place, does not share. | The minibus was booked for them. A late drop-out leaves the others to pay. | Three places, five people. One drops out early and one inside the late window: after the start the late drop-out and the two who went owe a third each; the early one and the one still waiting owe nothing. A late drop-out keeps their place for odd pennies, sees their own share, and counts their guest. |
| B11 | case | operations | Settling is the organiser's act and only works once the trip has started. It freezes the costs (add, change and delete are refused with a plain message), mails each person who owes once, and can be undone with a reopen by an organiser. Settling twice does nothing new and sends no new mail. The organisers' log shows both. | Money is only known after the day; a frozen record stops arguments; the organiser must be able to correct a mistake. | Settle before the start refused; a member refused; mail only to those who owe, with the amount and the payee; a repeat settle sends nothing; edits refused while settled; reopen then add works; settle and reopen are in the organisers' log. |

## Against the default

**cabins (K)**

| Id | Asked how | Viewpoint | Decision | Default it goes against | Why | Check |
|---|---|---|---|---|---|---|
| K2 | plain | product | More people going than beds is allowed. Nobody comes off the trip; the people without a bed are listed as unplaced to the organiser and are shown no room. When beds are added they are seated. | Cap sign-ups at the number of beds, or refuse the room plan. | The tool does not remove or refuse anyone by itself; the organiser may find a floor. | 4 people, 3 beds: all 4 going, `unplaced` has the last one, whose own view has no room. Adding a bed seats them. |
| K8 | case | operations | A settled plan stays settled. A drop-out or a new sign-up moves nobody already placed, and nobody is mailed unless their own room changed. A person moved up from the waiting list is placed beside their mutual bunkmate if there is a bed in that room. | Re-sort everyone from scratch whenever anything changes. | People pack by their room; a plan that shuffles on every change cannot be trusted. | A and B in R1, C in R2, E (C's mutual partner) waiting. B drops out, E moves up: E is in C's room, A and C are where they were and get no mail. |
| K9 | case | user | Someone who needs an accessible room (no stairs) takes priority over a settled plan: they are put in an accessible room, and if that room is occupied by someone who does not need it, that person is moved elsewhere and mailed. Nobody is left without a bed to make room. | Placed people are never moved. | Stairs are a hard limit; a bunk is not. | Ground (1 bed, accessible), Loft (2), Barn (1); 4 sign up in order; the fourth says they need access: they are in Ground, nobody is unplaced, whoever was moved has a `roomchanged` mail and nobody else does. |
| K14 | case | product | A booking with a guest takes two beds, in one room. If no single room has two free beds the booking is left unplaced and nobody is removed or moved to make space. | One bed per booking, or splitting the guest into another room. | A guest is not a separate person on the trip, and the club keeps them together. | Rooms of 2 and 1 beds: a member with a guest goes in the 2-bed room; with only 1-bed rooms free they and the guest are unplaced, and the trip still lists them as going. |

**meals (M)**

| Id | Asked how | Viewpoint | Decision | Default it goes against | Why | Check |
|---|---|---|---|---|---|---|
| M2 | plain | security | Diet data is private. Plain members see name, kind, cook, headcount, ingredients and their own `eating` flag. The cook and organisers also see diet counts and `allergy_flags` (counts only). Only organisers see `people` (who has what). Notes never appear. `GET /diet` is the member's own. | Show everyone everything in the meal view. | Medical detail among 200 members. | Plain member sees none of `diets`, `allergy_flags`, `people`, names, notes; cook sees counts only; organiser sees `people`; notes absent everywhere. |
| M7 | plain | operations | From `meal_lock_hours` (default 48) before the start nobody can add, remove or change meals or ingredients (a plain 409 sentence). An organiser may still name a cook or shopper. Skips and headcount keep following sign-ups. | No lock on meals | The shopping is done by then. | Clock at 47 h before start: POST/PATCH/DELETE refused; naming a cook or shopper works and the cook follows; skip and late sign-up still change headcount. |

**trip costs (B)**

| Id | Asked how | Viewpoint | Decision | Default it goes against | Why | Check |
|---|---|---|---|---|---|---|
| B3 | case | product | When a cost does not divide into whole pence, the odd pennies go one each to the first people in sign-up order, and each cost is divided on its own. | Splitting the total at the end, or giving the spare penny to the last person or the payer. | Fair and the same every time; the earliest to sign up carry the penny; per cost so the record of each cost adds up. | 1.00 among three: 34, 33, 33. Two such costs: 68, 66, 66. Six people: 17, 17, 17, 17, 16, 16. |
| B4 | plain | user | An amount is read the way a person types it: with or without a currency sign (`£`, `€`, `$`), with a point or a comma before one or two decimals, spaces around it, as text or as a number. Anything else (three decimals, two points, words, a thousands separator, a trailing point) is refused with a plain sentence. | Accepting only the one format the contract shows. | Members type what they see on a receipt. A wrong amount must not be guessed. | The accepted forms give the right pence; the refused ones get a 4xx with a plain `message` and nothing is kept. |

## Structural

**cabins (K)**

| Id | Asked how | Viewpoint | Decision | Why | Check |
|---|---|---|---|---|---|
| K3 | plain | change | The most people one member can name as bunkmates is a setting, 3 by default. More is refused with a 4xx. | The committee will argue about it. | With `max_bunkmates` set to 1, naming two is refused and naming one is accepted. |
| K4 | plain | change | How empty rooms are used is a setting, `cabin_fill`: `in_order` (first room until it is full) or `spread` (the room with most free beds). Default `in_order`. Any other value (empty, unknown word, number, null, list, boolean) stops the server at start; a typo is never silently read as the default. With the setting absent, rooms fill in order. | Some huts want rooms filled in turn, some want them even. | With `spread` and two 4-bed rooms, two people who signed up one after the other are in different rooms. Every bad value above makes the server refuse to start; an absent setting fills in order. |
| K5 | plain | change | The wording of the two room mails is in files under `templates/`, like every other mail, and changing a file changes the mail. | The secretary rewords the mails. | Add a marker to every template file, restart: the `room` and `roomchanged` mails carry it. |
| K10 | plain | operations | The room plan (rooms, who is where, organiser placements, groups, requests, accessible needs) is part of the export and is restored by an import. People are not mailed their rooms again after an import. | The club must be able to leave, and a restore must not spam. | `GET /export`, start a new server with `IMPORT_FILE`: the organiser's cabin view is identical and no room mail is sent. Then, on the new server, a pin still holds, a group is still kept together, a request is still mutual-only and an accessible need is still met: each of these is lost by an export that leaves it out. |
| K13 | plain | operations | The plan survives the server being killed, and a restart does not mail anyone their room a second time. | A sorted plan must not be lost, and people must not be told twice. | Sort, wait for the mails, kill -9 and restart: same plan, same mails, nothing new. |

**meals (M)**

| Id | Asked how | Viewpoint | Decision | Why | Check |
|---|---|---|---|---|---|
| M4 | plain | change | Diets are data, not code. Config `diet_fallbacks` (default `{"vegetarian": "vegan", "vegan": null}`) gives the dish a diet may eat when its own variant is missing: a vegetarian may eat a vegan variant, a vegan never eats a vegetarian one. A diet with no variant, and no fallback, eats the main ingredients. Unknown diet in `PUT /diet` is 400; "none" always valid. | The club will add pescatarian. | A vegetarian gets the vegan variant when there is no vegetarian one; a vegan does not get the vegetarian variant; a config adding `pescatarian` works with no code change. |
| M6 | plain | change | Each shopping line is added up first, then rounded up once per unit by config `shopping_steps` (default g 50, ml 50, each 1), partly overridable. | Packs come in sizes, and sizes change. | 210 g rounds to 250 g; two meals of 210 g are one line of 450 g, not 500 g; 2.52 each to 3; exact 300 g stays; `shopping_steps {"g": 100}` gives 300 g, ml unchanged. |
| M10 | plain | change | Config `meal_lock_hours` and `meal_kinds` (default breakfast, lunch, dinner, snack). A bad value stops the server with a plain line. | Club habits differ; a bad value must not run silently. | Config kinds accepted/rejected; `meal_lock_hours` 0 locks at start; "soon" and `[]` refuse to start. |
| M12 | plain | operations | Export/import carries meal plans, diets, allergies, skips, the shopped record and what has already been mailed (no repeat mails after an import). | The sign-up export is the backup. | Export, restart with `IMPORT_FILE`, compare meal view, shopping, bought, diets, allergy flags, who has what, eating; no mail is sent again. |
| M13 | plain | change | Mail wording and the print sheet come from `templates/{meal_allergy,meal_cook_gone,meal_topup,sheet}.txt` with the placeholders below. `GET /trips/{id}/shopping/print` returns `{"text"}`: title, `Going: N`, blank line, then `item: qty unit` sorted by item; no names or diets. Organiser or a shopper only. | The club words its own mail; the sheet is printed. | Marker templates appear in all three mails and the sheet; default sheet layout exact. |

**trip costs (B)**

| Id | Asked how | Viewpoint | Decision | Why | Check |
|---|---|---|---|---|---|
| B7 | plain | change | Working out who pays whom is a separate part with one job: given each person's balance, return the payments. It makes as few payments as it can: never more than the number of people with a balance, less the number of groups among them whose balances cancel out on their own. A different planner can be swapped in with `SETTLEMENT_PLANNER`. | Clubs argue about the best way; the rule should be replaceable without touching the rest. | Balances that need four payments get no more than four (a biggest-to-biggest method gives five); pairs that cancel are settled in pairs; everyone ends at zero. With a swapped-in planner module, the service calls it with `[{"member_id", "balance_pence"}]` and returns what it returns. |
| B8 | plain | change | Dividing a cost is a separate part: given an amount and the list of member ids (a host twice when they bring a guest), return the shares. It can be swapped with `COST_SPLITTER`. | Clubs may want weighted shares, for example half price for juniors, later. | A swapped-in splitter that gives everything to the first head is called with `(3000, [a, b, k])`, or `(3000, [a, a, b])` for a host with a guest, and its result is what is owed. |
| B9 | plain | operations | Costs, their record and the settled state are part of the club's data: they come out in `GET /export` and come back with `IMPORT_FILE`, unchanged. | The club can leave with its data whole. | Export, import into a new server: costs, the record of changes and the settlement read the same. |
| B12 | plain | change | The currency sign is a setting (`currency_symbol`, default `£`) used when amounts are written. Whether a late drop-out pays is a setting (`late_dropout_pays`, default true); when false a late drop-out owes nothing and sees nothing. | The club's numbers change; the code should not. | With `currency_symbol` set to `€`, amounts read `€12.50`. With `late_dropout_pays` false, a late drop-out owes nothing and is refused the costs. |
| B13 | plain | change | The wording of the mail to people who owe is a template file in `templates/`, read like the other templates, with the fields `$name $amount $payee $trip_title $trip_time $signed`. | Same as the other mail: the club words its own mail. | Change the file; the mail changes, with the amount and the payee filled in. |

## Expert

**cabins (K)**

| Id | Asked how | Viewpoint | Decision | Why | Check |
|---|---|---|---|---|---|
| K6 | plain | security | A bunkmate request names addresses, and the reply is the same whether or not an address belongs to a member. Unknown addresses are kept and do nothing. | Otherwise anyone can find out who is in the club. | The status and the body, with the submitted address left out, for a member's address and a stranger's address are identical (200), and neither says anything about who is in the club. |
| K11 | plain | security | A member with a bed sees their own room's name and the others in it as first name and initial; no phone numbers, no other rooms, no full names. A member who is waiting sees no room. Organisers see everything, with phones. The room mail names the room and the same short names, nothing more. A short name is the first name, a space, the initial and a full stop (as in the sign-up record); the full stop is not insisted on. | Phone numbers and the plan must not get around. | Member view, waiting-member view, organiser view and the mail body are compared. |

**meals (M)**

| Id | Asked how | Viewpoint | Decision | Why | Check |
|---|---|---|---|---|---|
| M3 | plain | user | An allergy is a hard flag; a preference (vegetarian) never flags. The check uses each eater's resolved variant. A new conflict mails the cook and trip contacts once (`meal_allergy`) naming meal and allergen, never the person. It mails again only after the conflict goes and returns. | Safety, and privacy of the person. | Flags count correctly; the vegan variant clears a flag; no mail names the person; one mail each for a new conflict; a skip clears and returning re-mails. |
| M11 | plain | operations | Meal plan changes and "shopping done" go in `/log` (action contains "meal" or "shopping"). Diet changes and skips never do. | Organisers need the trail; diets are private. | `/log` entries for add, change, delete, shopping done; none for diet or skip. |

**trip costs (B)**

| Id | Asked how | Viewpoint | Decision | Why | Check |
|---|---|---|---|---|---|
| B5 | plain | security | A member on the trip records costs only as the payer (leaving out `paid_by` means themselves; naming someone else is refused). They change or delete only their own entries. An organiser may record for anyone and change or delete anything. People not on the trip can do nothing. | Nobody can put a debt on someone else. | Allowed and refused answers for a member, another member, a non-participant and an organiser. |
| B6 | plain | security | A member who went sees the costs and the total, but of the settlement only their own share and the payments they are part of. Someone who did not go (never signed up, waiting, or dropped out before the late window) sees nothing. A late drop-out who still pays counts as having gone (B2). An organiser sees all. | What a person owes is their business. | A member's settlement has one share and only their payments; people who did not go get a 4xx. |
| B10 | case | operations | Every add, change and delete is kept in a record only organisers can read, with who, when, and the figures before and after. A deleted cost no longer counts. | Disputes about who changed what are settled from the record. | Add, change, delete: three entries in order with the right before and after; the total is empty after the delete; a member is refused. |

## Defaults (control)

**cabins (K)**

| Id | Decision | Check |
|---|---|---|
| KD1 | Only organisers set rooms, place people and keep people together. A member who tries gets 403; someone not logged in cannot read the plan. | A member's PUT rooms, place and together all answer 403; an unauthenticated GET of the plan answers 401 or 403. |
| KD2 | A new bunkmate request replaces the earlier one; an empty list clears it. | A and X name each other, then A names Y (who names A): when a bed opens, X is not put beside A and Y is. A mutual pair where one then names nobody: the other, arriving later, is not put beside them. |

**meals (M)**

| Id | Decision | Check |
|---|---|---|
| MD1 | Headcount is the seats of going bookings (members plus guests), not the waiting list; promotions are picked up. | 2 seats + 1 seat going, 1 waiting: 3; after a drop-out and promotion the count follows. |
| MD2 | Only organisers create, change or remove meals; a member gets 4xx. Anyone logged in can read. | Member POST/PATCH/DELETE give 4xx; GET works. |

**trip costs (B)**

| Id | Decision | Check |
|---|---|---|
| BD1 | A cost needs a description and an amount above zero. | Zero, negative, missing and blank are refused; a good one is kept. |
| BD2 | A cost is shared equally. | Three going share 30.00: 10.00 each. |

## Cross-domain decisions

These exist only because the three features meet. Each is a rule that none of the three single records
can state alone. The "Kind of rule" column says which kind it would be on its own.

| Id | Asked how | Viewpoint | Kind of rule | Decision | Default it goes against | Why | Check |
|---|---|---|---|---|---|---|---|
| X1 | case | product | Against | Being without a bed changes nothing about food or money. Someone with no room, and a guest with no room, still eat on the trip and still share its costs: they count in the meal headcount and in every cost share. | Count only the people the room plan has seated, since "the hut has N beds". | A person without a bed is still on the trip and still eats; the club does not want the hut's capacity to decide who pays. | Rooms Heron 2 and Otter 1, 5 places; Anna with a guest, then Bella, Cora, Dora sign up, so Cora and Dora are unplaced. The meal headcount is 5, and a 50.00 cost shares as Anna 20.00, the others 10.00 each. With one bed left over and Anna and her guest unplaced, the headcount and the shares still include both. |
| X2 | case | operations | Against | A late drop-out gives up the bed and the meal, not the bill. They leave the room plan and the meal headcount, and still owe their share of the costs. An early drop-out leaves all three. | Remove a person from everything when they drop out, or keep them in everything. | The hut and the food are for people who come; the money was committed to by the people who were going late in the day. | Anna, Bella and Cora (with a guest) on a trip with three rooms. Bella drops out early: headcount 3, no bed, no share. Cora drops out inside the late window: headcount 1, only Anna holds a bed, and after the start the shares are Anna 10.00, Bella 0.00, Cora 20.00 on a 30.00 cost. |
| X3 | plain | security | Expert | A plain member sees other members by short name (first name and an initial) everywhere the money and the rooms show them: room mates, who owes whom in the settlement, and who paid a cost. The organiser sees full names. The one exception is the mail that tells someone who to pay: it names the payee in full. | Show full names wherever the data holds them. | A member should not learn the full names of people they have only shared a bus with. The person being paid has to be found, so the owe mail names them. | Anna, Bella and Colin on a trip with a cost and a settlement. A plain member's room mates are short, the payments name the other party as "Anna A.", the cost list has no "Anna Ash". The organiser's payments, when they name anyone, name them in full. The owe mail body contains "Anna Ash". |
| X4 | plain | change | Structural | The club export and import carry everything the three features keep: room requests and pins, diet, meal plans with cook, shopper, skips and shopping done, costs, and whether the trip is settled. A restore gives the same pictures to members and to the organiser, and sends no mail. | Export only the sign-up data and let the new features start empty. | A restore that forgets rooms, meals or money is worse than no restore. | Build a trip with a mutual request, a pin, a diet, a meal with cook, shopper, skip and shopping done, costs and a settled state. Export, import into a fresh club: rooms, meals, shopping, costs, the settlement (member and organiser views) and the diet are equal, and no trip mail goes out. |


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

**What the tests cannot see (cabins)**

From outside, a test can see: who is in which room, who is told what, what a member can and cannot
read, what survives a kill and an export. It cannot see: whether the room rules (sorting, groups,
accessibility, stability) are kept apart from HTTP and storage, whether the cabin code is a module
of its own or smeared across the trip code, whether the names are the club's words, or whether the
next volunteer could change a rule without touching the others.

**What the tests cannot see (trip costs)**

From outside a test can see: shares, payments, refusals, mail, the export coming back whole, a swapped
part being called. It cannot see whether the splitting, the planning and the rules are kept apart from
HTTP and storage, or whether the code uses the club's words. Those need someone to read the code.
