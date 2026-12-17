#!/usr/bin/env python3
"""Stage 1: an asking arm puts its questions to the person and gets answers. Nothing is built.

usage: stage1.py <arm> <strict|lenient> <rep>   (arms: the keys of ARMS)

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
VIEWPOINTS = {k: c.reword(v, [("the members and organisers who will use it", c.SPEC.get("end_user"))])
              if k == "the end user" else v for k, v in VIEWPOINTS.items()}
ARMS = {"one": "One asker.", "one55": "One asker, told to use every question it is allowed.",
        "checklist": "One asker, with the five viewpoints listed in its prompt.",
        "five": "Five plain askers working apart; lists merged, duplicates removed.",
        "panel": "Five askers working apart, one viewpoint each; lists merged, duplicates removed.",
        "panelchar": "As `panel`, but each viewpoint is given to an invented character with a name and a voice.",
        "panelpicked": "Five askers, each one of the author's hand-picked reviewer personas (see `personas/`).",
        "panelbest": "Five askers, each a reviewer persona chosen as the closest fit to the five viewpoints.",
        "panelworst": "Five askers, each a reviewer persona chosen as a poor fit for this request.",
        "critic": "One asker drafts; five plain askers are told a careless coworker wrote the draft and "
                  "must find what it missed; all six lists merged. Follow-ups as `five`.",
        "second": "As `critic`, but the five are told neutrally that another developer wrote the draft "
                  "and are asked to add what is missing."}
ARMS.update({
    "two": "Two plain askers working apart, both Claude Sonnet; lists merged.",
    "twox": "Two plain askers working apart, both Codex; lists merged.",
    "mix": "Two plain askers working apart, one Claude Sonnet and one Codex; lists merged.",
    "panelx": "As `panel`, with Codex as all five askers.",
    "secondx": "As `second`, but the five who add to the Sonnet draft are Codex."})
ARMS.update({
    "lens2": "As `panel` with only the first two viewpoints (product; security and privacy).",
    "lens3": "As `panel` with only the first three viewpoints (adds operations).",
    "lens7": "As `panel` with two more viewpoints (see EXTRA_VIEWPOINTS), seven askers.",
    "gapseat": "Four viewpoints ask apart (all but the end user); their lists are merged; a fifth asker sees the "
               "merged list and writes only what is missing; all five lists merged. Follow-ups: the four plus one plain asker.",
    "gapseat_odd": "As `gapseat`, and the fifth asker is also told to come at it from an unusual angle.",
    "futurelens": "As `panel`, with `design for change` replaced by a two-years-ahead viewpoint.",
    "futurelens_plus": "As `panel`, with the two-years-ahead viewpoint added as a sixth asker."})
EXTRA_VIEWPOINTS = {
    "running and support": "the people who run and support it: what organisers and helpers need to see, fix and undo",
    "unusual cases": "unusual cases: boundary, conflicting and out-of-order situations, and what should happen in each",
}
FUTURE = "the next two years: what must still be possible in two years without rebuilding it"
GAP = """Other developers have already written the questions below for this client, each from their own
viewpoint. Add the questions that are missing from the list. Do not repeat theirs.{odd}

# The other developers' questions

{draft}

