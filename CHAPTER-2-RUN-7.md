# Chapter 2, round 7: guesses with reasons (N1), and fixed against routed lenses (N5)

Experiments N1 and N5 of `NEXT-EXPERIMENTS.json`. Written before any run of this round.

## N1: guesses with a recommendation and a reason

Question: does the client correct more when each guess says what the developer will do, why, and
the assumption it rests on, compared with a bare list of guesses?

Stage 2 (builds), signup product, three repeats per arm. Runner: `harness/ch2/n1.py`. Cap $40.

| Arm | Baseline | Change |
|---|---|---|
| `guesswhy` | `panelguess` (runs 0072 to 0074: 29, 31, 31) | Each guess is written in four parts: the situation, what the developer will do, why in one sentence, the assumption it rests on. |
| `guesswhy_names` | `panelnames` (runs 0078 to 0080: 34, 36, 34) | The same guess wording, then the names step unchanged. |

Fixed in advance: same source transcript (the middle `panel` run), same limit of 60 statements, same
client REVIEW prompt, same Sonnet builder. Only one sentence of the guess prompt differs.

Measures: decisions matched of 40; guesses sent and corrected; words the client read; cost. After
the runs, each correction is read by hand and counted as citing the stated reason or assumption, or
not.

Limits:

- The baselines were built on earlier days; no same-day baseline build is run. Round 5 saw the
  asking baseline move 2 points between days.
- The client is simulated. Its rule is to correct a statement only when it goes against a recorded
  decision; it does not argue with reasons as a person might. A null result here says little about a
  real person.
- Three repeats, one product. Differences under about 2 of 40 are noise.

Predictions:

1. `guesswhy`: 30 to 33 matched, mean within 2 of `panelguess` (30.3). No clear gain.
2. Corrections rise a little: 3 to 6 per run (baseline 2, 3, 3).
3. The client reads about twice as many words: 2,400 to 3,200 for the guesses (baseline 1,237 to
   1,453).
4. Fewer than 60 statements are sent (45 to 60), because each is longer.
5. `guesswhy_names`: 33 to 36, mean within 1.5 of `panelnames` (34.7).
6. At most a third of corrections cite the stated reason or assumption.

## N5: fixed five against five chosen per request

Question: is one fixed set of five generic one-line lenses as good as a set chosen for each request
from a library?

Stage 1 (asking only), strict client simulator, both products, five repeats. Runner:
`harness/ch2/n5.py`. Cap $40.

| Arm | Change from `panel` |
|---|---|
| `fixed5` | Five generic lenses (purpose, people, rules, things going wrong, keeping it going), the same on both products. |
| `routed5` | One Sonnet call per run reads the request and contract and picks five lenses from a library of 15. |
| `panel` | None. Fresh same-day repeats: 3 on signup (repeats 11 to 13), 5 on claims (repeats 4 to 8). |

The library is the panel's five lenses, the two extra lenses and the two-years lens of round 5, and
seven new ones. The texts are in `n5.py` and were written once, before any run.

Limits:

- **The author of the lens texts has read which decisions earlier arms missed on both products.**
  The texts were written to be generic and are not edited after a run, but they are not blind.
- The `panel` lenses were written for signup and are used unchanged on claims, so `panel` is itself
  a fixed five. It is "hand-picked" only on signup.
- Stage 1 only: surfaced decisions, not builds.
- Differences under about 2 of 40 are noise.

Stored `panel` results: signup 29, 27, 25, 30, 30 (earlier days) and 32, 30, 30, 32, 30 (the day
before this round); claims 28, 26, 26.

Predictions:

1. Signup `panel`, same day: 29 to 32.
2. Signup `fixed5`: mean 1 to 3 below same-day `panel`.
3. Signup `routed5`: mean within 1.5 of same-day `panel`.
4. Claims `panel`: 26 to 29. Claims `fixed5` and `routed5`: both within 2 of it.
5. The router picks at least four of the same five lenses in every repeat on one product, and its
   picks differ between the two products by at least one lens.
6. The router picks at least three of the `panel` lenses every time.
