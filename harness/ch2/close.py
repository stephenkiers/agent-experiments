#!/usr/bin/env python3
"""Closing the gap: four changes, each made alone to the same baseline, to see which moves a build
towards what was wanted.

usage: close.py            runs every arm three times under the spending cap
       close.py <arm> <rep>

Baseline: the `one` builds (runs 0036 to 0038), built from the middle one-asker transcript. Every arm
here builds from that same transcript and changes one thing:

  std     STANDARDS.md is added: one page on how the client wants any software built. It was written
          by a model that read only the owner's public tooling repository, never this experiment.
  draft   before building, a developer writes the plan as numbered statements, including what it
          decided for itself; the client marks each one fine or corrects it.
  follow  one more round of at most 15 questions, each following an earlier answer forward to a
          situation it creates.
  verify  after building, the builder goes through the answers one by one and fixes what the build
          does not do. No new information.

The client is the strict answerer. The marker marks the new exchanges as it marks questions."""
import json, sys
import common as c
import answerer, stage1, stage2

SOURCE = "0005-s1-one-strict-r3"
ARMS = ["std", "draft", "follow", "verify"]
STATEMENTS = 60
FOLLOW = 15

DRAFT = """You are a developer about to build a small service for a client. Below are the client's
request, the HTTP contract, and the questions already put to the client with their answers.

Before you build, you send the client your plan so they can correct it. Write the plan as numbered
plain statements of what the service will do, one rule per statement, in the client's words rather
than a developer's. Cover what the client told you, and above all every choice you are making
yourself that the client has not stated: what happens in the awkward cases, what people see, what
mail is sent, what is refused and how, how it is set up and run. At most {limit} statements, the
ones the client is most likely to want to correct first.

# REQUEST

{request}

# CONTRACT

{contract}

{transcript}

Reply with only a JSON array of strings."""

REVIEW = """The developer has now sent you their plan as numbered statements. Read each one as the client.

- If the statement matches what you want, or the note and the record do not settle it, reply exactly "Fine."
- If it goes against a decision in your record, correct it: say what you want instead, for that
  decision only, in one to three plain sentences, with the name from the names table if it has one.
- A statement that names a situation counts as that situation being put to you, so a "case" decision
  about it may be given. A general statement does not open a case decision.
- Never add anything the statement is not about. Each reply is judged by its own statement alone.

The plan:

"""

FOLLOW_ASK = """The client has answered. Here is everything asked and answered so far:

{transcript}

You may ask one more round of questions, at most {limit}. Each one must follow an answer above
forward: take a rule the client has given, find a situation that rule creates and does not settle
(what happens next, what happens when two of the rules meet, what happens when it goes wrong), and
ask what should happen then. No new topics and no new features. If you have none, reply [].
Reply with only a JSON array of strings."""

VERIFY = ("Before you finish, check your build against the client. Go through ANSWERS.md one answer at a "
          "time. For each, find the place in the code that does what the client said and confirm it does "
          "exactly that, including any name the client gave; where it does not, fix it. " + stage2.DONE)

STD_KNOW = "STANDARDS.md is how the client wants any software built for them, whatever it is for; follow it. "


def marked(pairs, round_no, start, calls, label):
    marks, recs = answerer.mark(pairs, f"{label}-mark")
    calls += recs
    return [{"rank": start + i, "round": round_no, "q": q, "from": [1], "a": a, **m}
            for i, ((q, a), m) in enumerate(zip(pairs, marks), 1)]


def prepare_draft(rows, calls, label):
    text = DRAFT.format(limit=STATEMENTS, request=(c.FACING / "REQUEST.md").read_text(),
                        contract=(c.FACING / "CONTRACT.md").read_text(), transcript=stage1.transcript_md(rows))
    value, recs = c.ask_json(text, stage1.ASKER, what=f"{label}-draft")
    calls += recs
    plan = stage1.strings(value, STATEMENTS)
    earlier = "Earlier in this conversation you were asked and answered:\n\n" + "\n\n".join(
        f"Q: {r['q']}\nA: {r['a']}" for r in rows) + "\n\n"
    value, recs = c.ask_json(earlier + REVIEW + answerer.numbered(plan), answerer.MODEL,
                             answerer.system("strict"), f"{label}-review", budget="4")
    calls += recs
    replies = ["Fine."] * len(plan)
    for item in value or []:
        if isinstance(item, dict) and isinstance(item.get("n"), int) and 1 <= item["n"] <= len(plan):
            replies[item["n"] - 1] = str(item.get("answer", "")) or "Fine."
    new = marked(list(zip(plan, replies)), 3, len(rows), calls, label)
    corrected = [r for r in new if r["a"].strip().rstrip(".").lower() != "fine"]
    doc = stage1.transcript_md(rows) + "\n# The plan a developer sent the client, and what the client said\n\n" + "\n\n".join(
        f"**{i}.** {r['q']}\n\n**Client:** {r['a']}" for i, r in enumerate(new, 1)) + "\n"
    return rows + new, {"ANSWERS.md": doc}, {
        "statements": len(plan), "corrected": len(corrected), "words_to_read": sum(len(s.split()) for s in plan),
        "revealed_new": sorted({i for r in new for i in r["revealed"]} - {i for r in rows for i in r["revealed"]})}