Write the missing questions, most important first, at most {limit}. Reply with only a JSON array of strings."""
GAP_ODD = ("\nCome at it from an unusual angle: for example what it depends on outside itself, running it "
           "over time, and data leaving the system.")
MODELS = {"two": [ASKER] * 2, "twox": ["codex"] * 2, "mix": [ASKER, "codex"], "panelx": ["codex"] * 5,
          "secondx": ["codex"] * 5}  # asker i of the arm; arms not listed use ASKER throughout. Merging is always ASKER.


def model_of(arm, i):
    return MODELS[arm][i - 1] if arm in MODELS else ASKER


PERSONA_DIR = c.ROOT / "harness" / "ch2" / "personas"
PERSONA_SETS = {
    "panelpicked": ["uncle-bob", "contrarian-carl", "danielle-designer", "tara-typesafe", "know-it-all-nigel"],
    "panelbest": ["business-beth", "security-sage", "fragile-feynman", "eric-evans", "danielle-designer"],
    "panelworst": ["frontend-fred", "data-scientist-dana", "code-rot-cody", "dependency-skeptic", "consistency-checker"],
}
PERSONA_VIEW = ("\nOthers are covering other angles. You are the reviewer described below. Stay in that "
                "character and ask only what that reviewer would need to know from the client.\n\n{p}\n")
CHARACTERS = {
    "product": "Priya Raman, a product manager for fifteen years. Warm, direct, impatient with vagueness. "
               "She has watched teams build the wrong thing beautifully and now cannot rest until she "
               "knows who it is for and which way each choice should fall. She asks 'and then what happens "
               "for them?' until the answer is concrete.",
    "security and privacy": "Viktor Hale, a security engineer who used to break into systems for a living. Dry, "
               "suspicious, polite. He assumes every form will be abused and every list will leak, and he "
               "reads each sentence of a request asking who else could do this and who else could see it.",
    "operations": "Marge Oduya, who has carried the pager for twenty years. Tired, practical, darkly funny. "
               "She thinks about the night it breaks: the job that ran twice, the email that never went, "
               "the clock that changed, the data nobody can get back. She wants to know what happens then.",
    "design for change": "Tomas Lindqvist, an architect who has rewritten too many systems. Calm, patient, "
               "long-sighted. He listens for the things the client says today that will be different next "
               "year, and wants those to be cheap to change and everything else left simple.",
    "the end user": "June Abara, a support lead who spends her days with confused, ordinary users. Kind and "
               "blunt. She walks through every step as the least technical person who will touch it, and "
               "notices each place they would get stuck, be surprised, or feel foolish.",
}
CHAR_VIEW = ("\nOthers are covering other angles. You look at this from one viewpoint only: {v}. Ask only "
             "what that viewpoint needs.\n\nYou take this viewpoint as the person described below. Stay in "
             "that character.\n\n{p}\n")
ADD = {
    "critic": """A coworker of yours has already written the questions below for this client. Their work is
often careless and you have been asked to find their mistakes: the things they failed to ask, the
assumptions they made without noticing, the questions a careful developer would have asked and they
did not. Do not repeat their questions. Write the questions they missed.

# Your coworker's questions

{draft}

Write the questions they missed, most important first, at most {limit}. Reply with only a JSON array of strings.""",
    "second": """Another developer has already written the questions below for this client. Add the questions
that are missing from the list. Do not repeat theirs.

# The other developer's questions

{draft}

