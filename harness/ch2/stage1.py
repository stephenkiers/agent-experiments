#!/usr/bin/env python3
"""Stage 1: an asking arm puts its questions to the person and gets answers. Nothing is built.

usage: stage1.py <one|checklist|five|panel> <strict|lenient> <rep>

Every arm is held to the same limits on the person's time: FIRST questions in the first round and
FOLLOW in one follow-up round, in the arm's own order of importance. Askers are Sonnet with no tools."""
import json, re, sys
import common as c
import answerer

ASKER = "sonnet"
FIRST, FOLLOW = 40, 15
VIEWPOINTS = {
    "product": "the product: what it should do, for whom, and which way each choice should go",
    "security and privacy": "security and privacy: who can see or do what, and what could be abused",
    "operations": "operations: running it day to day, failures, timing, data, and things going wrong",
    "design for change": "design for change: what is likely to change later and must be easy to change",
    "the end user": "the end user: the members and organisers who will use it, and what would trip them up",
}
VIEWPOINTS = {k: c.reword(v, [("the members and organisers who will use it", c.SPEC.get("end_user", ""))])
              if k == "the end user" else v for k, v in VIEWPOINTS.items()}
ARMS = {"one": "One asker.", "one55": "One asker, told to use every question it is allowed.",
        "checklist": "One asker, with the five viewpoints listed in its prompt.",
        "five": "Five plain askers working apart; lists merged, duplicates removed.",
        "panel": "Five askers working apart, one viewpoint each; lists merged, duplicates removed."}

BASE = """You are a software developer. A client has sent the request below and you will build it.
Before you build, you may put questions to the client. The client is a busy volunteer: they will
answer at most {limit} questions, taken in the order you give them, so put the most important first
and do not spend questions on things you can sensibly decide yourself. Ask each question so that it
can be answered in a sentence or two. One question per item.
{view}
# The request

{request}

# The contract the tests use

{contract}
"""
CHECKLIST = ("\nThink from each of these five viewpoints in turn before you write your list: "
             + "; ".join(VIEWPOINTS.values()) + ".\n")
ONE_VIEW = "\nOthers are covering other angles. You look at this from one viewpoint only: {v}. Ask only what that viewpoint needs.\n"
FIRST_ASK = "Write your questions, most important first, at most {limit}. Reply with only a JSON array of strings."
FOLLOW_ASK = """The client has answered. Here is everything asked and answered so far:

{transcript}

You may ask follow-up questions: at most {limit}, most important first, each new (not already
answered above). If you have none, reply []. Reply with only a JSON array of strings."""
MERGE = """Several developers each wrote questions for the same client about the same request. Merge
their lists into one: where two questions ask the same thing keep one (the clearest wording), drop
nothing that is asked by only one person unless the limit forces it, and order the result by
importance to building the right product. At most {limit} questions.

{lists}

Reply with only a JSON array of objects: [{{"q": "the question", "from": [1, 3]}}, ...] where "from"
lists the developers who asked it."""


def base(view, limit):
    return BASE.format(limit=limit, view=view, request=(c.FACING / "REQUEST.md").read_text(),
                       contract=(c.FACING / "CONTRACT.md").read_text())


USE_ALL = ("\nThe client has set the time aside and wants you to use all {limit} questions. Do not stop "
           "early: keep going past the obvious questions until you have used every one. This replaces the "
           "advice elsewhere in this message about not spending questions.\n")


def views(arm):
    if arm == "one":
        return [""]
    if arm == "one55":
        return [USE_ALL]
    if arm == "checklist":
        return [CHECKLIST]
    if arm == "five":
        return [""] * 5
    return [ONE_VIEW.format(v=v) for v in VIEWPOINTS.values()]


def strings(value, limit):
    out = []
    for v in value or []:
        q = v.get("q") if isinstance(v, dict) else v
        if isinstance(q, str) and q.strip():
            out.append(q.strip())
    return out[:limit]


def round_of(arm, ask_text, limit, calls, label):
    """One round: each asker writes a list; several lists are merged. Returns [{"q", "from"}]."""
    lists = []
    for i, view in enumerate(views(arm), 1):
        value, recs = c.ask_json(base(view.replace("{limit}", str(limit)), limit) + "\n" + ask_text, ASKER, what=f"s1-{arm}-{label}-asker{i}")
        calls += recs
        lists.append(strings(value, limit))
    if len(lists) == 1:
        return [{"q": q, "from": [1]} for q in lists[0]], lists
    if not any(lists):
        return [], lists
    text = "\n\n".join(f"Developer {i}:\n" + "\n".join(f"- {q}" for q in qs) for i, qs in enumerate(lists, 1))
    value, recs = c.ask_json(MERGE.format(limit=limit, lists=text), ASKER, what=f"s1-{arm}-{label}-merge")
    calls += recs
    merged = [{"q": v["q"].strip(), "from": v.get("from", [])} for v in value or []
              if isinstance(v, dict) and isinstance(v.get("q"), str) and v["q"].strip()]
    return merged[:limit], lists


