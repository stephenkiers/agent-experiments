Discounts are built and committed (`75aa8a3`). The type check is clean and all 79 tests pass, including the Postgres ones.

- **Adding and printing:** `purchase-add` takes `discounts`, and each purchase prints them with an `id`; `whose` is `null` when left out.
- **Errors:** an unknown person is `not_found`, and discounts adding up to more than `items` are `invalid_input`.
- **Totals:** `total` is reduced by the discounts, including in search, count and duplicate detection. In `totals`, people, projects and `unassigned` still add up.
- **Storage:** a new migration adds a `discounts` table, which backup and restore include.
- **Records:** I added ADR 0024 and updated ADR 0023. I found no record that the ticket clashes with.

**Please check these two decisions**, since the ticket left them open:

1. **Who gets a discount:** it comes off the `whose` person's part of that purchase first. Any excess, and any discount with no `whose`, is shared in proportion to what each still has to pay. If `whose` should only be a note, the change is in `src/core/discounts.ts`.
2. **Returns on a discounted bill:** returning items at full price could leave less than zero to pay. In that case the purchase counts as zero in `totals`, and `return-add` still accepts the return. You might prefer it to refuse returns above what was actually paid.

**`QUESTIONS.md` is not in the commit.** It holds both questions, but `.git/info/exclude` lists it, so I left it on disk only. To commit it anyway, run `git add -f QUESTIONS.md`.