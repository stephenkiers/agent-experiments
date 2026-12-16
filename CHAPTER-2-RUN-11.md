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
