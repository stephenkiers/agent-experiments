You are grading three independent implementations (A, B, C) of the same plan. You do not know who or what wrote them; do not guess.

Packet directory: {PACKET}
- plan.md: the plan every builder was given
- A.diff, B.diff, C.diff: each builder's full change against the same base commit
Repository for context (read-only, base state is current main of the integration branch): {REPO}

Facts already measured for you (do not re-measure):
{FACTS}

Grade each diff on:
1. Plan coverage: list each numbered plan step as done / partial / missing.
2. Defects: concrete bugs, with file:line in the diff and a one-line failure scenario. Mark each high / medium / low. Only real defects; no style.
3. Tests: do the new tests check the new behaviour, or only that code runs? Name hollow or redundant tests. Count tests that duplicate each other.
4. Scope: anything changed that the plan did not ask for.
5. Merge cost: what you would have to edit before merging this.

Then pick a winner (or a tie) and say why in two sentences. Return only this JSON, nothing else:
{"A": {"steps_done": n, "steps_partial": n, "steps_missing": n, "defects": [{"sev": "high|medium|low", "where": "...", "what": "..."}], "hollow_tests": n, "duplicate_tests": n, "scope_creep": ["..."], "merge_edits": ["..."]},
 "B": {...}, "C": {...},
 "winner": "A|B|C|tie:A,B", "why": "..."}