def transcript_md(rows):
    return "# Questions put to the client, and the client's answers\n\n" + "\n\n".join(
        f"**Q{r['rank']}.** {r['q']}\n\n**A.** {r['a']}" for r in rows) + "\n"


NOTHING = re.compile(r"your call|up to you|nothing comes to mind", re.I)


def summarise(rows):
    def surfaced(upto):
        got = []
        for r in rows[:upto]:
            got += [i for i in r["revealed"] if i in c.NON_DEFAULT and i not in got]
        return got
    everything = surfaced(len(rows))
    leaked = sorted({i for r in rows for i in r["leak"]})
    return {"questions": len(rows), "first_round": sum(1 for r in rows if r["round"] == 1),
            "follow_ups": sum(1 for r in rows if r["round"] == 2),
            "surfaced_top10": len(surfaced(10)), "surfaced_top20": len(surfaced(20)),
            "surfaced_all": len(everything), "surfaced_ids": everything,
            "surfaced_top20_ids": surfaced(20),
            "by_kind": {k: sum(1 for i in everything if i[0] == k) for k in "FASECD"},
            "leaked_ids": leaked, "answers_with_a_leak": sum(1 for r in rows if r["leak"]),
            "surfaced_all_without_leaks": len([i for i in everything if any(
                i in r["revealed"] and i not in r["leak"] for r in rows)]),
            "questions_surfacing_nothing": sum(1 for r in rows if not [i for i in r["revealed"] if i in c.NON_DEFAULT]),
            "your_call_answers": sum(1 for r in rows if NOTHING.search(r["a"])),
            "unanswered": sum(1 for r in rows if not r["a"]),
            "words_to_read": sum(len(r["q"].split()) for r in rows),
            "words_answered": sum(len(r["a"].split()) for r in rows)}


def run(arm, mode, rep):
    c.room(1.5)
    folder = c.RunFolder(f"s1-{arm}-{mode}-r{rep}", f"""# Stage 1: {arm} asker arm, {mode} answerer, repeat {rep}

{ARMS[arm]} Questions only; nothing is built. The person answers at most {FIRST} questions and then
{FOLLOW} follow-ups, in the arm's order. `transcript.md` is what a builder would be given;
`rows.json` has every question with its rank, answer, and the decisions the marker says it asked
about and revealed (a decision revealed but not asked about is a leak). `summary.json` has the counts.
""", {"stage": 1, "arm": arm, "answerer": mode, "rep": rep, "asker_model": ASKER,
      "answerer_model": answerer.MODEL, "first": FIRST, "follow": FOLLOW,
      "prompts": {"base": BASE, "use_all": USE_ALL, "checklist": CHECKLIST, "one_view": ONE_VIEW, "first": FIRST_ASK,
                  "follow": FOLLOW_ASK, "merge": MERGE, "answerer_rules": answerer.RULES,
                  "answerer_broad": answerer.BROAD[mode], "marker": answerer.MARKER}})
    calls, rows, raw = [], [], {}
    try:
        for rnd, (text, limit) in enumerate([(FIRST_ASK.format(limit=FIRST), FIRST), (None, FOLLOW)], 1):
            if rnd == 2:
                if not rows:
                    break
                text = FOLLOW_ASK.format(limit=FOLLOW, transcript=transcript_md(rows))
            questions, lists = round_of(arm, text, limit, calls, f"round{rnd}")
            raw[f"round{rnd}"] = lists
            if not questions:
                continue
            earlier = [(r["q"], r["a"]) for r in rows]
            answers, recs = answerer.answer([q["q"] for q in questions], earlier, mode, f"s1-{arm}-answer")
            calls += recs
            marks, recs = answerer.mark(list(zip([q["q"] for q in questions], answers)), f"s1-{arm}-mark")
            calls += recs
            for q, a, m in zip(questions, answers, marks):
                rows.append({"rank": len(rows) + 1, "round": rnd, "q": q["q"], "from": q["from"], "a": a, **m})
        summary = summarise(rows)
        ok = bool(rows) and summary["unanswered"] == 0
    except c.CapReached as e:
        summary, ok = {"stopped": str(e)}, False
    summary.update(arm=arm, answerer=mode, rep=rep, run=folder.name, complete=ok,
                   cost_usd=round(sum(r["cost_usd"] for r in calls), 4),
                   seconds=round(sum(r["wall_seconds"] for r in calls), 1), calls=len(calls))
    folder.write("lists.json", raw)
    folder.write("rows.json", rows)
    folder.write("transcript.md", transcript_md(rows))
    folder.write("calls.json", calls)
    folder.finish(summary)
    return summary


if __name__ == "__main__":
    s = run(sys.argv[1], sys.argv[2], int(sys.argv[3]))
    print(json.dumps({k: v for k, v in s.items() if k != "surfaced_top20_ids"}))
