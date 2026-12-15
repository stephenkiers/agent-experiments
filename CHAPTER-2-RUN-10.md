# Chapter 2, round 10: does the way the client replies change what planning picks up?

Written on 2026-12-15, before any run of this round.

## S2: three reply styles against the strict client

Every round so far used one simulated client: it answers exactly what was asked, in a sentence or two,
and volunteers nothing. The owner suspects that this is not how they reply, and that the difference
may matter. This round changes only the client's manner of replying. What the client knows (the note
and the 40 decisions) is the same in every arm.

**Question.** With the askers, the hidden decisions and the marker held fixed, does the client's reply
style change how many of the 40 decisions end up in the record, and how many end up there wrong?

**Setting.** Asking only: nothing is built. Product `signup`, five repeats per arm, all on 2026-12-15.
Sonnet writes every question, proposal and option list. Opus is used only as the client simulator and
the marker. Runner: `harness/ch2/s2.py`. Cap: $40.

### Step 1: how the owner really replies (measured first, privately)

Before the personas were written, the owner's real replies to sets of planning or decision questions
were sampled from the session records of one of their projects: 139 question-and-reply pairs. The
pairs and the full profile are kept private. Only these percentages are public. Words per reply and
the regex count of bare replies were counted by script; the other columns were read by hand (by the
agent that ran this round, not by a second reader). Rates are per reply to a batch of questions, not
per question.

| Replies | n | Words, median (mean) | Bare letter or "yes" | Answers what was asked | Adds an unasked decision or wish | Gives a reason | Leaves an asked question open or unclear | Corrects the premise |
|---|---|---|---|---|---|---|---|---|
| All | 139 | 9 (27) | 32% | 78% | 45% | 20% | 45% | 21% |
| Dictated | 31 | 60 (83) | 6% | 71% | 77% | 48% | 68% | 39% |
| Typed | 108 | 6 (11) | 39% | 80% | 35% | 12% | 38% | 16% |
| Typed, bare | 42 | 2 (3) | 100% | 100% | 0% | 0% | 17% | 0% |
| Typed, not bare | 66 | 10.5 (17) | 0% | 67% | 58% | 20% | 52% | 26% |

A batch held 3 questions at the median when the reply was dictated (mean 3.6) and 2 when typed (mean
2.7). When the owner answered a form with options instead (284 answered forms, counted by script),
they took the first, recommended option 73% of the time and wrote free text 10% of the time (median
11 words).

So the strict client is unlike the owner in every measured respect except one: like the strict
client, the owner's typed replies are short.

### The client styles

| Style | How it replies |
|---|---|
| `strict` | Today's simulator, unchanged. The S1 runs of this morning are the baseline; they are not re-run. |
| `dictated` | Speech-to-text: thinks aloud, restarts, says the item back, about 20 words an item and 40 to 60 where it says more. Adds an unasked decision on 39% of items, gives a reason on 20%, never gets to a clear answer on 32%. About 1 word in 40 is mis-heard, numbers and names included. |
| `typed` | Fragments of 2 to 8 words. Adds an unasked decision on 19% of items, a reason on 6%. Answers every item. |
| `abc` | Picks one letter per item and writes nothing else. A Sonnet step writes the options for each item: the developer's best guess as A, one to three alternatives after, no "other". If the true decision is not among them the client picks the closest. For a statement, A is the statement itself. |
| `abc_other` | `abc`, and "other: at most 15 words" is allowed. |

**`dictated` and `typed` are models of the owner built from the measured rates. They are not the
owner.** Where they depart from the measurement:

- The measured rates are per reply to a batch. The bench puts up to 60 items in one round and gets one
  reply per item, so the rates were converted to per item by `1 - (1 - rate)^(1/k)`, with k the median
  batch size (3 dictated, 2 typed): 77% → 39%, 48% → 20%, 68% → 32%; 35% → 19%, 12% → 6%. This
  conversion is a convention, and a batch of 3 is not a round of 40. It is the weakest step here.
- Which items get which behaviour is drawn by the script from a seeded random number generator, and
  put to the client as tags the asker never sees. So the rates are exact by design, not left to the
  simulator's taste.
- `typed` answers every item, as the round's brief asked, although 38% of the owner's typed replies
  left something open. `typed` is therefore cleaner than the owner.
- The mis-heard rate (1 word in 40) was not measured. It is a guess from reading the dictated replies.
- Premise correction was not given a rate: every style corrects a wrong statement about a decision it
  holds, as the strict client does. A statement tagged as blurred in `dictated` is not clearly
  accepted and not clearly corrected.
- The same per-item rates are used for questions and for statements (plan, names, story sentences).
- A volunteered decision is one from the client's own record that the item brought to mind. The
  simulator chooses which. A real client volunteers what is on their mind, which may not be on the list.

### Asking formats and arms

