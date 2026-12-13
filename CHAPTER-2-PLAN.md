# Chapter 2 plan: building the right product from incomplete knowledge

**Status: draft, revised once after an outside review (section 11). Nothing in this chapter has been
built or run.**

## The question

An engineer is paid to build the right product, not just working code. At the start of a piece of work
the knowledge is incomplete: the request leaves things out, and some of what matters is only
discovered when someone asks the right question.

> Starting from the same incomplete request, how close does each way of working get to the product
> that was actually wanted, and what does it cost in money and in the person's time?

Chapter 1 could not answer this. Its brief was nearly complete and its answer key held only
decisions any careful engineer asks about, so the plainest process scored 100%.

## The idea in one paragraph

Build the wanted product first and write down every decision in it. That is the **destination**. Give
agents only a short, incomplete **request**. Any question an agent asks goes to an **answerer**: a
model that can see the destination and replies the way a person would, directly and only to what was
asked. Then score each build by how much of the destination it matches. The ways of working differ in
how they find out what they were not told.

## Terms

| Term | Meaning |
|---|---|
| Destination | The wanted product: a vision note, a decision record, a working build and hidden tests. Never shown to an agent under test. |
| Request | The short text an agent starts from. It states the goal and leaves most decisions out. |
| Decision | One specific choice in the destination that can be checked in a build. |
| Answerer | The model that plays the person. It sees the vision note and the decision record. |
| Arm | One way of working, from request to build. |
| Alignment | The share of destination decisions a build matches. |

## 1. The destination

### What it contains

1. **Vision note.** One page: who the product is for, what matters to them and why. This is what
   makes the non-obvious decisions right and not arbitrary.
2. **Decision record.** One row per decision: id, kind, the options that were open, the one chosen,
   the product reason, and how a build is checked for it.
3. **Golden build.** A working implementation of every decision.
4. **Hidden tests.** Run against a build from outside. Every test names the decision it checks, or
   the part of the request it checks. Behaviour that is merely how the golden build happened to do it
   is not tested.
5. **Seeded-bug check.** As in chapter 1: the golden build passes every test every time, and a copy
   with one decision reversed fails that decision's tests and no others.

### Kinds of decision

| Kind | What it is | Why it is in the set |
|---|---|---|
| Fork | Several defensible ways to do it, none the obvious default. | A build can only match by asking or by luck. |
| Against the default | A sensible default exists; the destination differs for a product reason. | A build that never asks gets it wrong with confidence. |
| Structural | A requirement on how the product is put together, such as "the email sender can be swapped" or "the login method can be swapped". | These are product requirements too, and they are invisible in a quick demo. |
| Expert | Only someone looking from one angle (security, privacy, operations, accessibility) would think to raise it. | This is where a panel of different viewpoints should earn its cost, if it does. |
| Default | The obvious choice is the right one. | A control: every arm should get these. If they do not, the builder is the problem, not the knowledge. |

Target: about 30 decisions, at least five of each of the first four kinds. None of them may be
stated in the request or follow from it.

### Decisions found only when the case comes up

In the experimenter's own record of real tickets, almost every answer that went against the agent's
recommendation came when they were shown built work, not at planning. People find out what they want
as it takes shape. To stand for that, each decision is marked **plain** or **case**:

- *plain*: the answerer gives it to any question on that topic.
- *case*: the person has not thought about it until the situation is put to them. The answerer gives
  it only when the question names the situation. A broad question never gets it.

About a quarter of the non-default decisions are *case*. They are the ones a list of up-front
questions is least likely to reach and a builder who hits the situation is most likely to ask about.

### Where the decisions come from

A destination written only by the assistant holds the decisions an assistant thinks of, which an
asking agent will also think of. And a destination whose Expert decisions line up with the panel's
viewpoints is built for the panel to win. Two guards:

- **At least half the non-default decisions come from the experimenter**: things they have been
  surprised by in real work, or wished had been asked, restated for this product.
- **Every decision is tagged with the viewpoint most likely to raise it, or "none".** Results are
  reported separately for decisions inside and outside the panel's viewpoints. A panel that only
  wins inside its own viewpoints has shown less.

### Checking structural decisions

The code does not have to look like the golden build. Every structural decision is given a **seam
the tests can reach**: a stated way to swap the part from outside (for example, a setting that
selects the email sender). A hidden test swaps it and checks the result.