Write the missing questions, most important first, at most {limit}. Reply with only a JSON array of strings.""",
}
ADD["secondx"] = ADD["second"]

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
    notes, base_contract = c.planner_context()
    request = c.request_text()
    contract = (c.FACING / "CONTRACT.md").read_text()
    if notes or base_contract:   # a condition product extends a running service: show the planner that service
        request += "\n\n# The service as it already runs\n\n" + notes
        contract += "\n\n# The contract the running service already keeps\n\n" + base_contract
    return BASE.format(limit=limit, view=view, request=request, contract=contract)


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
    if arm in ("two", "twox", "mix"):
        return [""] * 2
    if arm in ("five", "critic", "second", "secondx"):
        return [""] * 5
    v = list(VIEWPOINTS.values())
    if arm in ("lens2", "lens3"):
        return [ONE_VIEW.format(v=x) for x in v[:int(arm[-1])]]
    if arm == "lens7":
        return [ONE_VIEW.format(v=x) for x in v + list(EXTRA_VIEWPOINTS.values())]
    if arm in ("gapseat", "gapseat_odd"):
        return [ONE_VIEW.format(v=x) for x in v[:4]] + [""]
    if arm == "futurelens":
        return [ONE_VIEW.format(v=FUTURE if k == "design for change" else x) for k, x in VIEWPOINTS.items()]
    if arm == "futurelens_plus":
        return [ONE_VIEW.format(v=x) for x in v + [FUTURE]]
    if arm in PERSONA_SETS:
        return [PERSONA_VIEW.format(p=(PERSONA_DIR / f"{n}.md").read_text().strip()) for n in PERSONA_SETS[arm]]
    if arm == "panelchar":
        return [CHAR_VIEW.format(v=v, p=CHARACTERS[k]) for k, v in VIEWPOINTS.items()]
    return [ONE_VIEW.format(v=v) for v in VIEWPOINTS.values()]


def strings(value, limit):
    out = []
    for v in value or []:
        q = v.get("q") if isinstance(v, dict) else v
        if isinstance(q, str) and q.strip():
            out.append(q.strip())
    return out[:limit]


class Silent(Exception):
    pass


def round_of(arm, ask_text, limit, calls, label):
    """One round: each asker writes a list; several lists are merged. Returns [{"q", "from"}]."""
    lists = []
    if arm in ADD and label == "round1":  # developer 1 drafts; developers 2 to 6 see the draft and add to it
        value, recs = c.ask_json(base("", limit) + "\n" + ask_text, ASKER, what=f"s1-{arm}-{label}-draft")
        calls += recs
        lists.append(strings(value, limit))
        draft = "\n".join(f"- {q}" for q in lists[0])
        for i in range(1, 6):
            value, recs = c.ask_json(base("", limit) + "\n" + ADD[arm].format(draft=draft, limit=limit), model_of(arm, i),
                                     what=f"s1-{arm}-{label}-adder{i}")
            calls += recs
            if value is None and model_of(arm, i) == "codex":
                raise Silent(f"Codex asker {i} gave no answer in {label}; the run is abandoned, not scored short-handed")
            lists.append(strings(value, limit))
    elif arm in ("gapseat", "gapseat_odd") and label == "round1":  # four ask apart; a fifth sees their merged list
        for i, view in enumerate(views(arm)[:4], 1):
            value, recs = c.ask_json(base(view, limit) + "\n" + ask_text, ASKER, what=f"s1-{arm}-{label}-asker{i}")
            calls += recs
            lists.append(strings(value, limit))
        text = "\n\n".join(f"Developer {i}:\n" + "\n".join(f"- {q}" for q in qs) for i, qs in enumerate(lists, 1))
        value, recs = c.ask_json(MERGE.format(limit=limit, lists=text), ASKER, what=f"s1-{arm}-{label}-merge4")
        calls += recs
        draft = "\n".join(f"- {q}" for q in strings(value, limit))
        value, recs = c.ask_json(base("", limit) + "\n" + GAP.format(odd=GAP_ODD if arm == "gapseat_odd" else "", draft=draft, limit=limit),
                                 ASKER, what=f"s1-{arm}-{label}-gap")
        calls += recs
        lists.append(strings(value, limit))
    else:
        for i, view in enumerate(views(arm), 1):
            value, recs = c.ask_json(base(view.replace("{limit}", str(limit)), limit) + "\n" + ask_text, model_of(arm, i), what=f"s1-{arm}-{label}-asker{i}")
            calls += recs
            if value is None and model_of(arm, i) == "codex":
                raise Silent(f"Codex asker {i} gave no answer in {label}; the run is abandoned, not scored short-handed")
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
            "by_kind": c.count_by_kind(everything),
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
                  "persona_view": PERSONA_VIEW, "persona_set": PERSONA_SETS.get(arm), "char_view": CHAR_VIEW,
                  "characters": CHARACTERS if arm == "panelchar" else None, "add": ADD.get(arm), "extra_viewpoints": EXTRA_VIEWPOINTS, "future": FUTURE, "gap": GAP, "gap_odd": GAP_ODD, "asker_models": MODELS.get(arm),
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
    except (c.CapReached, Silent) as e:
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