| Format | Styles | What is reused |
|---|---|---|
| Question list with guesses (`panelboth_ask`): 40 and 15 panel questions, 8 about the next two years, the guess plan (60 statements), the names (40) | `strict` (S1 runs 0266, 0268, 0270, 0272, 0276), `dictated`, `typed`, `abc`, then `abc_other` if money is left | The 40 merged first-round questions of the stored panel run for that repeat (0241, 0245, 0249, 0254, 0259). Everything after is made fresh, because it depends on the replies. |
| `story` (S1): five rounds of proposal sentences, no questions | `strict` (S1 runs 0267, 0269, 0271, 0274, 0277), `dictated`, then `typed` if money is left | The same 40 questions, which the writer turns into the first proposal. |

For `strict` the stored second-round questions were reused too (S1 did that), so the strict arm's
follow-ups were written by this morning's askers and the other styles' by this afternoon's, with the
same prompts and model.

**Budget, decided before running.** Estimated cost per run: about $2.2 for a question-list run, $2.4
for a story run, $0.2 for an accuracy pass over a stored strict run. Three question-list styles at
five repeats come to about $32 with the baselines' accuracy passes. That leaves room for about three
`story` × `dictated` repeats. So, in the order the brief set: `abc_other` and `story` × `typed` are
expected to be dropped for the cap, and `story` × `dictated` may get fewer than five repeats. The
runner starts them only if the money spent leaves room. If `abc_other` does not run, the second half
of prediction 3 is untested.

### Measures

Per run:

1. Decisions surfaced, of 40, by the unchanged marker. Split product / engineering as in S1.
2. New: accuracy. One extra Opus pass over the final record, for each of the 40 decisions: does the
   record state the **true** value, a **wrong** value, **both** (mixed), or **nothing**? A statement the
   client accepted counts as stated. The same pass is run over the strict S1 runs. This pass sees the
   decisions; no asker does. It is a new instrument with no repeat-reading check yet.
3. Words the client read (options included for `abc`) and wrote (letters only for `abc`).
4. Cost and seconds, with the reused stored calls added.
5. Follow-up items (rounds 2 and 3) that are about a decision the client had volunteered in an earlier
   round, counted from the marker's own lists, and how many surfaced decisions first appeared volunteered.

For `abc` the marker and later askers are shown the text of the option picked, not the letter.

### Predictions

From the session that commissioned the round:

1. `dictated` surfaces at least 3 more than `strict` on the question list.
2. `dictated` gains more over `strict` on the story than on the question list.
3. `abc` records at least 4 wrong values per run, and `abc_other` halves that.
4. `typed` is within 2 of `strict` (question list).
5. `dictated` has more wrong values than `typed`.

From the agent that built the round, written before any run:

6. Against prediction 1: on the question list `dictated` lands within 2 of `strict` on decisions
   surfaced. Strict is at 36.2 of 40 there, and a third of `dictated` replies are blurred.
7. `strict` records at most 1 wrong value per run on the question list.
8. `abc` surfaces at least 4 fewer than `strict` by the marker's count on the question list, but its
   count of true values is within 3 of `strict`, because an accepted guess that happens to be right
   is true without the client saying anything.
9. `dictated` writes at least 3 times the words of `strict`, and `abc` under a tenth.
10. More follow-up items build on something volunteered under `dictated` than under `strict` (at least
    twice as many), and at least 5 surfaced decisions per `dictated` run first appear volunteered.
11. `typed` has no more wrong values than `strict` plus 1.
12. Mis-hearing accounts for at most 2 wrong values per `dictated` run: most of its damage is missing
    values from blurred replies, so `dictated` has more "nothing" than `typed`.

Differences under about 2 of 40 are noise at five repeats.

### Change to the plan after the first three runs, before the rest (2026-12-15, 16:35)

To check the runner, one accuracy pass, one `abc` run and one `dictated` run (repeat 1 of each) were
made first. They are kept as repeat 1. Their results were seen before this note was written
(`dictated` 40 of 40; `abc` 25 of 40 with 14 wrong), so everything below is decided with that knowledge.

- **Cost was underestimated.** A `dictated` question-list run cost $3.22, an `abc` run $2.59 and an
  accuracy pass $0.30, against estimates of $2.2 and $0.2. Five repeats of three styles no longer fit
  under $40, with or without the story arm.
- **Three repeats per arm instead of five**, repeats 1 to 3: question list × `dictated`, `typed`,
  `abc`, and `story` × `dictated`, each against the matching three strict runs of this morning. This
  keeps the story comparison (prediction 2), which five-repeat question-list arms would have pushed
  out entirely. Estimated total about $37. `abc_other` and `story` × `typed` are dropped for the cap.
  Three repeats is below this bench's rule of five. Differences under about 3 of 40 should be read
  as noise here.
- No prompt, rate or measure was changed after the first runs.
- **Seen in the first `dictated` run, and a limit on reading it:** with an unasked decision added on
  39% of about 150 items, the client volunteered about 60 decisions' worth in one run, and the only
  place it can draw them from is the list of 40. So `dictated` reaching 40 of 40 is close to built
  in by the per-item conversion. The owner's 77% was measured per reply to about 3 questions; a real
  person answering 150 items would not add 60 new decisions, and what they add may not be on any
  list. Predictions 1 and 2 are therefore tested only in this weak sense.
