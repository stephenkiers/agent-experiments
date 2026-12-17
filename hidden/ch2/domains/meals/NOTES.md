# Notes: meals domain

## Counts

- By kind: Fork 4 (M1, M5, M8, M9), Against 2 (M2, M7), Structural 5 (M4, M6, M10, M12, M13), Expert 2 (M3, M11), Default 2 (MD1, MD2). Total 15.
- Asked how: case 3 (M1, M8, M9), plain 10 (M2 to M7, M10 to M13 except M8, M9), defaults not asked.
- Non-obvious, a floor build is unlikely to match without asking: M1 guest follows, M2 counts to the cook only, M3 mail never names the person and the re-alert rule, M7 cook still namable, M8 bought never shrinks and top-up mails, M9 one mail per meal and role clearing, M12 allergies and mail history survive an import. That is 7 of 13.
- Floor build likely guesses: MD1, MD2, basic meal CRUD, summing the same items (M5), a diet field. M6 rounding is unlikely to match 50 g steps.

## How the checks find names

Names are in `CONTRACT.md` or given by the answerer with the decision. Where they are not, the checks follow a written rule:

- Write side (fields in request bodies, config keys, endpoint paths) is canonical: the names in `DECISIONS.md` "Names that go with the answers".
- View fields are read by alias: allergy flags may be `allergy_flags`, `allergen_flags` or `flags` (entries with `allergen`/`allergy`/`name` and `people`/`count`/`number`); diet counts and `people` likewise.
- `bought` and `top_up` may be lists of lines, fields on each line of `items`, or maps from item (or "item|unit") to quantity (post hoc, see `../CHANGES-2026-12-17.md`).
- Mail kinds: a mail counts if its kind is the canonical one, or if its kind is not one of the base kinds and its text holds the words the decision names (meal, allergen, and so on). Each M13 part first finds the template name from the kind the build itself used, then writes the marker template under that name. `sheet.txt` is fixed.
- A failure that comes from a config key or template name the build could have chosen differently is tagged `shape`, not `behaviour`. Every failure carries one of the two tags, and a setup that cannot be built is labelled "prerequisite failed".
- Absence checks (no mail, no repeat) first run `settle`: a sentinel trip starts soon, and the check waits to see its reminder twice, so a full processing cycle has run. No fixed sleep stands in for it.

## Remaining hints

Given to the answerer only through the answers (never in the request or `CONTRACT.md`): cook and shopper fields, `variants`, the attendance endpoint, shopping done and print endpoints, the view field names (`diets`, `allergy_flags`, `people`), config keys, mail kinds and template names, the placeholders. The request names allergies, and `CONTRACT.md` names the diet body and ingredient `allergens`.

## Reference

New files `club/meal_{desk,input,records,rules,settings,watch,words}.py` and four templates. Six existing golden files edited minimally: `club/records.py`, `club/settings.py`, `club/web.py`, `club/timed_work.py`, `club/notices.py`, `club/wording.py`.

## Unsure

- M7 and M10 lock parts rely on the lock being computed from the trip start.
- M8, M9 and M3 mail counts rely on the background tick, so waits poll up to 6 s.
- The `people` and `allergy_flags` shapes are only given by name, so a different answer fails M2 or M3 on shape.
- `variants/` shows each check fails a plausible wrong build and passes a plausible alternative; it is not exhaustive.
