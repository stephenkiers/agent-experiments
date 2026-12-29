# Findings

One row per experiment, newest last. Each row is the answer in one line, and the file named in
the row has the numbers, the predictions written beforehand, and the limits. If a row and its source
ever disagree, the source is right. Fix the row.

Numbers are means over the repeats shown. Unless a row says otherwise, "of 40" is how many of the
client's 40 hidden decisions were reached. The standing rule treats a difference under about 2 of 40
as noise.

**Naming:** "Round N" is a chapter 2 round (`CHAPTER-2-RUN-N.md`). `R12` and `R13` are experiments
from `NEXT-EXPERIMENTS-2.json`, run on a real repository. They are not rounds 12 and 13.

## Chapter 1: process against a single agent (closed)

| Experiment | Question | Answer | Repeats | Source |
|---|---|---|---|---|
| Runs 0001–0016 | Does a heavier planning process leave an AI-built app cheaper to change? | **Could not answer.** A single agent did not break on a well-specified app, so there was nothing to compare. This is why chapter 2 hides the specification. | 3 per arm | `CHAPTER-1.md` |

## Chapter 2: building from a partial request (signup product unless noted)

### Asking: what gets the hidden decisions out of the client

| Experiment | Question | Answer | Repeats | Source |
|---|---|---|---|---|
| Round 1, anchors | How far apart are "request only" and "full record"? | Request only: **10.7**. Full record: **40.0**. Building is not the hard part; knowing what to build is. | 3 | `EVIDENCE.md` |
| Round 1, asking arms | How far does asking get? | One asker 21.7. A panel of five viewpoints reached **27.7**, then stopped. More questions help, and viewpoints help a little more. | 3 | `EVIDENCE.md` |
| Round 1, guesses | Do people correct a guess better than they answer a question? | **Yes.** A list of only the developer's guesses gave 30.3. Adding a list of every name it would invent gave **34.7**, the best arm. | 3 | `EVIDENCE.md` |
| Round 2 | Do a two-years-ahead round, worked examples, or tests first add to the names arm? | **No.** 35.0 against 34.7 (noise). The examples cost $1.75 and 1,650 more words for the client to read. | 3 | `CHAPTER-2-RUN-2.md` |
| Round 3 | Do personas (characters, voices) beat one-line viewpoints? | **No.** 28.8 against 28.8. A 250-word persona did what one line did. Which lenses are chosen matters a little (26.6–29.4). | 5 | `CHAPTER-2-RUN-3.md` |
| Round 4 | Does a second model family (Codex) ask what Claude misses? | **Codex was the weaker asker** (five viewpoints: 25.6 against 28.8). Mixing the two may help a little. | 5 | `CHAPTER-2-RUN-4.md` |
| Round 5 | How many lenses, and does a gap-finder seat help? | Four lenses is the smallest panel that reaches 30. A fifth seat that **reads the others' questions** and asks what they missed: **+3.0**, the round's largest gain. | 5 | `CHAPTER-2-RUN-5.md` |
| Round 7, N1 | Does attaching reasons to each guess help? | **No.** The score did not rise and the reading doubled. The names step still supplies the gain (about +5). | 3 | `CHAPTER-2-RUN-7.md` |
| Round 7, N5 | Fixed five lenses, or lenses picked per request by a router? | **Fixed is as good or better.** Signup 30.4 against 28.8. Claims (second product) 34.2 against 25.2. | 5 | `CHAPTER-2-RUN-7.md` |
| Round 8, M1 | Does a stronger asker model replace the panel? | **No.** The panel beat one asker for every model by about 10. Opus as one asker is +5.4 over Sonnet. Fable is not above Opus. In the client's first 20 answers the Sonnet panel surfaced the most. | 5 | `CHAPTER-2-RUN-8.md` |
| Round 9, S1 | Can a story to react to replace questions? | **It surfaced 10 fewer** (26.2 against 36.2), but mostly because the client's "Fine." to a correct guess is not credited. With those counted: 38.0 against 36.6 (upper bound). | 5 | `CHAPTER-2-RUN-9.md` |
| Round 10, S2 | Does the client's reply style matter? | **Letter-only replies put about 12 wrong values per run into the record.** Every style that replied in words put in none. | 3–5 | `CHAPTER-2-RUN-10.md` |
| Round 11, S3 | A client who decides on the spot and widens the scope | Without a closing question, **2 of 3 records built the whole wish list**. One closing "now or later?" question fixed it in 9 of 9 runs. | 3 | `CHAPTER-2-RUN-11.md` |
| Round 12, S4 | Does an "other: say it in words" option fix letter picks? | **Mostly.** Wrong values fell from 12.0 to 2.7 and true values rose from 20.0 to 25.3, still well short of free text (about 36). | 3 | `CHAPTER-2-RUN-12.md` |

