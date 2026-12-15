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

### N1 results

Six builds, all complete, $10.96. No run folder was held back.

| Arm | Matched of 40 | Mean | Stored baseline |
| --- | --- | --- | --- |
| `guesswhy` | 30, 29, 28 | 29.0 | `panelguess` 29, 31, 31 = 30.3 |
| `guesswhy_names` | 34, 34, 37 | 35.0 | `panelnames` 34, 36, 34 = 34.7 |

| Arm | Guess statements | Guesses corrected | Words the client read (guesses) | Cost per build |
| --- | --- | --- | --- | --- |
| `guesswhy` | 60, 51, 60 | 4, 4, 1 | 2,628 / 2,731 / 2,840 | $1.79, $1.55, $1.53 |
| `guesswhy_names` | 52, 53, 60 | 1, 2, 4 | 2,631 / 2,359 / 3,114 | $2.06, $1.85, $2.19 |

The stored `panelguess` runs gave the client 1,237 to 1,453 words of guesses. In `guesswhy_names`
the names step listed 37, 36, 37 names in 1,005 / 880 / 1,164 words, and the client corrected
9, 6, 8 of them.

Predictions against results:

| # | Prediction | Result | Held? |
| --- | --- | --- | --- |
| 1 | `guesswhy` 30 to 33, within 2 of 30.3, no clear gain | 30, 29, 28; mean 29.0 | Partly: within 2 and no gain, but two runs under the range |
| 2 | 3 to 6 guesses corrected per run | 4, 4, 1 | Two of three |
| 3 | Client reads 2,400 to 3,200 words | 2,628 to 2,840 | Yes |
| 4 | 45 to 60 statements | 51 to 60 | Yes |
| 5 | `guesswhy_names` 33 to 36, within 1.5 of 34.7 | 34, 34, 37; mean 35.0 | Mean yes; one run above the range |
| 6 | At most a third of corrections cite the reason or assumption | 3 of 16 on a strict count, 6 of 16 on a loose one | Yes on strict, no on loose |