def prepare_follow(rows, calls, label):
    value, recs = c.ask_json(stage1.base("", FOLLOW) + "\n" + FOLLOW_ASK.format(
        limit=FOLLOW, transcript=stage1.transcript_md(rows)), stage1.ASKER, what=f"{label}-follow")
    calls += recs
    questions = stage1.strings(value, FOLLOW)
    answers, recs = answerer.answer(questions, [(r["q"], r["a"]) for r in rows], "strict", f"{label}-answer")
    calls += recs
    new = marked(list(zip(questions, answers)), 3, len(rows), calls, label)
    return rows + new, {"ANSWERS.md": stage1.transcript_md(rows + new)}, {
        "questions": len(questions), "words_to_read": sum(len(q.split()) for q in questions),
        "surfaced_nothing": sum(1 for r in new if not [i for i in r["revealed"] if i in c.NON_DEFAULT]),
        "revealed_new": sorted({i for r in new for i in r["revealed"]} - {i for r in rows for i in r["revealed"]})}


def prepare_std(rows, calls, label):
    return rows, {"STANDARDS.md": (c.FACING.parent / "STANDARDS.md").read_text()}, {"standards": "agent-facing/ch2/STANDARDS.md"}


EXTRA = {
    "std": {"what": "One change from the `one` builds: STANDARDS.md, a page on how the client wants any software built.",
            "prepare": prepare_std, "know": STD_KNOW},
    "draft": {"what": "One change from the `one` builds: a developer first sent the client a plan as numbered statements and the client corrected it (`extra.json`, `rows.json` round 3).",
              "prepare": prepare_draft, "draft_prompt": DRAFT, "review_prompt": REVIEW},
    "follow": {"what": "One change from the `one` builds: one more round of questions that follow earlier answers forward (`extra.json`, `rows.json` round 3).",
               "prepare": prepare_follow, "follow_prompt": FOLLOW_ASK},
    "verify": {"what": "One change from the `one` builds: after building, the builder checked its build against the answers one by one. No new information.",
               "after": VERIFY},
}


# The draft-plan step added to the panel's answers instead of one asker's: do the two gains stack?
PANEL_SOURCE = "0013-s1-panel-strict-r2"
EXTRA["paneldraft"] = dict(EXTRA["draft"], what="One change from the `panel` builds: a developer first sent "
                           "the client a plan as numbered statements and the client corrected it "
                           "(`extra.json`, `rows.json`).")
SOURCES = {"paneldraft": PANEL_SOURCE}


def run(arm, rep):
    return stage2.run(arm, rep, SOURCES.get(arm, SOURCE), extra=EXTRA[arm])


def main():
    import os, subprocess
    import overnight as o
    import summary
    if len(sys.argv) == 3 and sys.argv[1] != "only":
        s = run(sys.argv[1], int(sys.argv[2]))
        print(json.dumps({k: v for k, v in s.items() if k not in ("sessions", "matched_ids", "asked_ids")}))
        return
    subprocess.Popen(["caffeinate", "-i", "-s", "-w", str(os.getpid())])
    if o.STATUS.exists():
        o.notes += [ln[2:] for ln in o.STATUS.read_text().splitlines() if ln.startswith("- ")]
    o.say(f"closing-the-gap arms started at commit {c.frozen_commit()[:10]}; cap ${c.CAP:.0f}, spent ${c.spent():.2f}")
    est = {"std": 1.5, "draft": 2.5, "follow": 2.0, "verify": 2.5, "paneldraft": 2.5}
    try:
        for arm in (sys.argv[2:] if sys.argv[1:2] == ["only"] else ARMS):
            o.many([(f"build {arm} r{r}", est[arm], lambda arm=arm, r=r: run(arm, r)) for r in (1, 2, 3)])
    finally:
        (c.RUNS / "SUMMARY.md").write_text(summary.build(3))
        o.say(f"closing-the-gap arms finished; spent ${c.spent():.2f}")
        with c.locked():
            c.sh("git", "add", "--", str(c.RUNS / "SUMMARY.md"), str(o.STATUS))
            c.sh("git", "-c", "user.name=bench", "-c", "user.email=bench@example.invalid", "commit", "-qm",
                 "ch2: closing-the-gap arms, summary and status", "--", str(c.RUNS / "SUMMARY.md"), str(o.STATUS))


if __name__ == "__main__":
    sys.exit(main())