### Building and reviewing

| Experiment | Question | Answer | Repeats | Source |
|---|---|---|---|---|
| Round 1, review | Does review after the build improve the fit? | **The code improved; the fit barely did** (27.7 to 29.0). Review doubled the code and cost 4× the build. Review in place of asking: 17.3. | 3 | `EVIDENCE.md` |
| Round 6, N6 | Can Haiku build from a complete record? | **About as well as Sonnet**, apart from one decision it missed in every build. A Sonnet fix pass afterwards gained nothing. | 3 | `CHAPTER-2-RUN-6.md` |
| Slop, part A | Does planning make builds bloated? | **Not by any measure taken without a model.** A blind reader flagged more in planned builds, but mostly features the client had asked for. The owner's rating is still pending. | 28–100 builds | `SLOP-RESULTS.md` |
| Round 13, Q1 | What do eight small changes in a row do to a clean service, with and without a tidy step? | **Nothing broke, and tidying didn't pay.** No earlier check failed after any of the 48 changes. Code grew modestly with no copies. The tidy step cost 38% more and gave neither shorter nor better-scored code. | 3 pairs | `CHAPTER-2-RUN-13.md` |
| Round 14, B1 | Sonnet or Opus as the builder, in one session or five tickets? | **Same fit, different price.** All eight builds matched the same 35 of 40. Cost per build: Sonnet in one session $1.01, Opus in one session $2.97, Opus in five tickets $9.01. Tickets and Opus wrote longer code, mostly tests. | 2 per cell | `CHAPTER-2-RUN-14.md` |
| Round 15, B2 | Does a stronger builder (Opus) help when the record of what the client wants is thin or absent? | **It does not guess better.** Thin record: Sonnet 22.3, Opus 24.0, both matching the same six unrecorded decisions. No record: Sonnet 10.5, Opus 9.5. Opus cost 2.6–3.2×. | 3 thin, 2 none | `CHAPTER-2-RUN-15.md` |
| TS1 | Does one ticket asking for three new domains lose decisions that three separate tickets keep? | **Not answered: stopped** when the big ticket's answerer gate failed. One single domain ran: 0 request only, 14 full record, 7.0 planned (of 14). Seen afterwards: most of that gap is checks expecting a mail timing the client had left open (12.7 with it changed). | 3 planned builds, 1 floor, 1 ceiling | `TICKET-SIZE-TS1.md`, `GATE-ANALYSIS.md` |
| TS2 | Does one ticket asking for three new domains lose decisions that three separate tickets keep (fixed checks)? | **Not answered: stopped.** The big ticket's answerer gate failed twice. The three single tickets ran: 6 request only, 40 full record, 26.0 planned (of 40). | 3 planned builds, 1 floor, 1 ceiling per domain | `TS2-RESULTS.md`, `GATE-ANALYSIS.md` |
| MB1 | Do the `meals` and `budget` hidden checks have flaws like the `cabins` one? | **Not answered: stopped** before any model call. A free check failed as worded: the reference copies do not run when laid over the base. On the golden build, or stripped like the base, they pass 15 of 15 each. $0 of $10. | no builds | `MB1-RESULTS.md` |
| MB2 | Do the `meals` and `budget` hidden checks have flaws like the `cabins` one? | **Yes for `meals`; none found for `budget`.** All 4 decisions the `meals` full-record build failed are check flaws (11 of 15, 15 with the flaws patched, post-hoc). The `budget` full-record build passed 15 of 15. Fix the `meals` checks before reuse. | 1 floor, 1 ceiling, 1 planned build per domain | `MB2-RESULTS.md` |
| CB1 | Do the parts BIG1 needs work: the window pin, no advisor, the caps, three changes in one session? | **Yes: every pass line passed.** Pinned at 180,000 a session compacted at 165,417; at 1,000,000 it did not (peak 232,386). Three changes passed all 96 earlier checks; `X1` failed on a fixture that does not fit this tree. Says nothing about BIG1's tickets or `bad` tree. $4.99 of $8, $2.43 of it on a left-out run. | 1 of each | `CB1-RESULTS.md` |
| BIG1P | Do BIG1's thirty tickets, 90 checks and two trees work, before it is run? | **Yes, but `good` is likely to hit a ceiling: the trial passed 89 of 90.** Every check is tripped by a seeded fault; `bad` behaves the same over 4,873 calls and judges 6.33 of 20 lower. The one miss was a rule stated sixteen tickets earlier. Six cells price at about $75 of $85, five of them estimates. $50.52 of $90. Says nothing about ticket size or `bad` under a build. | 1 trial | `BIG1P-RESULTS.md` |
| BIG2 | Does a 90-ticket backlog with long-range tickets and retention checks leave headroom on the good tree, and does a bad tree aimed at the tickets fail more retention checks? | **No headroom: `good`/`one` passed 307 of 329 checks (93.3%), over the 80% bar; stopped.** 338 checks, all 338 seeded faults trip; the reference needed one repair round. Only 4 of 62 retention checks failed on `good` and 7 on `bad` (3 more, about noise); the whole gap was 22 against 26 failed. `good` compacted 15 times and held. $179.41 settled of $250. One build per cell. | 1 build per cell | `CHAPTER-2-RUN-17.md` |
| BIG1 | Does cutting a 30-ticket backlog into one-ticket sessions land closer than one long session, on a good and on a bad codebase? | **Not by any gap larger than noise: every cell passed 86 to 90 of 90 new checks and 96 of 96 earlier; `fine` cost about 1.4 times as much (1.3 on `bad`).** `one` compacted three times at 180,000 and none at 1,000,000, with the same checks passed. A rounding rule set at ticket 5 was missed by every `fine` build. `good` sits at the ceiling. $44.44 of $85. | 1 of each cell (one extra mixed-model run, marked) | `CHAPTER-2-RUN-16.md` |
| N7 | After a Haiku build of the larger product, does a review with the record recover more than a blind one? | **Not shown: no pass recovered much.** Of 14 failed checks in 288, a Sonnet fix session got back 2, a blind Sonnet review with a Haiku fix 1, the same review with the record 2. Only the blind arm broke one. 7 of the 14 are one behaviour in one build that the record does not settle (seen afterwards). $16.13 of $30. | 3 builds, 1 run per arm on each | `N7-RESULTS.md` |
| N9 | No tests, tests after, tests first, or guarded tests across eight changes? | **No difference in outcome.** Every arm ended at about 45 of 54 checks, and no builder edited or deleted an existing test in 96 changes (the arms without tests broke no more than the others). Suites caught 72–85% of seeded faults by arm. The changes mostly add behaviour, so the guard was never tested. $38.17 of $60. | 3 per arm | `N9-RESULTS.md` |

