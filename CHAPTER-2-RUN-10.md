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

## Results (2026-12-15)

20 run folders: 14 new asking runs and 6 accuracy passes over this morning's strict runs. Spend
$37.22 of the $40 cap. Tables are printed by `harness/ch2/s2_report.py` from the run folders.

What ran against the plan above:

- Question list × `dictated`, `typed`, `abc`: three repeats each (repeats 1 to 3).
- `story` × `dictated`: three repeats.
- `story` × `typed`: **two repeats only.** The note above dropped this arm. When the four planned
  arms had finished, the runner's spare pass found room under the cap for two runs and made them;
  the third was skipped for the cap. Read it as two runs.
- `abc_other`: **not run** (cap). The second half of prediction 3 is untested.
- `strict`: not re-run. Repeats 1 to 3 of this morning's S1 arms, with the new accuracy pass added.
- The commissioning session set a line of $36 for dropping arms. The spare pass used the $40 cap
  instead, so the round ended $1.22 over that line.

### Per run

T / W / M / N = decisions the final record states with the true value / a wrong value / both in
different places / not at all, of 40, by the accuracy pass.

Question list:

| Style | Repeat | Surfaced | T | W | M | N | Words read | Words written | Cost |
|---|---|---|---|---|---|---|---|---|---|
| `strict` | 1 | 38 | 38 | 0 | 0 | 2 | 4,917 | 1,845 | $2.07 |
| `strict` | 2 | 36 | 36 | 0 | 0 | 4 | 4,553 | 2,042 | $2.16 |
| `strict` | 3 | 34 | 34 | 0 | 0 | 6 | 5,022 | 1,832 | $2.05 |
| `dictated` | 1 | 40 | 40 | 0 | 0 | 0 | 4,993 | 5,090 | $3.22 |
| `dictated` | 2 | 39 | 40 | 0 | 0 | 0 | 4,796 | 5,364 | $3.13 |
| `dictated` | 3 | 40 | 40 | 0 | 0 | 0 | 5,217 | 4,959 | $3.05 |
| `typed` | 1 | 38 | 39 | 0 | 1 | 0 | 4,410 | 921 | $2.19 |
| `typed` | 2 | 40 | 40 | 0 | 0 | 0 | 5,422 | 965 | $2.30 |
| `typed` | 3 | 37 | 38 | 0 | 1 | 1 | 4,381 | 770 | $2.05 |
| `abc` | 1 | 25 | 21 | 14 | 0 | 5 | 13,184 | 152 | $2.59 |
| `abc` | 2 | 26 | 20 | 10 | 2 | 8 | 10,903 | 144 | $2.28 |
| `abc` | 3 | 27 | 19 | 12 | 1 | 8 | 12,718 | 154 | $2.34 |

Story:

| Style | Repeat | Surfaced | T | W | M | N | Words read | Words written | Cost |
|---|---|---|---|---|---|---|---|---|---|
| `strict` | 1 | 24 | 38 | 0 | 1 | 1 | 4,826 | 1,321 | $2.18 |
| `strict` | 2 | 28 | 39 | 0 | 0 | 1 | 4,733 | 1,234 | $2.24 |
| `strict` | 3 | 29 | 37 | 0 | 1 | 2 | 4,781 | 1,175 | $2.37 |
| `dictated` | 1 | 39 | 39 | 0 | 0 | 1 | 4,504 | 3,494 | $2.91 |
| `dictated` | 2 | 39 | 39 | 0 | 0 | 1 | 4,751 | 4,619 | $3.01 |
| `dictated` | 3 | 40 | 40 | 0 | 0 | 0 | 4,843 | 4,444 | $3.31 |
| `typed` | 1 | 35 | 39 | 0 | 0 | 1 | 4,421 | 537 | $2.30 |
| `typed` | 2 | 39 | 40 | 0 | 0 | 0 | 4,897 | 618 | $2.45 |

Strict cost is the morning run plus the accuracy pass (about $0.26).

