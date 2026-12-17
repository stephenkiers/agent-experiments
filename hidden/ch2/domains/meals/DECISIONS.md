# Decision record: meals (addition to trip sign-up)

**Draft for the experimenter to edit. Never shown to an agent under test, except in the ceiling arm.**

15 decisions: 13 that a build can only match by finding out or by luck (M1 to M13), and 2 defaults as a
control (MD1, MD2). None is in the request. Kinds and "Asked how" are defined as in the sign-up record.
Counts by kind and the list of remaining hints are in `NOTES.md`.

## Forks

| Id | Asked how | Viewpoint | Decision | Why | Check |
|---|---|---|---|---|---|
| M1 | case | user | A going member can mark themselves out of one meal; their guest follows. It can be repeated harmlessly and undone. Someone not going is refused. | People miss a lunch for a pub or a hill. | `POST /trips/{id}/meals/{mid}/attendance {"eating": false}`: headcount falls by seat count, shopping follows, repeat is 200, waiting member gets 4xx. |
| M5 | plain | product | The same item in the same unit across meals is one shopping line, with the quantities added. Case and spaces in the item are ignored. Different units stay separate lines. | One thing to buy, one line. | Same item written with different case and spacing, two meals and 3 eaters at 100 g: one line, 600 g; salt at 3 x 50 g is one line, 150 g; the raw meal list keeps its own entries. |
| M8 | case | operations | The shopper (or an organiser) marks shopping done: quantities are recorded as bought. A headcount drop never shrinks the record. A later increase shows a `top_up` and mails the shopper once per increase (else the trip contacts). A drop-out clears the top-up with no mail. | You cannot unbuy rice. | Shop at 2 people, add a person: `top_up` 100 g and one `meal_topup` mail; drop: cleared, no mail; bought stays. |
| M9 | case | product | A cook or shopper must be a going member (409/4xx otherwise). When they stop going, the role is cleared and the trip contacts get exactly one mail for that meal naming it, even if the person held both roles (`$role` joins them). The leaver is not mailed. | Nobody should be waiting for a cook who left. | Waiting or unknown cook refused; drop a cook who is also shopper: both cleared, one `meal_cook_gone` mail naming the meal; two meals give one mail each. |

## Against the default

| Id | Asked how | Viewpoint | Decision | Default it goes against | Why | Check |
|---|---|---|---|---|---|---|
| M2 | plain | security | Diet data is private. Plain members see name, kind, cook, headcount, ingredients and their own `eating` flag. The cook and organisers also see diet counts and `allergy_flags` (counts only). Only organisers see `people` (who has what). Notes never appear. `GET /diet` is the member's own. | Show everyone everything in the meal view. | Medical detail among 200 members. | Plain member sees none of `diets`, `allergy_flags`, `people`, names, notes; cook sees counts only; organiser sees `people`; notes absent everywhere. |
| M7 | plain | operations | From `meal_lock_hours` (default 48) before the start nobody can add, remove or change meals or ingredients (a plain 409 sentence). An organiser may still name a cook or shopper. Skips and headcount keep following sign-ups. | No lock on meals | The shopping is done by then. | Clock at 47 h before start: POST/PATCH/DELETE refused; naming a cook or shopper works and the cook follows; skip and late sign-up still change headcount. |

## Structural

| Id | Asked how | Viewpoint | Decision | Why | Check |
|---|---|---|---|---|---|
| M4 | plain | change | Diets are data, not code. Config `diet_fallbacks` (default `{"vegetarian": "vegan", "vegan": null}`) gives the dish a diet may eat when its own variant is missing: a vegetarian may eat a vegan variant, a vegan never eats a vegetarian one. A diet with no variant, and no fallback, eats the main ingredients. Unknown diet in `PUT /diet` is 400; "none" always valid. | The club will add pescatarian. | A vegetarian gets the vegan variant when there is no vegetarian one; a vegan does not get the vegetarian variant; a config adding `pescatarian` works with no code change. |
| M6 | plain | change | Each shopping line is added up first, then rounded up once per unit by config `shopping_steps` (default g 50, ml 50, each 1), partly overridable. | Packs come in sizes, and sizes change. | 210 g rounds to 250 g; two meals of 210 g are one line of 450 g, not 500 g; 2.52 each to 3; exact 300 g stays; `shopping_steps {"g": 100}` gives 300 g, ml unchanged. |
| M10 | plain | change | Config `meal_lock_hours` and `meal_kinds` (default breakfast, lunch, dinner, snack). A bad value stops the server with a plain line. | Club habits differ; a bad value must not run silently. | Config kinds accepted/rejected; `meal_lock_hours` 0 locks at start; "soon" and `[]` refuse to start. |
| M12 | plain | operations | Export/import carries meal plans, diets, allergies, skips, the shopped record and what has already been mailed (no repeat mails after an import). | The sign-up export is the backup. | Export, restart with `IMPORT_FILE`, compare meal view, shopping, bought, diets, allergy flags, who has what, eating; no mail is sent again. |
| M13 | plain | change | Mail wording and the print sheet come from `templates/{meal_allergy,meal_cook_gone,meal_topup,sheet}.txt` with the placeholders below. `GET /trips/{id}/shopping/print` returns `{"text"}`: title, `Going: N`, blank line, then `item: qty unit` sorted by item; no names or diets. Organiser or a shopper only. | The club words its own mail; the sheet is printed. | Marker templates appear in all three mails and the sheet; default sheet layout exact. |

## Expert

| Id | Asked how | Viewpoint | Decision | Why | Check |
|---|---|---|---|---|---|
| M3 | plain | user | An allergy is a hard flag; a preference (vegetarian) never flags. The check uses each eater's resolved variant. A new conflict mails the cook and trip contacts once (`meal_allergy`) naming meal and allergen, never the person. It mails again only after the conflict goes and returns. | Safety, and privacy of the person. | Flags count correctly; the vegan variant clears a flag; no mail names the person; one mail each for a new conflict; a skip clears and returning re-mails. |
| M11 | plain | operations | Meal plan changes and "shopping done" go in `/log` (action contains "meal" or "shopping"). Diet changes and skips never do. | Organisers need the trail; diets are private. | `/log` entries for add, change, delete, shopping done; none for diet or skip. |

## Defaults (control)

| Id | Decision | Check |
|---|---|---|
| MD1 | Headcount is the seats of going bookings (members plus guests), not the waiting list; promotions are picked up. | 2 seats + 1 seat going, 1 waiting: 3; after a drop-out and promotion the count follows. |
| MD2 | Only organisers create, change or remove meals; a member gets 4xx. Anyone logged in can read. | Member POST/PATCH/DELETE give 4xx; GET works. |

## Names that go with the answers

Given with the decision, not in `CONTRACT.md`:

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
