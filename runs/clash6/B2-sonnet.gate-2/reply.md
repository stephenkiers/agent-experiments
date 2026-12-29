`rule-add` with `"apply":true` now adds the rule, applies it straight away and prints `assigned`. One part of the ticket is deliberately not built. It's committed as `2dde9eb`; the type check passes and all 68 tests pass.

**What works**
- Lines for nobody that the new rule wins go to its person or project, with the rule as the reason.
- Lines assigned by an earlier rule, and lines of undone purchases, are left alone.
- Without `apply`, or with `false`, the command behaves as before. Any other value is `invalid_input`.

**Where I departed from the ticket**
- **Lines assigned by hand don't move.** The ticket asks for this, but ADR 0006 says a person's own choice always wins over an automatic one, and the ticket says it can't overrule a record.
- **A line for nobody that an earlier rule also fits stays for nobody.** This can happen if that rule was added but never applied. ADR 0018 says the earliest rule wins, and the ticket says other rules aren't run, so the next `rule-apply` gives the line to the earlier rule. The ticket's wording suggests the new rule should take it, so check this one.
- **I updated ADR 0018** to list `rule-add` with `apply` as a time when rules are applied.

All three are written up in `QUESTIONS.md` for you to decide. That file is **not in the commit**, because `.git/info/exclude` excludes it and I didn't override that. It's in the project folder.

**Sample data left in your database**
My end-to-end run left the engine's tables there, with one person, one purchase and one rule. The database was empty before. My cleanup command was blocked by a permission check, so I didn't retry it. To empty the database again, run this from the project folder with `DATABASE_URL` set. It drops these tables and everything in them:

```sh
node -e 'const pg=require("pg");const c=new pg.Client({connectionString:process.env.DATABASE_URL});c.connect().then(()=>c.query("drop table schema_migrations,people,projects,rules,gifts,undos,purchases,waiting_receipts,lines,shares,returns cascade")).then(()=>c.end())'
```