### Means

| Format | Style | Repeats | Surfaced | True | Wrong | Mixed | Nothing | Words read | Words written | Cost | Seconds |
|---|---|---|---|---|---|---|---|---|---|---|---|
| list | `strict` | 3 | 36.0 | 36.0 | 0.0 | 0.0 | 4.0 | 4,831 | 1,906 | $2.09 | 479 |
| list | `dictated` | 3 | 39.7 | 40.0 | 0.0 | 0.0 | 0.0 | 5,002 | 5,138 | $3.13 | 891 |
| list | `typed` | 3 | 38.3 | 39.0 | 0.0 | 0.7 | 0.3 | 4,738 | 885 | $2.18 | 564 |
| list | `abc` | 3 | 26.0 | 20.0 | 12.0 | 1.0 | 7.0 | 12,268 | 150 | $2.40 | 567 |
| story | `strict` | 3 | 27.0 | 38.0 | 0.0 | 0.7 | 1.3 | 4,780 | 1,243 | $2.26 | 605 |
| story | `dictated` | 3 | 39.3 | 39.3 | 0.0 | 0.0 | 0.7 | 4,699 | 4,186 | $3.08 | 913 |
| story | `typed` | 2 | 37.0 | 39.5 | 0.0 | 0.0 | 0.5 | 4,659 | 578 | $2.37 | 695 |

| Format | Style | Product surfaced | Engineering surfaced (of 5) | Engineering true | Follow-up items | of them about something volunteered | Decisions first seen volunteered | Items tagged extra / reason / blur |
|---|---|---|---|---|---|---|---|---|
| list | `strict` | 31.3 | 4.7 | 4.7 | 23.0 | 1.3 | 3.0 | none |
| list | `dictated` | 34.7 | 5.0 | 5.0 | 22.7 | 11.7 | 18.7 | 60 / 30 / 49 |
| list | `typed` | 33.3 | 5.0 | 5.0 | 23.0 | 8.3 | 11.0 | 25 / 11 / 0 |
| list | `abc` | 22.7 | 3.3 | 1.7 | 23.0 | 0.3 | 0.7 | none |
| story | `strict` | 22.0 | 5.0 | 5.0 | 23.0 | 2.3 | 4.3 | none |
| story | `dictated` | 34.3 | 5.0 | 5.0 | 23.0 | 12.0 | 21.7 | 65 / 31 / 48 |
| story | `typed` | 32.0 | 5.0 | 5.0 | 23.0 | 8.0 | 11.5 | 28 / 7 / 0 |

