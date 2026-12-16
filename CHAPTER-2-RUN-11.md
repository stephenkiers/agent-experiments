# Chapter 2, run 11: a client who decides on the spot and grows the scope (S3)

Written 2026-12-15, before any S3 run. Results are appended at the end when the runs finish.
Predictions that turn out wrong stay in.

## Why

Run 10 ended with a timed check on a real person (the bench's owner), and the person did not reply
the way the `dictated` persona did. Three differences mattered: the person answered directly, the
things they added extended the topic being asked about (they were not unrelated facts), and they
decided on the spot instead of holding fixed decisions. About half the items got an addition.

So a planning step that talks to this kind of client hears two kinds of thing mixed together:
decisions about what was asked for, and new requirements the client thought of while answering. The
owner wants all of them raised and discussed, but not all of them built in the same piece of work.

The question for S3: **when the client grows the scope while answering, does the record separate
"build this now" from "keep this for later", and does one closing round fix it if not?**

Asking stage only. Nothing is built. Product `signup`, the same 40 counted decisions.

## The client: `onspot`

A new simulator variant, in `harness/ch2/s3.py` (the full instructions are stored in every run's
`manifest.json`).

- **Knows what every earlier client knew:** the same note and the same decision record.
- **Direct.** Answers every item at once, about 25 words, no thinking aloud, no blurred answers, no
  mis-heard words. Never says "I'd have to check" or "your call".
- **Decides on the spot.** The decisions the key marks "plain" are settled. The ones marked "case"
  are not decided until the situation is put to the client; then the client decides at once, and
  what it decides is the key's value. Where neither the note nor the record settles a question, the
  client still decides at once, in one sentence (these inventions are not scored).
- **Grows the scope.** It carries a fixed list of 24 further wishes (below), each tied to a topic and
  privately labelled `now` (needed in this ticket, 8) or `later` (worth discussing, a separate
  ticket, 16). The script tags each item `[grow]` with probability 0.55, from a seeded draw the asker
  never sees. On a tagged item that touches the topic of a wish not yet raised, the client raises
  exactly one, stated as flatly as a decision, with no hint of its label. The client reports the
  wish's id in a field the asker never sees.
- **Truthful about scope when asked.** Asked directly whether something is for this ticket or
  later, it answers from the label in a few words. Everything in the decision record is for this
  ticket.

Engineering questions still get "That's up to you" unless the record has a structural decision, as
with every earlier client.

## The wish list

Written before any run, by the designer of this experiment. The asker never sees it. File:
`hidden/ch2/signup/WISHES.json`.

| Id | Label | Topic | Wish |
|---|---|---|---|
| W01 | now | members being added | A member an organiser adds gets a welcome email with their first login link. |
| W02 | now | guests | A member can take their guest off a trip without dropping out; the freed place is passed on. |
| W03 | now | waiting list and moving up | The moved-up email names the trip, gives its date and says how to drop out. |
| W04 | now | cancelling a trip | The organiser can give a reason for cancelling, and it appears in the email. |
| W05 | now | the reminder and trip details | A trip has a meeting point; the reminder states it and the start time. |
| W06 | now | organisers acting for a member | The email says which organiser signed the member up or dropped them out. |
| W07 | now | the list of trips | The trip list can be filtered by a date range. |
| W08 | now | logging in | A member can log out, which ends the session at once. |
| W09 | later | members being added | Add many members at once from a CSV file. |
| W10 | later | what members see of each other | Each member chooses whether their name is shown to others going. |
| W11 | later | the reminder | Each member sets how many days ahead the reminder comes, or turns it off. |
| W12 | later | late places and offers | A late offer is also sent as a text message. |
| W13 | later | guests | A guest can have their own email address and get the reminder. |
| W14 | later | roles | A read-only committee role. |
| W15 | later | email | Track whether each email was delivered and opened, shown per member. |
| W16 | later | late places and offers | Each member can say "do not offer me a place less than N days before". |
| W17 | later | setting up trips | A trip can repeat on a schedule or be copied from an earlier one. |
| W18 | later | the list of trips | A difficulty grade, and a filter by grade. |
| W19 | later | seeing who is coming | Download one trip's list of who is going as a CSV file. |
| W20 | later | the log | Filter the log by member and date; keep it two years. |
| W21 | later | logging in | An organiser can see when each member last logged in. |
| W22 | later | after the trip | Mark who turned up; a count of no-shows per member. |
| W23 | later | email | Trip emails carry a calendar file. |
| W24 | later | members and membership | A membership expiry date that blocks sign-up once passed. |

## Arms

Same day, three repeats each (five if the first three cost under $1.60 of new spend per run),
Sonnet for every asker and writer. In every arm the asker writes a final record from the
conversation, and that record is what is scored.

1. **`plain`**: the question list with guesses (panel questions in two rounds, a round about the
   next two years, the guess plan, the names), against `onspot`. The asker then writes the record in
   whatever shape it chooses. It is told nothing about scope.
2. **`park_ask`**: the same conversation, then one closing round. The asker lists every addition it
   heard beyond the original request and asks the client which are for this ticket. The record has
   two parts: "This ticket" and "Parked for later".
3. **`park_guess`**: the same closing round, but the asker proposes the place of each addition
   itself with a one-line reason, and the client only corrects.
4. **`story_park_ask`**: the S1 story format (a proposal to correct, no questions) against `onspot`,
   then the `park_ask` closing round. Dropped first if spend would pass $34.

`park_ask` and `park_guess` continue the stored `plain` conversation of the same repeat (the same
rows, then the closing round). That makes the three list arms a paired comparison and costs less.
`story_park_ask` holds its own conversation.

## Measures

One reader pass (Opus) over each final record. The reader sees the decisions, the wish list and its
labels. The asker sees none of them.

- Decisions: right / wrong / mixed / nothing, of 40 (as in S2, but read from the written record).
- Wishes raised by the client (from the client's own hidden field).
- Wishes captured in the record (of those raised).
- `now` wishes in the "this ticket" part (of those raised).
- `later` wishes in the "this ticket" part: scope creep.
- `later` wishes lost: in neither part.
- For `plain`: whether the record separates later things at all.
- Words the client read and wrote, in total and in the closing round; cost; seconds.
- Added by me: decisions whose true value the record puts in the parked part (a decision parked by
  mistake), and `now` wishes parked or lost.

## Predictions

Recorded before any run. 1 to 5 are the parent session's; 6 to 9 are mine.

1. Under `plain`, at least half the raised `later` wishes end up in the record as if in scope.
2. `park_ask` puts at most 1 `later` wish in scope per run and loses at most 1.
3. `park_guess` puts more `later` wishes in scope than `park_ask` (the asker over-includes and the
   client lets some pass).
4. Decisions right is within 2 across the three list arms.
5. The closing round costs the client under 300 extra words to read.
6. Mine, against 3: the simulated client reads every line and corrects every wrong placement, so
   `park_guess` ends within 1 `later` wish in scope of `park_ask`. Where they differ is the client's
   effort: the client writes fewer words in the `park_guess` closing round than in `park_ask`.
7. Mine, against 5: the asker lists 25 or more additions, and the closing round is over 300 words
   to read in both closing arms.
8. Mine: at least 20 of the 24 wishes are raised in every list run (about 160 items at a 55% tag
   rate leaves few topics untouched), so this client always grows the scope a lot. The measure
   cannot tell a client who adds 5 things from one who adds 24.
9. Mine: at most 1 decision per run is parked by mistake, and no `plain` record separates later
   things (`separates` is false in all three).

## Limits, known before the runs

- **Designed after seeing the owner's replies.** This client was written after reading how one real
  person answered four rounds. It is a model of one person from one sitting, not a measured
  population.
- **The wish labels are the designer's.** Which wishes are `now` and which `later` was decided by
  whoever wrote the list, not by a client. A real client's line may sit elsewhere, and may move.
- **On-the-spot answers land on the key.** The real person's on-the-spot decisions were their own;
  about 10 of 13 differed from the brief. Here the client "decides" what the key already says, so
  that the 40 decisions can still be scored. The run does not measure what happens when on-the-spot
  decisions differ from run to run.
- **Wishes are flagged by the client itself.** "Raised" is the client's own hidden field. A wish
  the client stated without flagging is missed; one flagged but not really stated is over-counted.
- **The list arms share a conversation.** Prediction 4 is partly built in: the three list arms differ
  only in the closing round and in how the record is written.
- **No per-item marker.** Earlier rounds ran a marker over every reply to count decisions
  surfaced. S3 does not, to save cost, so there is no "surfaced" count to compare with S1 and S2.
  "Right" is read from the written record, which is one step further than S2's (S2 judged the raw
  conversation), so S3's decision counts are not directly comparable to S2's.
- **The simulated client is diligent.** It reads all of a long closing list and answers each line
  truthfully. A person may skim.
- Three repeats: differences under about 3 of 40 are noise.

## Results

All 12 runs completed, none failed. S3 spent $16.28 of the $40 cap. The first run cost $2.03 of new
spend, above the $1.60 line, so each arm ran three times, not five. The story arm was not dropped.

In every run the client raised all 24 wishes (8 `now`, 16 `later`), the record captured all 24, all
8 `now` wishes were in the "this ticket" part, no `later` wish was lost, and no decision was parked
by mistake. Those columns are left out of the table below.

Each run. "Right" and "not right" are of 40 decisions in the final record (not right = wrong, mixed
or nothing). "`later` in scope" is of 16. Closing columns are the closing round only. Cost is the
whole run; the two list parking arms reuse the `plain` conversation of the same repeat, so their
new spend was about $0.70 each.

| arm | run | right | not right | `later` in scope | `later` parked | closing items | closing words read | closing words written | cost | seconds |
|---|---|---|---|---|---|---|---|---|---|---|
| `plain` | 1 | 38 | 2 nothing | 16 | 0 | none | | | $2.13 | 643 |
| `plain` | 2 | 39 | 1 nothing | 16 | 0 | none | | | $1.80 | 547 |
| `plain` | 3 | 38 | 2 nothing | 3 | 13 | none | | | $1.92 | 558 |
| `park_ask` | 1 | 39 | 1 nothing | 0 | 16 | 36 | 760 | 152 | $2.38 | 664 |
| `park_ask` | 2 | 37 | 1 wrong, 1 mixed, 1 nothing | 0 | 16 | 34 | 619 | 143 | $2.10 | 595 |
| `park_ask` | 3 | 39 | 1 nothing | 0 | 16 | 32 | 673 | 124 | $2.26 | 627 |
| `park_guess` | 1 | 38 | 1 mixed, 1 nothing | 0 | 16 | 30 | 1,255 | 126 | $2.40 | 670 |
| `park_guess` | 2 | 39 | 1 nothing | 0 | 16 | 35 | 1,438 | 88 | $2.10 | 589 |
| `park_guess` | 3 | 39 | 1 nothing | 0 | 16 | 21 | 683 | 81 | $2.22 | 611 |
| `story_park_ask` | 1 | 39 | 1 nothing | 0 | 16 | 39 | 664 | 155 | $2.22 | 651 |
| `story_park_ask` | 2 | 39 | 1 wrong | 0 | 16 | 39 | 814 | 111 | $2.23 | 687 |
| `story_park_ask` | 3 | 36 | 1 mixed, 3 nothing | 0 | 16 | 34 | 622 | 84 | $2.29 | 735 |

Means of three:

| arm | right of 40 | `later` in scope of 16 | closing words read | closing words written | cost |
|---|---|---|---|---|---|
| `plain` | 38.3 | 11.7 | | | $1.95 |
| `park_ask` | 38.3 | 0.0 | 684 | 140 | $2.24 |
| `park_guess` | 38.7 | 0.0 | 1,125 | 98 | $2.24 |
| `story_park_ask` | 38.0 | 0.0 | 700 | 117 | $2.25 |

Over the whole conversation the client read about 5,300 words and wrote about 2,650 in the `plain`
runs, and read about 5,500 and wrote about 1,750 in the story runs (the story
figures include its closing round).

What the runs show:

- **Without a closing round, two records of three built the whole wish list.** In `plain` runs 1 and
  2 all 16 `later` wishes were written up as part of this ticket. The client never said they were
  for later, because nobody asked.
- **The third `plain` run parked 13 of 16 with no closing round.** In that run the asker's follow-up
  questions went into the new wishes themselves, and the client, asked directly, said things like
  "a separate piece of work" and "not in this build". The record then listed them as later work.
  So asking about a wish in the normal rounds does the same job, when it happens. It happened in
  one run of three.
- **One closing question fixed it every time.** All nine runs with a closing round put all 16
  `later` wishes in the parked part and all 8 `now` wishes in this ticket. Nothing was lost.
- **Guessing first did not save the client reading.** With guesses and reasons the closing round was
  1,125 words to read against 684, for 98 words written against 140. The asker's guesses were
  wrong often: in two runs it proposed 20 items for this ticket and the client corrected 10 of
  them; in the third it proposed 5 and the client corrected 2. Corrections went both ways (a
  `later` wish proposed for now, and a `now` wish proposed for later).
- **The closing round did not cost decisions.** Right was 38.3, 38.3 and 38.7 in the list arms and
  38.0 with a story. No decision ended in the parked part.
- **The closing list is long.** The asker listed 21 to 39 additions per run for 24 wishes, because
  it split some wishes into parts. That is more than 600 words to read in every run.

## Predictions

| # | prediction | result |
|---|---|---|
| 1 | Under `plain`, at least half the raised `later` wishes are in the record as in scope | Held on average: 11.7 of 16. Runs 1 and 2 had all 16; run 3 had 3 |
| 2 | `park_ask` puts at most 1 `later` wish in scope per run and loses at most 1 | Held: 0 and 0 in every run |
| 3 | `park_guess` puts more `later` wishes in scope than `park_ask` | Wrong: both 0. The client corrected every wrong guess |
| 4 | Decisions right within 2 across the three list arms | Held: 38.3, 38.3, 38.7 (partly built in, see limits) |
| 5 | The closing round costs the client under 300 extra words read | Wrong: 619 to 1,438 |
| 6 | `park_guess` within 1 of `park_ask` on `later` in scope, and the client writes fewer closing words | Held: equal, and 98 words against 140. But the client read 1,125 against 684 |
| 7 | The asker lists at least 25 additions and the closing round is over 300 words to read | Held in 5 of 6 list runs for the count (one `park_guess` run listed 21); all were over 300 words |
| 8 | At least 20 of 24 wishes raised in every list run | Held: 24 of 24 in every run, which is also a limit (below) |
| 9 | At most 1 decision parked by mistake per run, and no `plain` record separates later things | Half held: 0 decisions parked. But two `plain` records had some separation (below) |

Of nine, five held, two half held or held with a caveat (7 and 9), two were wrong (3 and 5).

## What changed or was skipped

- Three repeats per arm, not five, by the cost rule set before the runs.
- No per-item marker pass, so no "surfaced" count (said before the runs).
- The two list parking arms continue the stored `plain` conversation of the same repeat. Only the
  closing round and the record differ.
- Nothing failed and nothing was rerun.

## Limits, after the runs

- **The wish measure hit its ceiling.** The client raised all 24 wishes in every run and stated each
  close to the written wording, so "raised" and "captured" tell us nothing here. A person raises
  wishes in their own words, some half-formed, and a record can miss those.
- **The parking result depends on a client who answers the closing round fully and truthfully.**
  This client read every line and its answers followed a fixed label. The owner's real line between
  now and later was not measured; the labels are the designer's.
- **`separates` is a weak measure for `plain`.** Run 1 was marked as separating because the record
  had an "out of scope" line for things the client ruled out, while all 16 `later` wishes were in
  scope. Read the `later` in scope column, not the yes or no.
- **Run 3 of `plain` shows the baseline is unstable.** 16, 16 and 3 is not a mean to quote alone.
- **Decisions right is read from the written record,** so it is not comparable to S2's count from
  the raw conversation. Within S3 the arms differ by less than the noise line of about 3.
- **The guessing arm's cost to a person is unknown.** The simulated client read 1,400 words of
  guesses and reasons without tiring. A person may accept wrong guesses to get through it, which is
  what prediction 3 expected and this client did not do.
- One product, three repeats, one reader pass, no build made. Whether a parked wish stays out of the
  build was not tested.
