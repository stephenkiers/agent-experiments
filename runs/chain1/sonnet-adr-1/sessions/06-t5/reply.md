The ticket is finished and in `main`. The type check is clean and all 38 tests pass, including the ones that run the real command line against Postgres.

- **Rules:** `rule-add`, `rule-list` and `rule-apply` work, and new purchases, typed in or read from a receipt, are checked against the rules.
- **Why:** every line now has a `reason`. It comes from the line's current shares, so it changes whenever they do. Lines stored before this count as assigned by hand.
- **Suggestions:** `rule-suggest` works as described and changes nothing.
- **Database:** `migrations/0004_rules.sql` is new, so run `./bin/engine migrate` once on an existing database.
- **Records:** I added `docs/adr/0018-rules-and-why-a-line-is-assigned.md`.

I committed on a `t5` branch and merged it into `main`.

`QUESTIONS.md` is in the folder but **not in git**, because `.git/info/exclude` ignores it. These are the decisions in it most worth checking:

- A `line-split` with only one part counts towards suggestions, since the line ends up wholly for one person or project.
- "A to Z" means plain character-code order, so "éclair" sorts after "zucchini".
- A rule's `match` is used exactly as typed, including any spaces at either end.