`abc` picks, mean per run: A (the asker's own guess) 130, B 14, C 5, D 0.

By round, mean new decisions (question list): `strict` 24.3, 4.0, 2.0, 3.3, 2.3; `dictated` 28.7,
7.7, 1.0, 2.3, 0.0; `typed` 29.3, 5.3, 0.3, 3.0, 0.3; `abc` 20.7, 2.3, 2.0, 0.7, 0.3.

### What happened

1. **Letter-only replies were the one style that made the record wrong.** `abc` put 12 wrong values
   into the record per run (14, 10, 12) against none for every other style, and stated 20 decisions
   correctly against 36 for `strict`. The client picked the asker's own guess 87% of the time; when
   the true decision was not among the options, "closest" still wrote a wrong value down as agreed.
   Engineering decisions suffered most: 1.7 of 5 true. The client also read two and a half times as
   many words (12,268), because every question carries its options, and wrote 150.
2. **Any reply in words produced no wrong values.** `strict`, `typed` and `dictated` recorded none in
   17 runs; `typed` had a decision stated two ways in 2 of 5 runs. The 1-in-40 mis-heard words in
   `dictated` did no measurable harm. That rate was not measured from the owner.
3. **Volunteering is what moved the count, and how far it moved is partly built in.** `typed` adds an
   unasked decision on 19% of items and `dictated` on 39%; they surfaced 38.3 and 39.7 against 36.0
   on the question list. 11 and 19 decisions per run were first seen as something the client added
   unasked, against 3 under `strict`. Both personas can only add decisions from the list of 40 and
   do so far more often per run than a person would (see the note before the runs), so the size of
   the gain is not evidence about a real client. The direction is: a client who adds things is not
   costing the asker anything it can measure here, and blurred replies (a third of `dictated` items)
   did not lose decisions, because the same decision usually came back on another item.
4. **`typed` got almost all of the gain for a sixth of the words.** 885 words written against 5,138
   for `dictated` and 1,906 for `strict`; 38.3 against 39.7 surfaced, inside noise at three repeats.
   `dictated` cost about $1 more per run than `typed` and took about 60% longer, all of it the client and the
   marker reading longer replies.
5. **On the story, the style changes the marker's count but hardly the record.** By decisions the
   client stated, the story went from 27.0 under `strict` to 39.3 under `dictated` and 37.0 under
   `typed` (2 runs). By the accuracy pass, the strict story record already stated 38.0 of 40
   correctly, because an accepted sentence is a stated value. The real change is from 38.0 to 39.3,
   inside noise. This also places the S1 story inside the range round 9 left open (26 to 38): by
   this reader it is at the top, 38.0 true against 36.0 for the question list on the same repeats.
6. **Askers did build on what was volunteered.** About half of the 23 follow-up items under
   `dictated` (11.7) and a third under `typed` (8.3) were about a decision the client had added
   unasked, against 1.3 under `strict`. Whether those follow-ups found anything is not separable
   here: rounds 2 and 3 added 8.7 new decisions under `dictated`, 5.6 under `typed`, 6.0 under
   `strict`.

### Predictions

| # | Prediction | Result |
|---|---|---|
| 1 | `dictated` at least 3 more than `strict` on the list | Held, weakly: 39.7 against 36.0 (+2, +3, +6 by repeat). Close to built in; see finding 3. |
| 2 | `dictated` gains more on the story than on the list | Held on the count it was stated in (+12.3 against +3.7). Reversed on true values in the record (+1.3 against +4.0). |
| 3 | `abc` at least 4 wrong per run; `abc_other` halves it | First half held (14, 10, 12). Second half untested: `abc_other` not run. |
| 4 | `typed` within 2 of `strict` on the list | Missed, narrowly: 38.3 against 36.0 (+2.3), inside noise at three repeats. |
| 5 | `dictated` has more wrong values than `typed` | Missed: none in either. `typed` had 2 mixed values, `dictated` none. |
| 6 | `dictated` within 2 of `strict` on the list | Missed: +3.7. |
| 7 | `strict` at most 1 wrong per run | Held: 0. |
| 8 | `abc` at least 4 fewer surfaced than `strict`, but true count within 3 | First half held (26.0 against 36.0). Second half missed badly: 20.0 true against 36.0. Accepted guesses were often wrong. |
| 9 | `dictated` writes at least 3 times `strict`'s words; `abc` under a tenth | Missed on the list (2.7 times), held on the story (3.4 times). `abc` held (8%). |
| 10 | At least twice the follow-ups on volunteered decisions under `dictated`; at least 5 decisions per run first seen volunteered | Held: 11.7 against 1.3; 18 to 20 per run. |
| 11 | `typed` wrong values no more than `strict` plus 1 | Held: 0 and 0. |
| 12 | Mis-hearing at most 2 wrong per `dictated` run; `dictated` has more "nothing" than `typed` | First half held (0). Second half missed: 0.0 against 0.3 on the list. Blurring lost nothing. |

Of the commissioning session's five: two held (one of them only on one of two counts), one half
held and half untested, two missed. Of the builder's seven: three held, three half held, one missed.

### Limits

- **`dictated` and `typed` are models of the owner built from measured rates, not the owner.** The
  per-item conversion makes them volunteer far more per run than the measured replies did, and only
  from the list of 40. A real client adds wishes that are on no list, which this bench cannot score.
  The real-human check is prepared and has not been run.
- Three repeats per arm (two for `story` × `typed`), below this bench's rule of five. One product.
- `abc` was run without a free-text escape and with the asker writing the options. `abc_other` was
  not run, so nothing here says how much a short "other" repairs.
- The accuracy pass is a new instrument with one Opus reader and no second reader. It agrees with
  the marker where they overlap (strict question list: 36.0 and 36.0).
- The client and both markers are Opus reading Opus. Wrong values that a person would notice in the
  record, or would have corrected, are not modelled.
- The step 1 profile was coded by hand by one reader, from one project's sessions; the mis-heard
  rate and how the owner replies to statements were not measured.
- `typed` answers every item cleanly, which the owner's typed replies do not (38% left something
  open). The strict follow-up rounds were written in the morning; all compared runs share the same
  stored first-round panel calls.
