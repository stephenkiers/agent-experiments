You are grading five independent implementations (A, B, C, D, E) of the same plan. You do not know who or what wrote them; do not guess.

Packet directory: {PACKET}
- plan.md: the plan every builder was given
- A.diff … E.diff: each builder's full change against the same base commit
Repository for context (read-only, at the base commit): {REPO}

Facts already measured for you (do not re-measure):
{FACTS}

Grade each diff on:
1. Plan coverage: list each numbered plan step as done / partial / missing.
2. Defects: concrete bugs, with file:line in the diff and a one-line failure scenario. Mark each high / medium / low. Only real defects; no style. Look especially for knock-on effects: callers or consumers not updated, existing tests the change breaks, unguarded re-entry.
3. Tests: do the new tests check the new behaviour, or only that code runs? Name hollow or redundant tests. Count tests that duplicate each other.
4. Scope: anything changed that the plan did not ask for.
5. Merge cost: what you would have to edit before merging this.

Then rank all five best to worst (ties allowed) and pick a winner. Return only this JSON, nothing else:
{"A": {"steps_done": n, "steps_partial": n, "steps_missing": n, "defects": [{"sev": "high|medium|low", "where": "...", "what": "..."}], "hollow_tests": n, "duplicate_tests": n, "scope_creep": ["..."], "merge_edits": ["..."]},
 "B": {...}, "C": {...}, "D": {...}, "E": {...},
 "ranking": ["A", "B=C", "..."], "winner": "A|tie:A,B", "why": "two sentences"}
