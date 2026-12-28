T6 is built and committed as `7acecb2`. All 56 tests pass (51 existing, 5 new) and the typecheck is clean.

**What I added**
- **`gift-mark` / `gift-unmark`**: mark a line as a gift to a person with an optional occasion; marking again replaces the earlier mark. Both print the line, and every line now carries a `gift` field (`null` when not a gift).
- **`gift-year`**: gifts in one year and currency, grouped by person. People are ordered by total (largest first), ties by the order added. Gifts are ordered by date, then line order. Each gift's amount is the line amount less its returns.
- **`gift-person`**: one person's totals and counts per year, earliest first.
- Errors follow the contract: `not_found` for unknown lines or people, `conflict` for unmarking a non-gift, `invalid_input` for bad fields.

**Choices I made**
- Storage is two new columns on `purchase_lines` (`gift_person_id`, `gift_occasion`), added by `migrate`. I ran `migrate` twice on the real database and it is safe.
- Open duplicate cases (not yet resolved) are counted as gifts, matching how `totals` treats them. The ticket only excludes removed duplicates. This is one filter to change if you want them left out.
- A blank or spaces-only occasion is `invalid_input`; an absent or `null` one is stored as `null`.
- A fully returned gift still counts, at `"0.00"`.

**Needs your attention**
- **QUESTIONS.md is not committed.** It is written in the folder with the decisions above, but `.git/info/exclude` in this clone ignores it, so git refuses to add it. I did not change that exclude file. If you want it in the repo, remove that line from `.git/info/exclude` and commit the file.
- The sandbox blocked an npm registry request during `npm test`. The tests still passed, so it looks like a background check. I did not need the network.