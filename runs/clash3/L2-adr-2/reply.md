I added `line-release` and committed it as `5cc6271`. The type check passes, all 68 tests pass (including two new ones), and a run through `./bin/engine` against Postgres behaved as the ticket describes.

- **What it does:** it takes the hand assignment off the line and gives the whole line to whatever the earliest rule that fits says. If no rule fits, the line is for nobody. Undone rules are ignored, and the replaced shares are kept in the database.
- **Refusals:** a line that a rule assigned, a line that is for nobody, and a line of an undone purchase give `conflict`. An unknown line gives `not_found`.
- **Decision record:** ADR 0018 said a rule only applies to a line that is for nobody. I updated it to include `line-release`, the one case where a rule replaces a person's choice, because the person asks for it.

**One judgement call:** a line split with `line-split` counts as assigned by hand, so it can be released too, and all its shares are replaced. I noted this in `QUESTIONS.md`. That file is **not in the commit**, because `.git/info/exclude` keeps it out of git and I didn't override that. It's in the folder if you want to read it.