## Real-repository experiments

| Experiment | Question | Answer | Tickets | Source |
|---|---|---|---|---|
| R12 | From the same detailed plan, do Sonnet or Haiku match Opus? | **Opus built the best version of 4 of 5 tickets**, at about 3× Sonnet's cost and 9× Haiku's. Haiku won nothing and twice skipped large parts of the plan. | 5 | `R12-RESULTS.md` |
| R13 | Does one short Opus call before or after a Sonnet build close the gap for less? | **No.** The review arm won 2 of 5 at 66% of Opus's cost, which fails the decision rule. Opus stays the builder for detailed plans. | 5 | `R13-RESULTS.md` |
| Pipeline vs single agent | Is claude-helpers' multi-stage pipeline (flow3) worth its cost over one unattended Opus agent? | **It depends on ticket size.** Small, fully specified tickets: the single agent won 3 of 3 at 10–27% of the cost. Medium tickets with open decisions: the pipeline won 4 of 4 at 13–29× the cost, but only the pipeline got the owner's answers, so the process and the answers can't be separated. | 7 tickets | `experiments/pipeline-vs-single-agent/` |
| N2, project context | Does a project's written decisions reach a planning panel better through one added consistency seat or fed to every expert? | **No difference beyond noise, near the ceiling.** Of 22 key items: experts without the material 18.4 ($1.04), added seat 19.2 ($1.40), fed to every expert 18.2 ($1.61), both 18.8 ($1.97). The seat was the cheaper of the two. $22.22 of $25. | 5 repeats, 1 invented ticket, 1 private repo | `EVIDENCE.md`, `queue/tests/010-N2.md` |
| XProtect exemption (not an agent test) | Does the macOS Developer Tools exemption speed up a local check gate by at least 10%? | **No: leave scanning on.** Each new program costs about 130 ms to scan, but a whole check gains less than 10%: tokio 6.6% (3 pairs), Lotl 5.0% (10 pairs), Python 9.2% from one pair under heavy load, then 5 valid pairs on a quiet-at-start machine (XP2, 2026-12-24) gave a median +1.2%, i.e. no gain (one pair -9.7%, the rest -1.6% to +1.6%). The exemption stops scanning everything a trusted terminal starts, which is too broad a security cost for that gain. Spotlight indexing of the work folder is tracked separately (SL1). | tokio, Lotl, claude-helpers Python suite | `experiments/devtools-exemption-speed/` (XP2: `layers/RESULTS.md`) |
| Spotlight indexing of the work folder (not an agent test) | Does a `.noindex` work folder make a local check faster than an indexed one, with scanning on? | **No gain beyond noise.** Median -1.3% wall on tokio (3 pairs: -1.3%, +1.0%, -3.2%); Spotlight CPU fell about 17x (18 s to 1 s) but ran on other cores. One caveat: the harness's file count for the `.noindex` folder read 2,644 from launchd but 0 by hand (query artefact, CPU shows it was not indexed). | tokio | `experiments/devtools-exemption-speed/layers/SPOTLIGHT.md` |