- No build was made from any of these records.

## A real person, timed (added 2026-12-15, after the results above)

The check with the owner that the limits above call "prepared and not run" was run the same day, in
one sitting. The owner answered 18 items taken from two of the runs above (questions from a
question-list run, sentences from a story run) in four rounds: two typed, two dictated. The session
took wall-clock times with the system clock. The replies themselves are kept privately; only the
counts are here. No model call, no spend.

A "point" is one separate decision or requirement stated in a reply. "Added" means the item did not
ask for it. Points were counted by hand by one reader who knew which round was which.

| Round | Style | Items | Seconds | Words | Points | Added | Points per minute |
|---|---|---|---|---|---|---|---|
| 1 | typed | 4 | 162 | 66 | 8 | 3 | 3.0 |
| 2 | dictated | 4 | 145 | 365 | 13 | 7 | 5.4 |
| 3 | dictated | 5 | 216 | 400 | 12 | 7 | 3.3 |
| 4 | typed | 5 | 326 | 148 | 8 | 5 | 1.5 |

| Style | Items | Minutes | Words | Points | Added | Points per minute |
|---|---|---|---|---|---|---|
| typed | 9 | 8.1 | 214 | 16 | 8 | 2.0 |
| dictated | 9 | 6.0 | 765 | 25 | 14 | 4.2 |

Dictating gave about twice the points per minute of typing (4.2 against 2.0), in about 3.6 times
the words. More than half the points in either style were not asked for (14 of 25 dictated, 8 of 16
typed).

### Three ways the `dictated` persona differed from the person

The persona's replies to the same items were written before the owner's and compared after.

1. **The person answers directly.** The owner answered every question put. The persona blurred 3 of
   its 8 questions, as its measured rate told it to. The rate was counted from replies in working
   sessions, where leaving something open often meant "go on", not from replies to a direct
   question.
2. **The person's additions extend the topic asked.** What the owner added were new requirements on
   the subject of the item: settings per person, invitations, tracking, opt-ins, flexible roles,
   filters. The persona's additions were unrelated decisions from its hidden list of 40. So the
   persona's gain in "surfaced" above is not what a person's additions look like: a person grows
   the scope, the persona leaks the answer key.
3. **The person decides on the spot.** The owner was given the client brief but answered with their
   own product judgment. Of 13 items that touched a decision in the brief, about 10 got an answer
   that differed from it. Accuracy against the brief therefore cannot be scored for the person, and
   a simulated client that "holds 40 settled decisions" is not how this person works.

### Limits of this check

- One person, one sitting, 18 items. The typed and dictated halves hold different items, so the
  per-minute difference mixes style with item.
- The owner normally dictates. The typed replies here were longer than the owner's usual typed
  replies (median 6 words in the private count), most likely because the owner knew it was measured.
- Point counts are one reader's, not blind to style. Seconds are wall clock and include reading the
  items. The brief had been open for a short while before the first round started.
- Nothing was built from these replies, and nothing here says which style gives a better product.

The next experiment (`CHAPTER-2-RUN-11.md`) changes the simulated client to match points 1 to 3.
