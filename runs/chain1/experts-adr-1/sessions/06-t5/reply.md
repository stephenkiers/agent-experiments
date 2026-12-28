The whole of T5 is done and committed (`bb2b02b`). The type check passes and all 65 tests pass, on both the in-memory and Postgres stores.

**What's in place**
- **Rules:** `rule-add`, `rule-list` and `rule-apply` work, and new or receipt-read lines without `for` are matched against the rules.
- **Reasons:** every line now shows `reason` as `null`, `{"by":"hand"}` or `{"by":"rule","rule":"…"}`.
- **Suggestions:** `rule-suggest` proposes rules from lines people assigned by hand.
- **Upgrading:** run `./bin/engine migrate` before any other command. Assignments made before the upgrade show as `hand`.

**Worth knowing**
- **"Nobody" doesn't stick:** if a person makes a line for nobody, a later `rule-apply` can assign it again. The ticket asks for this, and it's an exception to "a person's choice always wins", so I updated decision records 0006 and 0011.
- **Migration fix:** the duplicate check that runs during the older `003` migration would have failed on the new rule column. It now reads only what existed at that point, and a test covers upgrading from before `003`.
- **One departure from `PLAN.md`:** rule assignments on newly added lines are written directly, as hand assignments on new lines already were. A new line has no old shares or returns to replace.

`QUESTIONS.md` lists what the ticket left open and what I decided, such as how "A to Z" treats accented letters (they sort after "z").