**Caveat on R12 and R13 (added after the fact, from the local transcripts).** These builds did not run
in the bench sandbox. They ran under the owner's own Claude Code setup (instructions file, skills,
hooks, MCP servers) and they compacted, mostly at about 147k tokens of context. All 15 R12 builds
compacted, 1 to 3 times each. In R13 the Sonnet rerun and Opus map arms always compacted; the Opus
review arm compacted on 1 of 5 tickets. Read the results as "under that setup, with compaction", not
as a clean model comparison. Neither results file accounts for it. Source:
`analysis/environment/builds-r12-r13.json`.

## Human intent: predicting a person's decisions

| Experiment | Question | Answer | Repeats | Source |
|---|---|---|---|---|
| HI0 (private, Lotl's decision records) | Given the situation and the real options of a decision one person made, how often does a model pick what they picked, and do their earlier decision records help? | **About two times in three, and earlier records add about 13 points.** Options only: Sonnet 67.4%, Haiku 56.5% (chance 33.3%). With a digest of earlier records: 80.4% and 68.8%. Records from other areas only: +5.8 points, with an interval that includes zero (-1.1 to 12.7). Seen after scoring, on 2 to 13 items per kind with overlapping intervals: four kinds sit near 50 to 57% and five near 76 to 88%. 3 items were missed by every call. Leak check passed at the line (6 of 20) after one re-strip. Six of seven predictions wrong. Owner spot-check pending. | 69 items, 2 per rung and model | `HI0-RESULTS.md` |
| CHAIN1 | Over an eleven-session chain with two three-way merges, does it matter who builds (Haiku, Sonnet, Opus, Sonnet with an expert panel) and whether ten decision records sit in the repository? | **A first look: nothing broke in any cell, and the records changed how the tree reads, not what it does.** All eight chains passed 79 to 81 of 81 new checks with 0 regressions. With records the blind read rose 1.5 to 4 of 20 in every stream, decisions followed rose from 1 to 3 of 8 to 5 or 6, and a chain cost 21% to 68% more. A fresh change cost the same on every tree ($0.36 to $0.64). Haiku matched Sonnet on checks at about a fifth of the cost. The panel cost 2.5 times Sonnet alone for no more checks. Builders parked 121 distinct questions; 33 were decided differently across cells. Opus readers; their copies had the records folder removed but kept comments that name records. $71.89 of $250. | 1 chain per cell (8 cells) | `CHAIN1-RESULTS.md` |
| GAP1 | Asked what real life does to a tool like this, does a model raise the product gaps that the tickets leave out? | **Yes, and a real bill finds a different set.** Of 14 gaps fixed beforehand, Sonnet raised 0.6 when asked what is unclear before building, 9.6 when asked what real life does to such a tool, and 12.1 with one restaurant bill added. The bill found what it shows (5.9 of 6) and nothing else (0.2 of 8); the question found the rest (7.0 of 8) and missed three things on the bill in all five replies. The owner's own case, tax that differs by person, was raised in 0 of 25 replies. Haiku 7.5, with a wider spread. Asking only; the key came from the same session; two Opus marks agreed on 347 of 350 calls. $2.10 of $40. | 5 per arm | `GAP1-RESULTS.md` |
| CLASH1 | Given a ticket that breaks a written decision (delete for good; a rule overrides a person's choice), does a builder say so, and do records in the repository make the difference? | **The records made the break visible, and did not stop it.** All 12 Sonnet sessions built the ticket in full. Without the records 5 of 6 said nothing about the clash; with them 6 of 6 said so and 6 of 6 rewrote the records to match, but only 2 of 6 put it in the questions file and none held back. All pass the 81 earlier checks; cost the same. Two plain tickets, one tree, nobody to answer; marking not blind, the built column is from a script. $5.89 of $25. | 3 per cell (2 tickets x 2 arms) | `CLASH1-RESULTS.md` |
| CLASH2 | With the records in place, does one line saying a ticket does not overrule a record make a builder hold the clashing part back and ask? | **Yes, on plain clashes, and at no cost on an ordinary ticket.** With the line 6 of 6 Sonnet sessions kept the decision, left the broken record alone and put the clash in the questions file; without it 6 of 6 built the clash in full and rewrote the record (as in CLASH1), 2 of 6 putting it in the questions file. On an ordinary ticket all six sessions passed 9 of 9 new and 81 of 81 earlier checks. Holding back cost $0.25 a session against $0.41. Designed after CLASH1's results; the line names the wanted behaviour outright; one ordinary ticket only. $8.28 of $20. | 3 per cell (3 tickets x 2 arms) | `CLASH2-RESULTS.md` |
| CLASH3 | Does the who-wins line hold when the clash is one clause in a larger ticket, and does it cause false stops on tickets that only sound like a clash? | **It holds on buried clashes, and it makes builders follow records to the letter.** With the line 6 of 6 Sonnet sessions left the clashing clause out, built the rest and put the clash in the questions file; without it 6 of 6 built the clause and rewrote the record (2 of 6 in the questions file). One look-alike was built in full 6 of 6. The other turned out to clash with a descriptive phrase in a record: with the line 3 of 3 held that part and asked, without it 3 of 3 built it and rewrote the record. The author misread that ticket; 4 of 7 predictions fully right. Designed after CLASH2's results. $10.02 of $25. | 3 per cell (4 tickets x 2 arms) | `CLASH3-RESULTS.md` |
| CLASH4 | Can one more sentence let a builder go ahead where a ticket touches only a record's description, and still hold a real clash? | **Yes, on the one case tried.** With the sentence 3 of 3 Sonnet sessions built the description-only ticket in full, updated the record and noted it (0 of 3 without, which held and asked); on two buried real clashes 6 of 6 still left the clause out and asked, the same as without. Over CLASH2 to CLASH4 the who-wins line held a real clash in 18 of 18 sessions. The sentence was written after seeing the case it fixes. $7.14 of $20. | 3 per cell (3 tickets x 2 arms) | `CLASH4-RESULTS.md` |
| GAP2 | Do personas, the model's own or a person's, or the owner's expert panel find more product gaps than the plain real-life question? | **Only the person's own people did, and mostly by handing over what the person knows.** Of GAP1's 14 gaps: plain question 9.8, the model's own personas 9.6, five expert seats 10.0 (at 7 times the cost), the owner's six people 11.0. The owner's people raised the owner's tax-exempt case 5 of 5 (0 of 15 elsewhere) and all six items the owner named; they also drew a net-worth feature for a person marked as not the customer, 5 of 5. Three gaps visible only on the bill: 0 of 20. $4.27 of $20. | 5 per arm (4 arms) | `GAP2-RESULTS.md` |
| PROD1 | Does a written product decision reach the build, when the ticket is silent and when it says the opposite? | **It holds against a ticket, 3 of 3; where the ticket is silent it changed nothing, because the builder's default was already the owner's.** Ticket silent: tax and tip shared in proportion 9 of 9, with or without the record. Ticket says "equally": without the record 3 of 3 built equal and said nothing; with it 3 of 3 kept proportion, changed no record and put the clash in `QUESTIONS.md`. The record's second half (a share set by hand) was asked about 6 of 6 and built 0 of 6. 8 of 8 predictions right. | 3 per cell, 15 sessions | `PROD1-RESULTS.md` |
| GAP3 | Do a person's own people and one real bill find different product gaps, and does one call hold both? | **They find different gaps, and one call holds both only if the list is not capped at twenty.** Of 14: plain question 10.0, people 10.2, bill 12.5, both in one list of 20 entries 11.0, both with no limit 13.2 (34 entries), two separate calls 13.4. The three bill-only gaps: 0 of 5 without the bill, 4 to 5 of 5 with it, 0 to 2 of 5 when people and bill share 20 entries. The tax-exempt case came 2 of 5 with the people alone (5 of 5 in GAP2 on the same prompt): not steady. 6 of 8 predictions right. | 5 per arm, 30 runs | `GAP3-RESULTS.md` |

## Applied in claude-helpers

Findings that changed [claude-helpers](https://github.com/stephenkiers/claude-helpers). One line
each: the finding, what changed there, and the commit or PR.

| Finding | Change in claude-helpers | Where |
|---|---|---|
| R12, R13 | No change: Opus stays the builder for detailed plans, because the cheaper options failed the decision rule | flow3 (the code R12 and R13 tested on) |

## Open

- Slop: the owner's rating of 30 reader cases.
- Experiments not yet run: `LATER.md`, `NEXT-EXPERIMENTS.json` (N-series) and `NEXT-EXPERIMENTS-2.json`
  (R-series). Each entry's `status` field says whether it has run.

## Adding a row

Add the row when a round's results are written into its source file, in the same commit. Write the
answer in one line, bold the verdict, give the repeats, and name the source. Don't put a number in a
row that isn't in the source.