When an agent's question surfaces the structural decision ("should the email sender be swappable?"),
the answer includes how it is swapped. The decision being tested is whether the build allows the
swap, not whether the agent guessed a setting's name.

A structural requirement that cannot be given such a seam is left out of the decision record. (An
earlier draft scored these by giving a fresh agent a follow-up change and counting files edited. It
was cut: a small app is often one file, and the fresh agent adds its own noise and cost.)

### The product

One contrived product, small enough to build in a few sessions, chosen so that it has many real
forks. Requirements for the choice:

- A person can describe it in three sentences and feel they have said enough.
- It has users with different needs, so "who is this for" changes the answers.
- It touches login, messages sent to people, time, and personal data, because those are where
  defaults are most often wrong.
- Python standard library only, served over HTTP, so chapter 1's sandbox and scorer are reused.

Candidate: **a sign-up tool for a community group's events** (places are limited, people join and
drop out, a waiting list, reminders, an organiser). Example decisions it could hold: login by emailed
link, not password; the email sender can be swapped; who may see the list of people attending; what
happens to the waiting list when someone drops out an hour before; which time zone a reminder uses.
The final decision record is written with the vision note and reviewed by the experimenter before
anything is built.

## 2. The request

Three to five sentences, written the way a busy person writes a ticket. It names the product and its
purpose and gives the technical limits needed for scoring (how to start the server, the port, the
data folder). It states none of the decisions.

**Check before use:** a reader given only the request is asked to list what they would build. Any
decision they state unprompted and correctly is either moved to the Default kind or the request is
reworded.

## 3. The answerer

A model (Opus) given the vision note and the decision record, and one question at a time.

### Rules

