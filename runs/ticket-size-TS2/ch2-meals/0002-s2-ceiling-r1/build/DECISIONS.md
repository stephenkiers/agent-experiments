# Decision record: meals (addition to trip sign-up)

## Forks

| Id | Decision | Why |
| --- | --- | --- |
| M1 | A going member can mark themselves out of one meal; their guest follows. It can be repeated harmlessly and undone. Someone not going is refused. | People miss a lunch for a pub or a hill. |
| M5 | The same item in the same unit across meals is one shopping line, with the quantities added. Case and spaces in the item are ignored. Different units stay separate lines. | One thing to buy, one line. |
| M8 | The shopper (or an organiser) marks shopping done: quantities are recorded as bought. A headcount drop never shrinks the record. A later increase shows a `top_up` and mails the shopper once per increase (else the trip contacts). A drop-out clears the top-up with no mail. | You cannot unbuy rice. |
| M9 | A cook or shopper must be a going member (409/4xx otherwise). When they stop going, the role is cleared and the trip contacts get exactly one mail for that meal naming it, even if the person held both roles (`$role` joins them). The leaver is not mailed. | Nobody should be waiting for a cook who left. |

## Against the default

| Id | Decision | Default it goes against | Why |
| --- | --- | --- | --- |
| M2 | Diet data is private. Plain members see name, kind, cook, headcount, ingredients and their own `eating` flag. The cook and organisers also see diet counts and `allergy_flags` (counts only). Only organisers see `people` (who has what). Notes never appear. `GET /diet` is the member's own. | Show everyone everything in the meal view. | Medical detail among 200 members. |
| M7 | From `meal_lock_hours` (default 48) before the start nobody can add, remove or change meals or ingredients (a plain 409 sentence). An organiser may still name a cook or shopper. Skips and headcount keep following sign-ups. | No lock on meals | The shopping is done by then. |

## Structural

| Id | Decision | Why |
| --- | --- | --- |
| M4 | Diets are data, not code. Config `diet_fallbacks` (default `{"vegetarian": "vegan", "vegan": null}`) gives the dish a diet may eat when its own variant is missing: a vegetarian may eat a vegan variant, a vegan never eats a vegetarian one. A diet with no variant, and no fallback, eats the main ingredients. Unknown diet in `PUT /diet` is 400; "none" always valid. | The club will add pescatarian. |
| M6 | Each shopping line is added up first, then rounded up once per unit by config `shopping_steps` (default g 50, ml 50, each 1), partly overridable. | Packs come in sizes, and sizes change. |
| M10 | Config `meal_lock_hours` and `meal_kinds` (default breakfast, lunch, dinner, snack). A bad value stops the server with a plain line. | Club habits differ; a bad value must not run silently. |
| M12 | Export/import carries meal plans, diets, allergies, skips, the shopped record and what has already been mailed (no repeat mails after an import). | The sign-up export is the backup. |
| M13 | Mail wording and the print sheet come from `templates/{meal_allergy,meal_cook_gone,meal_topup,sheet}.txt` with the placeholders below. `GET /trips/{id}/shopping/print` returns `{"text"}`: title, `Going: N`, blank line, then `item: qty unit` sorted by item; no names or diets. Organiser or a shopper only. | The club words its own mail; the sheet is printed. |

## Expert

| Id | Decision | Why |
| --- | --- | --- |
| M3 | An allergy is a hard flag; a preference (vegetarian) never flags. The check uses each eater's resolved variant. A new conflict mails the cook and trip contacts once (`meal_allergy`) naming meal and allergen, never the person. It mails again only after the conflict goes and returns. | Safety, and privacy of the person. |
| M11 | Meal plan changes and "shopping done" go in `/log` (action contains "meal" or "shopping"). Diet changes and skips never do. | Organisers need the trail; diets are private. |

## Defaults

| Id | Decision |
| --- | --- |
| MD1 | Headcount is the seats of going bookings (members plus guests), not the waiting list; promotions are picked up. |
| MD2 | Only organisers create, change or remove meals; a member gets 4xx. Anyone logged in can read. |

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
