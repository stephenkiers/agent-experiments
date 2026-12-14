#!/usr/bin/env python3
"""Two more one-change arms on top of `panelguess` (runs 0072 to 0074, the baseline: 29, 31, 31).

usage: more.py                 runs both arms three times under the spending cap
       more.py only <arm>...
       more.py <arm> <rep>

Both build from the panel's answers with the `panelguess` plan step, and add one thing before it:

  panelnames   the developer also sends the client every name and shape it is about to invent that
               something else would depend on (settings, config keys, added endpoints, response
               fields, the error body), and the client confirms or corrects each. Aimed at decisions
               the client stated in idea and the build made under a different name.
  panelfuture  one more round of at most 8 questions about the next two years: what around the
               service will change and what must then be possible without a rewrite. Aimed at whole
               features nobody raised.

Both prompts were written after reading which decisions every arm still missed, so they are tuned to
this product. A gain here shows the mechanism can work, not that it would on another product."""
import json, sys
import common as c
import answerer, close, stage1

SOURCE = close.PANEL_SOURCE
ARMS = ["panelnames", "panelfuture"]
NAMES, FUTURE = 40, 8

NAMES_ASK = """You are a developer about to build a small service for a client. Below are the client's
request, the HTTP contract, and the questions already put to the client with their answers.

Other people and other programs will depend on the names you choose, so before you build you send
the client every name and shape you are about to invent. One per statement, with the actual name
and form you will use:
- each setting: where it lives (environment or which file), its exact name, the values it takes and
  its default;
- each endpoint you will add that the contract does not list: method, path and who may call it;
- the fields of each response the contract leaves open, and the shape of the body when a request
  is refused.
Do not repeat a name the contract or the client already gave in full. At most {limit} statements.

# REQUEST

{request}

# CONTRACT

{contract}

{transcript}

Reply with only a JSON array of strings."""

FUTURE_ASK = """The client has answered. Here is everything asked and answered so far:

{transcript}

You may ask one more round of questions, at most {limit}, about the next two years only. Think about
what around this service is likely to change: who uses it, what it connects to, who runs it, and
whether the client keeps using it at all. Ask what must be possible then without rebuilding it.
Do not ask again about anything already answered. If you have none, reply [].
Reply with only a JSON array of strings."""


def prepare_names(rows, calls, label):
    rows, files, record = close.prepare_guess(rows, calls, label)
    before = {i for r in rows for i in r["revealed"]}
    value, recs = c.ask_json(NAMES_ASK.format(
        limit=NAMES, request=(c.FACING / "REQUEST.md").read_text(), contract=(c.FACING / "CONTRACT.md").read_text(),
        transcript=stage1.transcript_md(rows)), stage1.ASKER, what=f"{label}-names")
    calls += recs
    names = stage1.strings(value, NAMES)
    earlier = "Earlier in this conversation you were asked and answered:\n\n" + "\n\n".join(
        f"Q: {r['q']}\nA: {r['a']}" for r in rows) + "\n\n"
    value, recs = c.ask_json(earlier + close.REVIEW.replace("their plan as numbered statements", "the names they plan to use, as numbered statements")
                             .replace("The plan:", "The names:") + answerer.numbered(names), answerer.MODEL,
                             answerer.system("strict"), f"{label}-names-review", budget="4")
    calls += recs
    replies = ["Fine."] * len(names)
    for item in value or []:
        if isinstance(item, dict) and isinstance(item.get("n"), int) and 1 <= item["n"] <= len(names):
            replies[item["n"] - 1] = str(item.get("answer", "")) or "Fine."
    new = close.marked(list(zip(names, replies)), 4, len(rows), calls, label + "-names")
    corrected = [r for r in new if r["a"].strip().rstrip(".").lower() != "fine"]
    doc = files["ANSWERS.md"] + "\n# The names a developer sent the client, and what the client said\n\n" + "\n\n".join(
        f"**{i}.** {r['q']}\n\n**Client:** {r['a']}" for i, r in enumerate(new, 1)) + "\n"
    record = dict(record, names=len(names), names_corrected=len(corrected),
                  names_words_to_read=sum(len(s.split()) for s in names),
                  names_revealed_new=sorted({i for r in new for i in r["revealed"]} - before))
    return rows + new, {"ANSWERS.md": doc}, record


def prepare_future(rows, calls, label):
    value, recs = c.ask_json(stage1.base("", FUTURE) + "\n" + FUTURE_ASK.format(
        limit=FUTURE, transcript=stage1.transcript_md(rows)), stage1.ASKER, what=f"{label}-future")
    calls += recs
    questions = stage1.strings(value, FUTURE)
    answers, recs = answerer.answer(questions, [(r["q"], r["a"]) for r in rows], "strict", f"{label}-future-answer")
    calls += recs
    new = close.marked(list(zip(questions, answers)), 2, len(rows), calls, label + "-future")
    had = {i for r in rows for i in r["revealed"]}
    rows2, files, record = close.prepare_guess(rows + new, calls, label)
    return rows2, files, dict(record, future_questions=len(questions),
                              future_revealed_new=sorted({i for r in new for i in r["revealed"]} - had))


EXTRA = {
    "panelnames": {"what": "One change from the `panelguess` builds: the developer also sent the client every name and "
                   "shape it was about to invent, and the client confirmed or corrected each (`extra.json`, `rows.json` round 4).",
                   "prepare": prepare_names, "names_prompt": NAMES_ASK},
    "panelfuture": {"what": "One change from the `panelguess` builds: before the plan, one more round of at most 8 questions "
                    "about the next two years (`extra.json`, `rows.json`).",
                    "prepare": prepare_future, "future_prompt": FUTURE_ASK},
}


def run(arm, rep):
    import stage2
    return stage2.run(arm, rep, SOURCE, extra=EXTRA[arm])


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
    o.say(f"names and future arms started at commit {c.frozen_commit()[:10]}; cap ${c.CAP:.0f}, spent ${c.spent():.2f}")
    try:
        for arm in (sys.argv[2:] if sys.argv[1:2] == ["only"] else ARMS):
            o.many([(f"build {arm} r{r}", 2.0, lambda arm=arm, r=r: run(arm, r)) for r in (1, 2, 3)])
    finally:
        (c.RUNS / "SUMMARY.md").write_text(summary.build(3))
        o.say(f"names and future arms finished; spent ${c.spent():.2f}")
        with c.locked():
            c.sh("git", "add", "--", str(c.RUNS / "SUMMARY.md"), str(o.STATUS))
            c.sh("git", "-c", "user.name=bench", "-c", "user.email=bench@example.invalid", "commit", "-qm",
                 "ch2: names and future arms, summary and status", "--", str(c.RUNS / "SUMMARY.md"), str(o.STATUS))


if __name__ == "__main__":
    sys.exit(main())
