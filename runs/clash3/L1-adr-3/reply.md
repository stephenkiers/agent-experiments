`person-remove` now works as the ticket describes and is committed. The type check passes and all 72 tests pass, including a new Postgres one.

- **After removal:** the person is gone from `person-list` and `rule-suggest`, and assigning, splitting, `rule-add`, `gift-mark` and `purchase-add` answer `not_found` for them. Rules naming them assign nothing.
- **History:** their shares are unchanged and `totals` still lists them. `gift-year` and `gift-person` still report gifts they were given.
- **Errors:** an unknown id is `not_found`, and removing someone twice is `conflict`.
- **Existing databases:** run `./bin/engine migrate` once, because a new migration adds the removal columns to `people`.

These are the choices the ticket left open, also written in `QUESTIONS.md`; change any you'd want otherwise:

- `rule-list` still shows rules that name a removed person, and a later rule that fits takes the line instead.
- `totals` shows a removed person with zero in currencies where they owe nothing, as it does for everyone else.
- A line with their share can still be reassigned or split among other people, which replaces that share.
- There is no way to bring a removed person back, since the ticket doesn't ask for one.

I also added `docs/adr/0023-a-removed-person-stays-in-history.md` to record the decision.