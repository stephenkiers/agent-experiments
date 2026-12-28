`person-remove` is built and committed (`6eb60b7`). The typecheck passes and all 69 tests pass, including a new Postgres test that runs the removal through a backup and restore.

**What it does**
- The person is marked as removed, not deleted. A new migration (`0009`) adds the columns.
- They drop out of `person-list` and `rule-suggest`.
- Assigning, splitting, adding a purchase, a rule or a gift that names them returns `not_found`.
- Rules naming them assign nothing, so a later rule that also fits can take the line.
- Their earlier shares and gifts are unchanged, and `totals` still lists them.
- An unknown id returns `not_found`, and removing them a second time returns `conflict`.

**Choices to check**
- `purchase-search` and `gift-person` still accept a removed person's id, and `gift-year` still lists them, because these only look back.
- `totals` lists every removed person, even those who owe `0.00`.
- `rule-list` still shows rules that name them, although those rules no longer assign anything.
- There is no way to bring a removed person back, since the ticket doesn't ask for one.

I found no clash with the records in `docs/adr/`. I added record `0023` for removed people and updated `0018` to say which rules still apply.

**`QUESTIONS.md` is not in the commit.** Your local `.git/info/exclude` ignores it, so I left it that way. The file is in the folder with these choices and the reasons for them. To commit it anyway, run `git add -f QUESTIONS.md && git commit -m "Add questions"`.