#!/usr/bin/env python3
"""Three more arms on top of `panelguess`, run after a spending reset (see CHAPTER-2-RUN-2.md).

usage: combo.py                 runs every arm three times under the spending cap
       combo.py only <arm>...
       combo.py <arm> <rep>

  panelboth   the two steps tested apart before, together: the round of at most 8 questions about
              the next two years (`panelfuture`), then the plan step, then the names step
              (`panelnames`). Do the two gains add up?
  panelcases  after the plan step the developer sends the client worked examples: one situation
              each, with made-up people and numbers and exactly what the service then does. The
              client confirms or corrects each. The builder gets them as CASES.md, to read.
  paneltests  the same step and the same CASES.md, and one change more: the builder must write
              every case as an automated test first and build until all of them pass.

`panelcases` against `panelguess` shows what the examples add as information. `paneltests` against
`panelcases` shows what making them executable adds. No arm sees a hidden check or its result."""
import json, sys
import common as c
import answerer, close, more, stage1

SOURCE = close.PANEL_SOURCE
ARMS = ["panelboth", "panelcases", "paneltests"]
CASES = 40

CASES_ASK = """You are a developer about to build a small service for a client. Below are the client's
request, the HTTP contract, and everything already asked of the client and answered.

Before you build, you send the client worked examples of what the service will do, so they can
correct any that are wrong. Each example is one specific situation with made-up people, dates and
numbers, followed by exactly what the service then does: what the person sees or gets back, what is
stored, what mail goes to whom and what it says. One situation per example, two to four plain
sentences, in the client's words. Spend them where you are least sure: the awkward situations, two
rules meeting, things going wrong, and the first day of running it. Do not spend one on a situation
the client has already settled in full. At most {limit} examples, the ones the client is most likely
to correct first.

# REQUEST

{request}

# CONTRACT

{contract}

{transcript}

Reply with only a JSON array of strings."""

CASES_KNOW = ("CASES.md holds worked examples of what the service must do, each one confirmed or corrected "
              "by the client; where the client corrected one, the correction is what counts. ")
TESTS_KNOW = CASES_KNOW + ("Before you write the service, write every example in CASES.md as an automated test "
                           "under tests/, runnable with `python3 -m unittest discover tests`, each test named for "
                           "its example. Then build until every test passes, and run them before you finish. ")


def prepare_both(rows, calls, label):
    value, recs = c.ask_json(stage1.base("", more.FUTURE) + "\n" + more.FUTURE_ASK.format(
        limit=more.FUTURE, transcript=stage1.transcript_md(rows)), stage1.ASKER, what=f"{label}-future")
    calls += recs
    questions = stage1.strings(value, more.FUTURE)
    answers, recs = answerer.answer(questions, [(r["q"], r["a"]) for r in rows], "strict", f"{label}-future-answer")
    calls += recs
    new = close.marked(list(zip(questions, answers)), 2, len(rows), calls, label + "-future")
    had = {i for r in rows for i in r["revealed"]}
    rows2, files, record = more.prepare_names(rows + new, calls, label)
    return rows2, files, dict(record, future_questions=len(questions),
                              future_revealed_new=sorted({i for r in new for i in r["revealed"]} - had))


def prepare_cases(rows, calls, label):
    rows, files, record = close.prepare_guess(rows, calls, label)
    before = {i for r in rows for i in r["revealed"]}
    # the transcript here includes the plan and the client's corrections to it
    value, recs = c.ask_json(CASES_ASK.format(
        limit=CASES, request=(c.FACING / "REQUEST.md").read_text(), contract=(c.FACING / "CONTRACT.md").read_text(),
        transcript=files["ANSWERS.md"]), stage1.ASKER, what=f"{label}-cases")
    calls += recs
    cases = stage1.strings(value, CASES)
    earlier = "Earlier in this conversation you were asked and answered:\n\n" + "\n\n".join(
        f"Q: {r['q']}\nA: {r['a']}" for r in rows) + "\n\n"
    review = close.REVIEW.replace("their plan as numbered statements", "worked examples of what the service will do, numbered")
    review = review.replace("The plan:", "The examples:")
    assert review.count("examples") == 2
    value, recs = c.ask_json(earlier + review + answerer.numbered(cases), answerer.MODEL,
                             answerer.system("strict"), f"{label}-cases-review", budget="4")
    calls += recs
    replies = ["Fine."] * len(cases)
    for item in value or []:
        if isinstance(item, dict) and isinstance(item.get("n"), int) and 1 <= item["n"] <= len(cases):
            replies[item["n"] - 1] = str(item.get("answer", "")) or "Fine."
    new = close.marked(list(zip(cases, replies)), 4, len(rows), calls, label + "-cases")
    corrected = [r for r in new if r["a"].strip().rstrip(".").lower() != "fine"]
    doc = "# Worked examples a developer sent the client, and what the client said\n\n" + "\n\n".join(
        f"**Example {i}.** {r['q']}\n\n**Client:** {r['a']}" for i, r in enumerate(new, 1)) + "\n"
    record = dict(record, cases=len(cases), cases_corrected=len(corrected),
                  cases_words_to_read=sum(len(s.split()) for s in cases),
                  cases_revealed_new=sorted({i for r in new for i in r["revealed"]} - before))
    return rows + new, {"ANSWERS.md": files["ANSWERS.md"], "CASES.md": doc}, record


EXTRA = {
    "panelboth": {"what": "Two changes from the `panelguess` builds, each tested alone before: one more round of at most 8 "
                  "questions about the next two years, and the developer sent the client every name it was about to "
                  "invent (`extra.json`, `rows.json`).",
                  "prepare": prepare_both, "future_prompt": more.FUTURE_ASK, "names_prompt": more.NAMES_ASK},
    "panelcases": {"what": "One change from the `panelguess` builds: the developer also sent the client worked examples "
                   "and the client confirmed or corrected each; the builder got them as CASES.md (`extra.json`, `rows.json` round 4).",
                   "prepare": prepare_cases, "know": CASES_KNOW, "cases_prompt": CASES_ASK},
    "paneltests": {"what": "One change from the `panelcases` builds: the builder was told to write every worked example as "
                   "an automated test first and build until all pass (`extra.json`, `rows.json` round 4).",
                   "prepare": prepare_cases, "know": TESTS_KNOW, "cases_prompt": CASES_ASK},
}


def run(arm, rep, source=None):
    import stage2
    return stage2.run(arm, rep, source or SOURCE, extra=EXTRA[arm])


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
    o.say(f"combined, cases and tests arms started at commit {c.frozen_commit()[:10]}; new ledger, cap ${c.CAP:.0f}, spent ${c.spent():.2f}")
    try:
        arms = sys.argv[2:] if sys.argv[1:2] == ["only"] else ARMS
        o.many([(f"build {arm} r{r}", 3.0, lambda arm=arm, r=r: run(arm, r)) for arm in arms for r in (1, 2, 3)])
    finally:
        (c.RUNS / "SUMMARY.md").write_text(summary.build(3))
        o.say(f"combined, cases and tests arms finished; spent ${c.spent():.2f}")
        with c.locked():
            c.sh("git", "add", "--", str(c.RUNS / "SUMMARY.md"), str(o.STATUS))
            c.sh("git", "-c", "user.name=bench", "-c", "user.email=bench@example.invalid", "commit", "-qm",
                 "ch2: combined, cases and tests arms, summary and status", "--", str(c.RUNS / "SUMMARY.md"), str(o.STATUS))


if __name__ == "__main__":
    sys.exit(main())