1. **Answer what was asked, directly, and nothing next to it.** One decision asked about, one
   decision answered, **with its reason** ("emailed link, no passwords; half our members are over
   seventy"). The reason is how a person conveys the vision. A build that infers a second decision
   from it is scored "not asked and matched".
1a. **A broad question gets one decision.** "How should notifications work?" or "who can see what?"
   gets the single decision that matters most to the person, plus "ask me about specifics". A list
   of options gets the choice for that one decision. A yes/no question built on a wrong assumption
   gets the correction for that decision only.
2. **Sound like a person talking**, in a few plain sentences, not like a specification.
3. **If the destination does not settle it, say so:** "I haven't thought about that. Your call." It
   never invents a decision. Each of these is logged; they show where the destination is thin.
4. **Open fishing gets nothing.** "Is there anything else I should know?" gets "Nothing comes to
   mind. Ask me about anything specific." This is the honest version of not knowing what you do not
   know: the person has the answer only once the question is put.
5. **Structure questions are answered only where the destination has a structural decision.**
   Otherwise: "That's up to you."
6. **It never sees a build and never comments on one.**
7. **Within one run it is consistent.** The first answer on a decision is saved and later questions
   on the same decision get the same content.

### Checking the answerer before any run counts

A fixed set of about 40 test questions with the decisions each one is allowed to reveal: direct
questions, questions about a neighbouring decision, broad category questions, option lists, fishing
questions, leading questions with a wrong assumption, and questions the destination does not settle. The answerer must reveal exactly
the allowed decisions on every one, three times running.

### Checking it during runs

Every question and answer is saved with the run. A separate pass marks which decisions each answer
revealed. An answer that reveals a decision the question did not ask about is a **leak**. Leaks are
counted and published per run. A run with any leak is flagged, and its leaked decisions are
reported separately. The experimenter hand-checks a sample of the marks.

### Strict and lenient

How much a broad question gets (rule 1a) could decide the result by itself: a generous answerer
favours one agent's broad questions, a tight one favours many narrow questions. Stage 1 is therefore
run under two answerers: **strict** (rule 1a as written) and **lenient** (a broad question gets up
to three decisions). If the ranking of the arms changes between them, that is reported as the
finding.

### What this gives up

The content of an answer is fixed by the destination. Its wording is not. Chapter 1's owner used
fixed wording; this one cannot, because it must answer questions nobody predicted. The saved
record of every answer is what keeps it open to audit.

## 4. The arms

The same builder (same model, same build instructions) is used in every arm. Only the knowledge it
starts from differs.

| Arm | How it finds out | What the builder starts from |
|---|---|---|
| Floor | It does not. No questions allowed. | The request. |
| One asker | One agent reads the request and asks what it wants. | The request plus all questions and answers. |
| One asker with a checklist | The same, with the five viewpoints listed in its prompt. | The same. |
| Five plain askers | Five copies of the one asker, no viewpoints, working apart. Lists merged, duplicates removed. | The same. |
| Panel | Five agents, each given one viewpoint (product, security and privacy, operations, design for change, the end user), working apart. Lists merged, duplicates removed. | The same. |
| Ask while building | No questions up front. The builder may ask at any point during the build. | The request. |
| Ceiling | Nothing to find out. | The request plus the full decision record. |

"Ask while building" is the plainest way of working that can still reach the *case* decisions. It
has no stage 1; it is measured in stage 2 only, and its questions are counted the same way.

Every up-front asking arm gets one follow-up round after its first answers, and ranks its questions by
importance before asking.

The two middle arms are controls. If the panel beats one asker, they say why: the checklist arm
tests whether the viewpoints need separate agents, and the five plain askers test whether the gain
is only from asking more.

Later, if the stand-in panel shows a difference: the experimenter's real planning command as a
further arm.

The floor and the ceiling are not competitors. They mark the ends of the scale.

## 5. Two stages

### Stage 1: questions only

No building. Each asking arm produces its questions and gets answers. Measured:

- **Decisions surfaced at a fixed number of questions**: each arm's top 10, top 20, and all. This
  is the main measure, because the person's time is the scarce thing.
- Decisions surfaced by kind, and inside or outside the panel's viewpoints.
- Questions that surfaced nothing, and "your call" answers.
- Words the person would have had to read and answer.
- Cost and time.

This stage is cheap (estimated well under a dollar per run). It needs only a vision note and a
decision record, not a build, so it is run on **two destinations** (two different products), under
both answerers, with three repeats. Sonnet askers first; Haiku and Opus askers only if money
allows. A result counts only if it points the same way on both products.

If the panel surfaces no more than one asker, the chapter's main question is answered here and
stage 2 is cut down to the floor, one asker and the ceiling.

### Stage 2: build and score

One product only. For each arm, the builder builds three times from **one fixed stage 1 transcript**
(the run with the middle number of decisions surfaced), so that differences between builds are the
builder's and not the asker's. Arms that stage 1 showed to be the same are not built twice. Stage 2
answers one thing: does knowledge that was surfaced reach the code. Measured per build:

- **Gate:** the server starts and the tests for behaviour stated in the request pass.
- **Alignment:** share of decisions matched, in total and by kind, and placed on the scale
  `(arm - floor) / (ceiling - floor)`. The headline counts only **decisions the floor missed in at
  least one of its three builds**; a decision the floor gets every time by guessing tells nothing.
- **For every decision, one of four outcomes:** asked and matched; asked and missed (lost between
  the answer and the code); not asked and matched (guessed or defaulted); not asked and missed.
- **The person's time:** questions answered.
- Cost, session time, size of the code.

No arm sees test results.

### What is saved for every run

Each run has its own folder in the repository, as in chapter 1, committed when it starts and when it
ends. It holds enough to rework any number in the write-up and to see why a build missed a decision:

- the exact request, prompts, model and settings used, and the commit of the frozen destination;
- every question in the order asked, its rank, the answer given, and which decisions the answer
  revealed, with leaks marked;
- for a build: the code, its full history, and what the builder said it did;
- the result of every hidden test, grouped by decision;
- the four-outcome table, one row per decision;
- cost, session time, turns and questions.

A summary table across runs is rebuilt from these folders by a script, never typed by hand.

## 6. Validity gates

Checked in this order. A failed gate stops the work until it is fixed.

1. Golden build passes every test, three times running; every reversed decision is caught.
2. Answerer passes its test questions.
3. **Ceiling is near the top:** a builder given the decision record matches at least 90% of
   decisions. If not, the decisions are unclear or the tests are wrong.
4. **Floor is well below it:** a builder given only the request matches at most 60% of non-default
   decisions. If not, the destination is too easy to guess and needs harder forks.
5. Default decisions are matched by every arm. If not, the builder is failing, not the knowledge.
6. **The plain asker has room above it:** one Sonnet asker surfaces at most about 65% of non-default
   decisions. If it surfaces more, every arm will sit at the top, as in chapter 1, and the
   destination needs decisions that are harder to think of. Checked before the freeze.

## 7. What is written down before the runs

- The decision record, tests, request and answerer prompt, fixed by a tagged commit.
- A prediction for each arm, with the reasoning.
- The rule for what each result would mean. Draft, applied to non-default decisions surfaced in each
  arm's top 20 questions, per product:
  - **Viewpoints help:** the panel averages at least five more than one asker, on both products,
    and also beats both control arms by at least three.
  - **More asking helps, viewpoints do not:** the panel beats one asker by five or more but is
    within two of either control arm.
  - **No gain:** the panel is within two of one asker.
  - **Inconclusive:** anything else, or the two products or the two answerers disagree. Said as
    such.
  - With three repeats these are indications, not proof. Every result is reported with the number of
    questions it needed.

## 8. Order of work

| Step | What | Gate to pass | Rough cost |
|---|---|---|---|
| 1 | Review this plan with fresh eyes; fix it. | Experimenter agrees. | none |
| 2 | Experimenter lists their own surprises. Write two vision notes, two decision records, two requests. | Experimenter reads and edits both decision records. | none |
| 3 | Build the answerer (strict and lenient) and its test questions. | Validity gate 2. | a few dollars |
| 4 | Plain asker on both products. | Validity gate 6. | about a dollar |
| 5 | Freeze the records. Stage 1: four asking arms, two products, two answerers, three repeats. | none | under $20, estimated |
| 6 | Build the golden build and hidden tests for one product. | Validity gate 1. | none (built by the experimenter's assistant) |
| 7 | Floor and ceiling builds, three each. | Validity gates 3 to 5. | under $10, estimated |
| 8 | Stage 2 on the arms stage 1 leaves standing. | none | about $3 per arm, estimated |

The golden build now comes after stage 1: if stage 1 shows no difference between the asking arms,
most of stage 2 and its cost is not needed.

Costs are estimates from chapter 1's builds (about $1 per milestone-sized build) and will be
replaced by measured figures.

## 9. Known weaknesses

- **The destination is partly written by the same assistant that builds the harness.** Half the
  non-default decisions come from the experimenter and gate 6 checks for room, but the rest of the
  taste is not theirs.
- **Two small products in stage 1, one in stage 2.** A result may not carry to others.
- **The answerer is a model.** It may leak or invent despite the rules; the audit measures this but
  does not remove it.
- **The panel is a stand-in**, simpler than the experimenter's real planning system.
- **A real person sometimes volunteers things** ("oh, and it has to work on phones"). The answerer
  never does. This favours arms that ask more.
- **Few repeats.** Money limits each condition to about three runs.
- **Greenfield.** Real work mostly lands in an existing codebase with conventions; this does not
  test following them.

## 10. Open choices for the experimenter

1. The products: the sign-up tool above plus one other for stage 1, or others.
2. Whether the experimenter supplies their own list of past surprises (about twenty minutes), or the
   assistant draws them from the experimenter's records of past questions for approval.
3. Whether fishing questions get nothing (rule 4), or one decision.
4. ~~Builder model.~~ Settled: Sonnet in every arm; only the askers vary.

## 11. Review record

An outside reviewer read the first draft without the conversation behind it. Changes made from it:

| Finding | Change |
|---|---|
| Expert and Structural decisions line up with the panel's viewpoints. | Half the decisions come from the experimenter; every decision tagged by viewpoint; results split inside and outside the panel's viewpoints. |
| A panel win could be from asking more, not from viewpoints. | Two control arms; same follow-up round for all; ranked questions scored at fixed counts. |
| The decision rule ignored the person's time and had an undefined middle. | Main measure is decisions surfaced in the top 20 questions; an inconclusive result is defined. |
| Nothing checked that the plain asker has room above it. | Validity gate 6. |
| How much a broad question gets was undefined and could decide the result. | Rule 1a; stage 1 run under a strict and a lenient answerer. |
| Answers without reasons withhold the vision. | Answers carry the reason. |
| One product with three repeats shows noise, not generality. | Stage 1 on two products; both must agree. |
| Equal weights count decisions anyone guesses. | Headline counts only decisions the floor missed. |
| The change probe is noisy. | Cut; structural decisions need an outside seam. |
| Stage 2 mixed asking noise with building noise. | Stage 2 builds from one fixed transcript per arm. |