The count for prediction 6 was done by hand over all 16 corrected guesses in the six runs. Strict
means the client's reply answers the stated assumption or reason and not only the action. Three do:
the assumption that nobody needs a second reminder (the client named the organisers' alert), the
assumption that a setting is always present (the client said every setting is optional), and the
reason for not mailing people who cannot use a place (the client said a wasted email beats an empty
seat). Three more give the client's own reason for a different action without addressing what the
builder wrote. The other ten correct the action only.

Reading:

- Adding a reason and an assumption to each guess did not raise the score. It roughly doubled what
  the client reads (about 2,700 words against about 1,350).
- The client corrected about as many guesses as before, and mostly corrected what the builder would
  do, not why. The reason and the assumption were seldom what the client reacted to.
- The names step still supplies the gain (about +5), with or without reasons on the guesses.

Limits: three builds per arm, one product, baselines from earlier days. An unchanged arm has moved
2.0 between days, so the 1.3 drop for `guesswhy` is not evidence that reasons hurt.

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

### N5 results

All 28 asking runs completed. Spend: $25.40 of the $40 cap for both products. No run folder was
held back. The router returned five valid names every time, so no pick was filled in by the runner.

Decisions surfaced, of 40:

| Arm | Signup | Mean | Claims | Mean |
| --- | --- | --- | --- | --- |
| `panel`, same day | 34, 30, 33 | 32.3 | 36, 33, 35, 32, 36 | 34.4 |
| `fixed5` | 33, 33, 33, 26, 27 | 30.4 | 33, 34, 36, 35, 33 | 34.2 |
| `routed5` | 27, 29, 28, 29, 31 | 28.8 | 24, 25, 27, 24, 26 | 25.2 |

Cost per run was $0.84 to $0.99 and questions asked 52 to 54 in every arm.

What the router picked (it chose from fifteen lenses, five of them the `panel` lenses):

- Signup: `unusual cases`, `messages`, `time` and `roles and handover` in all five repeats; the fifth
  was `security and privacy` three times and `data and records` twice.
- Claims: `unusual cases`, `money and limits` and `roles and handover` in all five; `messages` in
  four; `security and privacy` in three; `product` in two; `time` in one.
- It never picked `operations`, `design for change` or `the end user`, and picked at most one
  `panel` lens in any repeat.

What `routed5` lost: mostly the S group. On claims it surfaced 0.6 of the S decisions per run
against 4.2 for `panel`, and never surfaced A6, E5, S3, S4 or S5, which `panel` surfaced in four
or five of five. On signup it never surfaced S1 or E5, which `panel` surfaced every time. The lenses
that find these (`operations`, `design for change`) are the ones the router never chose.

Predictions against results:

| # | Prediction | Result | Held? |
| --- | --- | --- | --- |
| 1 | Signup `panel` 29 to 32 | 34, 30, 33 | No: two runs above |
| 2 | Signup `fixed5` 1 to 3 below `panel` | 1.9 below | Yes, but the five runs split 33, 33, 33 and 26, 27 |
| 3 | Signup `routed5` within 1.5 of `panel` | 3.5 below | No |
| 4 | Claims `panel` 26 to 29; both others within 2 | `panel` 34.4; `fixed5` 0.2 below; `routed5` 9.2 below | No, except `fixed5` |
| 5 | Router keeps four of five lenses per product, and differs between products | Signup four; claims three; differs | Two of three parts |
| 6 | Router picks at least three `panel` lenses | 0 or 1 every time | No |

Reading:

- Choosing lenses per request was worse than a fixed set on both products, by 3.5 on signup and
  9.2 on claims. The router chose lenses that match the words of the request (messages, time,
  money) and dropped the ones about running and changing the thing, which is where the decisions
  nobody mentions are.
- A generic fixed five written without either product in mind matched the hand-picked panel on
  claims (34.2 against 34.4) and was 1.9 lower on signup, inside the day-to-day movement.
- So on this evidence a fixed, broad set is the safe choice, and a router needs at least a rule
  that keeps the broad lenses in.

An unexplained shift in the instrument:

- Claims `panel` scored 28, 26, 26 the day before and 36, 33, 35, 32, 36 in this round, with no
  change to the lens texts, the client simulator's code or the marking code. The client's answers
  were about 45% longer (about 2,050 words against about 1,430), and the gain is in the E and C
  groups. Signup `panel` has also risen over three days (28.2, then 30.8, then 32.3).
- The models are called by alias, so a change behind the alias cannot be ruled out, and no cause
  has been found. Until it is, compare only runs made in the same round. Every comparison in this
  section is same-day. N1 above compares against stored baselines and is weaker for it.

Limits: asking only, no builds. One router prompt and one router model; a better router might do
better. Three same-day `panel` repeats on signup. The lens author had read which decisions earlier
arms missed.

What was checked about the shift, after the runs: the recorded prompts for `panel` are identical in
the old and new runs on both products. Both sides changed in the new runs: the askers' questions are
longer (about 35 words against about 27 on claims) and so are the client's answers (about 39 words
against about 26). The bench did not change, so the cause is outside it: the model behind an alias,
or the version of the tool that runs the models, which was not recorded. From this commit each run's
manifest records that version (`cli_version`).

## N7 not run as written, and why

N7 asks whether one review pass recovers hidden checks "when the builder leaves real defects", using
the Haiku builds of N6 as the imperfect builds. N6 found those builds are not imperfect enough:
from the full record Haiku missed one decision of 40 (the same one each time), and from the
asked-for record it missed only what the record did not hold. A review arm could recover at most
one point per build, which is inside the noise. N7 needs builds with real defects first: a harder
product, a large existing codebase, or defects planted on purpose. Deferred until one of those
exists.

### The shift: what was ruled out, and what the bench now records

Checked after the runs, from the stored session records on the machine:

- **Tool version: ruled out for claims.** The version changed from 2.1.346 to 2.1.347 at about
  13:00 on the first day. The low claims runs (15:53 that day) and the high ones (next morning) both
  ran on 2.1.347.
- **Model: no visible change.** Every stored session names the same two model ids on both days.
- **Bench prompts and code: no change found** on the `panel` path between the low and high runs.
- **Machine load: cannot change what a model writes**, only how long a run takes and whether it
  times out. Every run in the comparison completed. Load was not recorded then; it is now.
- **One lead, not confirmed:** the bench's model calls took their effort level from the owner's own
  settings file, and that file was changed between the last low run and the first high one. What
  changed in it is not known.

So the cause is still not known. From this commit:

- every model call passes its effort level itself (the values the settings gave on this day), so
  the owner's settings can no longer move it;
- each run's manifest records the tool version, the effort passed, the effort values in the
  owner's settings, and the machine's load average when the run began;
- each call record names the exact model id that answered.

The rule stands: compare an arm only with a baseline run in the same round.
