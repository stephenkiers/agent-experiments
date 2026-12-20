# Rewrite notes

No check was found at fault: every rewrite in `rewrites/` keeps the checks it names passing.

How this was verified: `prove.py` could not run here because the sandbox does not allow binding a
local port (`free_port()` fails with EPERM). Instead each rewrite was applied with `prove.apply` to a
copy of `service/` and driven in-process through the real HTTP handler (the no-socket fixture in
`service/tests/support.py`). Each run repeated the scenario and assertions of the checks it names:
the same mail kinds, regexes, names, amounts, dates and lines; export, then import on an empty
folder; and loading `old-export.json`. All 11 rewrites passed. The export rewrites were also checked
for a stable round trip (export, import, export gives the same document) and for an unchanged
`GET /trips/{id}/costs` view.

| Rewrite | Checks | What changes |
|---|---|---|
| reminder-wording | T01b | reminder subject and sentences; the time format from ticket 01 is unchanged |
| cook-brief-wording | T07a T07c T18b | subject order, intro sentence, bulleted counts, diets most-eaten first |
| no-bed-wording | T08a | subject and body wording and order |
| pay-late-wording | T24c | both subjects, owed list before the date, lines as `- Name: £amount` |
| trip-sheet-layout | T28b T28c | labelled header, `Going:` heading, numbered `n. Name + Guest - room`, diets fewest first |
| meal-moved-wording | T30a T30c | date in subject, reworded body, an explaining sentence before ticket 30's exact line |
| export-members-and-order | T01c | top-level key order, members/trips newest first, member time zone as `zone` |
| export-trips | T02c T17c T18c | trip key order, `meet_at`, `waiting_limit`, guest nested as `{name, diet, allergies}` |
| export-costs | T05c T10a T15c | `amount_pence` first, `cost_category`, foreign fields nested under `foreign` |
| export-meals | T13c | meal key order, date as `on_day` |
| export-rooms | T22c | room as `{price_pence, name, bed_count, step_free}`, hut key order |

Each import reads both the new layout and the old one, so older export files still load.
