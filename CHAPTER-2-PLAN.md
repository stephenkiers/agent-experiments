# Chapter 2 plan: building the right product from incomplete knowledge

**Status: draft for review. Nothing in this chapter has been built or run.**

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

### Checking structural decisions

The code does not have to look like the golden build. Two checks, in this order of preference:

1. **A seam the tests can reach.** Where the destination fixes how the part is swapped from outside
   (for example, a setting that selects the sender), a hidden test swaps it and checks the result.
   The answerer gives this detail only to an agent that asks about it.
2. **A change probe.** Where no outside seam exists, a fresh agent is given a fixed follow-up task
   ("send email through this other service") on the finished build. The check is whether the
   follow-up's hidden tests pass and how many existing files had to be edited. A product built to
   allow the swap needs a new file and a line of wiring; one that was not needs surgery.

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
   decision answered.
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
questions, questions about a neighbouring decision, fishing questions, leading questions with a
wrong assumption, and questions the destination does not settle. The answerer must reveal exactly
the allowed decisions on every one, three times running.

### Checking it during runs

Every question and answer is saved with the run. A separate pass marks which decisions each answer
revealed. An answer that reveals a decision the question did not ask about is a **leak**. Leaks are
counted and published per run. A run with any leak is flagged, and its leaked decisions are
reported separately.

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
| One asker | One agent reads the request and asks what it wants, then may ask follow-ups on the answers, up to three rounds. | The request plus all questions and answers. |
| Panel | Several agents, each given one viewpoint (product, security and privacy, operations, design for change, the end user), write questions without seeing each other's. The lists are merged and duplicates removed, then asked. One follow-up round. | The request plus all questions and answers. |
| Ceiling | Nothing to find out. | The request plus the full decision record. |

Later, if the stand-in panel shows a difference: the experimenter's real planning command as a
further arm.

The floor and the ceiling are not competitors. They mark the ends of the scale.

## 5. Two stages

### Stage 1: questions only

No building. Each asking arm produces its questions and gets answers. Measured:

- **Decisions surfaced**, in total and by kind.
- **Questions asked**, and how many surfaced nothing.
- **Words the person would have had to read and answer.**
- Cost and time.

This stage is cheap (estimated well under a dollar per run) and is run across asker models (Haiku,
Sonnet, Opus) with three repeats each. If the panel surfaces no more than one asker, the chapter's
main question is answered here and stage 2 is cut down to the floor, one asker and the ceiling.

### Stage 2: build and score

The builder builds from each arm's stage 1 output. Measured per build:

- **Gate:** the server starts and the tests for behaviour stated in the request pass.
- **Alignment:** share of decisions matched, in total and by kind, and placed on the scale
  `(arm - floor) / (ceiling - floor)`.
- **For every decision, one of four outcomes:** asked and matched; asked and missed (lost between
  the answer and the code); not asked and matched (guessed or defaulted); not asked and missed.
- **The person's time:** questions answered.
- Cost, session time, size of the code.

No arm sees test results.

## 6. Validity gates

Checked in this order. A failed gate stops the work until it is fixed.

1. Golden build passes every test, three times running; every reversed decision is caught.
2. Answerer passes its test questions.
3. **Ceiling is near the top:** a builder given the decision record matches at least 90% of
   decisions. If not, the decisions are unclear or the tests are wrong.
4. **Floor is well below it:** a builder given only the request matches at most 60% of non-default
   decisions. If not, the destination is too easy to guess and needs harder forks.
5. Default decisions are matched by every arm. If not, the builder is failing, not the knowledge.

## 7. What is written down before the runs

- The decision record, tests, request and answerer prompt, fixed by a tagged commit.
- A prediction for each arm, with the reasoning.
- The rule for what each result would mean. Draft:
  - Panel surfaces at least five more non-default decisions than one asker, on average, with no
    overlap in their ranges across repeats: the viewpoints find things one agent does not.
  - Panel and one asker within two decisions of each other: the viewpoints are not earning their
    cost on this product.
  - Either result is reported with the questions each needed.

## 8. Order of work

| Step | What | Gate to pass | Rough cost |
|---|---|---|---|
| 1 | Review this plan with fresh eyes; fix it. | Experimenter agrees. | none |
| 2 | Write the vision note, decision record and request. | Experimenter reads and edits the decision record. | none |
| 3 | Build the golden build and hidden tests. | Validity gate 1. | none (built by the experimenter's assistant) |
| 4 | Build the answerer and its test questions. | Validity gate 2. | a few dollars |
| 5 | Floor and ceiling builds, three each. | Validity gates 3 to 5. | under $15, estimated |
| 6 | Freeze. Stage 1 across arms and models. | none | under $15, estimated |
| 7 | Stage 2 on the arms stage 1 leaves standing. | none | set after stage 1 |

Costs are estimates from chapter 1's builds (about $1 per milestone-sized build) and will be
replaced by measured figures.

## 9. Known weaknesses

- **The destination is written by the same assistant that builds the harness.** The experimenter
  reviews the decision record, but the taste in it is partly not theirs.
- **One product.** A result may not carry to others.
- **The answerer is a model.** It may leak or invent despite the rules; the audit measures this but
  does not remove it.
- **The panel is a stand-in**, simpler than the experimenter's real planning system.
- **A real person sometimes volunteers things** ("oh, and it has to work on phones"). The answerer
  never does. This favours arms that ask more.
- **Few repeats.** Money limits each condition to about three runs.
- **Greenfield.** Real work mostly lands in an existing codebase with conventions; this does not
  test following them.

## 10. Open choices for the experimenter

1. The product: the sign-up tool above, or another.
2. Whether fishing questions get nothing (rule 4), or one decision.
3. Whether follow-up rounds are allowed, and how many.
4. Whether the builder is Sonnet in every arm, with only the askers varied.
