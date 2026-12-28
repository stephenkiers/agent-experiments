I added the `line-split` command and committed it as `5c11485`. All 16 tests pass, including the ones against Postgres, and the type check is clean.

**What it does**
- A line can be split by `share`, `percent`, `quantity` or `amount`, and the shares always add up to the line amount to the cent.
- All five examples in the ticket are tested and give the stated results.
- A split replaces whatever the line was for before, and a later `line-assign` replaces the split. The replaced shares are kept, not deleted.
- Invalid input or an unknown id leaves the line unchanged.

**Beyond the ticket**
The existing decision records say a placed leftover cent must be stored with its reason. So a new migration (`0002_share_split.sql`) saves, for each split share, the method, the value given and whether it got an extra cent. I recorded this in a new record (ADR 0014) and added the leftover-cent rule to ADR 0002.

**Two decisions for you** (both in `QUESTIONS.md`)
- **Zero amounts:** an `amount` split accepts a part of `"0.00"`, because the ticket sets no minimum.
- **Showing the reason:** it is stored but not printed, so for now you can only see it in the database. The ticket fixes how a line looks, and a printed field would have to be kept from then on.

During the test run, the sandbox blocked one connection to `registry.npmjs.org`, probably npm checking for updates. It didn't affect the results.