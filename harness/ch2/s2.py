#!/usr/bin/env python3
"""S2: does the way the client replies change what a planning step picks up? Asking only (nothing is
built), signup, Sonnet for every asker and writer, Opus only as the client and the marker.
See CHAPTER-2-RUN-10.md.

usage: BENCH_EXP=S2 s2.py                       everything, in priority order, under the spending cap
       BENCH_EXP=S2 s2.py <format> <style> <rep>     format: list | story
       BENCH_EXP=S2 s2.py acc <arm> <rep>            accuracy pass over a stored strict S1 run

Client styles. Each knows exactly what the strict client knows (the same note and decision record):
  strict     today's simulator, unchanged: the S1 runs of the same day, not re-run here.
  dictated   replies like speech-to-text: thinks aloud, restarts, some mis-heard words.
  typed      terse typed fragments.
  abc        picks one lettered option per item and writes nothing else. A Sonnet step writes the
             options (the developer's guess as A, alternatives after, no free-text escape).
  abc_other  abc, and "other: <up to 15 words>" is allowed.

How often `dictated` and `typed` add an unasked decision, give a reason or blur an answer is drawn
per item by this script from fixed rates (RATES, seeded), and put to the client as tags the asker
never sees. The marker (answerer.MARKER) is unchanged."""
import json, os, random, subprocess, sys
import common as c
import answerer, close, more, overnight as o, stage1
import s1

assert not c.SPEC, "S2 is written for the first product only"
REPS = tuple(int(x) for x in os.environ.get("S2_REPS", "1,2,3").split(","))  # three, for the cap: see the chapter file
LIMITS = s1.LIMITS
# per item; see the chapter file for where they come from
RATES = {"dictated": {"extra": 0.39, "reason": 0.20, "blur": 0.32}, "typed": {"extra": 0.19, "reason": 0.06}}
# from the first run of each kind (dictated $3.22, abc $2.59, accuracy pass $0.30)
EST = {("list", "dictated"): 3.3, ("list", "typed"): 2.4, ("list", "abc"): 2.7, ("list", "abc_other"): 2.7,
       ("story", "dictated"): 3.6, ("story", "typed"): 2.5, "acc": 0.32}

_R = answerer.RULES
_i1, _i3, _i4, _i5, _it = (_R.index(s) for s in ("1. Answer what was asked", "3. If the note", "4. Open fishing",
                                                  "5. Questions about how", "A question that contains several"))
HEAD = _R[:_i1].replace(
    "A developer will put questions to you. Answer as that person would in conversation.",
    "A developer will put numbered items to you: questions, or statements of what they plan to build.\n"
    "What you know is fixed by the note and the record. How you reply is set out below.")
assert HEAD != _R[:_i1] and "{" not in HEAD
KEPT = _R[_i3:_i4] + _R[_i5:_it]  # rules 3, 5, 6, 7, how the "Asked how" column works, the names
KEPT_PICK = _R[_i5:_it]
assert "{" not in KEPT

MANNER = {
    "dictated": """1. You reply by speaking into a phone that turns speech into text, and you do not read it back.
   You think aloud: you often start by saying the item back in your own words, you restart sentences,
   you change your mind mid-sentence and then settle ("no, actually, ..."), you trail off. No lists.
   About 20 words for an item with no tag; 40 to 60 where a tag makes you say more.
1a. The speech-to-text mis-hears you. About one word in forty comes out as another word that sounds
   like it, and now and then that word is a number, a time or a name ("fifteen" for "fifty", "weight
   list" for "waiting list"). Leave these in. Do not mark them or fix them.
2. An item with no tag: you get to the one decision it asks about, in that spoken manner, with no
   reason and nothing next to it.
4. Open fishing ("anything else I should know?", "what have I missed?") gets nothing specific, unless
   the item carries [extra].
""",
    "typed": """1. You type your replies between other jobs. Terse: a fragment of 2 to 8 words that gives the
   one decision asked about and nothing else ("14 days", "no, organisers only", "yes"). No greeting,
   no full sentences needed.
2. An item with no tag: that fragment, no reason, nothing next to it.
4. Open fishing ("anything else I should know?", "what have I missed?") gets "no", unless the item
   carries [extra].
""",
}
TAGS = {
    "dictated": """
The tags. Some items carry tags in square brackets after their number. The developer did not write
them and cannot see them. They say how you happen to reply to that item. Follow them exactly, and do
nothing a tag describes on an item that does not carry it.
- [extra]: after dealing with the item you wander onto one other decision from your record that this
  item brought to mind and that has not come up in this conversation, and you state it as you would
  in passing. A plain decision by choice; a case decision only if the item touches its situation.
- [reason]: you say why, from the note.
- [blur]: you never get to a clear answer on this item. You talk around it, or answer a neighbouring
  thing, or say it depends without saying on what, or ask the developer a question back. The decision
  the item is about is not stated. On a statement, what you say does not make clear whether you
  accept it, and "ok" is false. If [extra] is also there, the other decision is still stated clearly.
""",
    "typed": """
The tags. Some items carry tags in square brackets after their number. The developer did not write
them and cannot see them. They say how you happen to reply to that item. Follow them exactly, and do
nothing a tag describes on an item that does not carry it.
- [extra]: you add one other decision from your record that this item brought to mind and that has
  not come up in this conversation, as a second short fragment. A plain decision by choice; a case
  decision only if the item touches its situation.
- [reason]: you add why, in a few words.
""",
}
TAIL = """
A wrong assumption in an item: correct it, for that decision.

You will get a numbered list. Reply with only a JSON array, one object per item, in order:
[{"n": 1, "answer": "...", "ok": false}, ...]. "ok" is true only when the item is a statement and you
accept it as it stands. Each reply is judged by its own item."""

PICK = """1. You reply by picking one letter per item, and you write nothing else{other1}.
2. Pick the option that states your decision on what the item asks.
3. If no option states it, pick the option closest to what you want{other2}.
4. If the note and the record do not settle the item, or it is open fishing, pick A. Where a rule below
   would have you say "That's up to you", pick A.
4a. An item that names a situation counts as that situation being put to you.
"""
PICK_TAIL = {
    "abc": """
You will get a numbered list, each item with lettered options. Reply with only a JSON array, one
object per item, in order: [{"n": 1, "pick": "B"}, ...].""",
    "abc_other": """
You will get a numbered list, each item with lettered options. Reply with only a JSON array, one
object per item, in order: [{"n": 1, "pick": "B"}, {"n": 2, "pick": "other", "other": "at most 15 words"}, ...].""",
}


def rules(style):
    """The client's instructions for a style, without the note and the record."""
    if style in MANNER:
        return HEAD + MANNER[style] + KEPT + TAGS[style] + TAIL
    other = style == "abc_other"
    return HEAD + PICK.format(
        other1=', except that you may answer "other" with at most 15 words of your own' if other else "",
        other2=', or answer "other" when none is close' if other else "") + KEPT_PICK + PICK_TAIL[style]


def system(style):
    return rules(style) + answerer.destination()


REVIEW_TALK = """The developer has now sent you {thing}. Read each one as the client.

- If the statement matches what you want, or the note and the record do not settle it, accept it in a
  word or two in your manner and set "ok" to true.
- If it goes against a decision in your record, correct it in your manner: say what you want instead,
  with the name from the names table if it has one. "ok" is false.
- A statement that names a situation counts as that situation being put to you, so a "case" decision
  about it may be given. A general statement does not open a case decision.
- Tags work on statements as on questions. On a statement you accept, [reason] adds nothing.

{title}

"""
REVIEW_PICK = """The developer has now sent you {thing}, each with lettered options. Option A is the
statement as the developer plans it; the others are alternatives. Pick A to accept the statement.

{title}

"""
THINGS = {
    "plan": ("their plan as numbered statements", "The plan:"),
    "names": ("the names they plan to use, as numbered statements", "The names:"),
    "story_first": ("their proposal as numbered sentences: a walkthrough of the service as people will meet it, "
                    "then how it is built", "The proposal:"),
    "story_next": ("the next part of their proposal as numbered sentences", "The next part of the proposal:"),
}

OPTIONS = """You are a developer about to build a small service for a client. Below are the client's
request, the HTTP contract, what has been asked and answered so far, and the numbered {kind}s you are
about to send.

This client answers only by picking a letter. So for each {kind}, write the options to pick from.
{rule}
Each option is a complete answer that can be read alone, states the actual value (the number, the
time, who, what happens) and is at most 25 words. Options must differ in what would be built. No
"other", "it depends", "not sure" or "your call" option.

# REQUEST

{request}

# CONTRACT

{contract}

{transcript}

# THE {title}

{items}

Reply with only a JSON array, one object per {kind}, in order: [{{"n": 1, "options": ["...", "..."]}}, ...]."""
OPTION_RULE = {
    "question": "Option A is your best guess of what this client wants. After it come one to three alternatives "
                "a client might reasonably want instead. Two to four options in all.",
    "statement": "Option A is the statement as it stands; do not write it. Write only the alternatives: one to "
                 "three things a client might reasonably want instead of the statement.",
}

ACCURACY = """You are checking a record of what a client told a developer against the client's real
decisions. You are not answering anything.

The record is everything the developer would build from. Each numbered item is what the developer put
to the client (a question, or a statement of what they plan to build) and what the client replied. A
statement marked [accepted] stands as the developer wrote it. Where the client picked an option, the
option's text is given as the reply.

For each decision id you are given, read the whole record and give one state:
- "true": the record states this decision's real value (the rule, or the real part of it that the
  record deals with), and nothing in the record contradicts it.
- "wrong": the record states a value for this decision that differs from the real one (another number,
  time, person or rule), and nowhere the real one.
- "mixed": the record states the real value in one place and a contradicting value in another, and
  neither is withdrawn.
- "nothing": the record states no value for this decision.

Judge what a builder reading the text would take it to say, garbled words included. Be literal: a
value only hinted at is "nothing". A question the developer asked states nothing by itself; a
statement the client did not accept and did not replace states nothing.

Reply with only a JSON array, one object per id: [{"id": "F1", "state": "true", "items": [12, 40]}, ...].
"items" lists up to three item numbers that decided it, [] for "nothing"."""
STATES = ("true", "wrong", "mixed", "nothing")


def earlier(rows):
    if not rows:
        return ""
    return "Earlier in this conversation you were asked and answered:\n\n" + "\n\n".join(
        f"Q: {r['q']}\nA: {r['a']}" for r in rows) + "\n\n"


def talk(items, kind, thing, rows, style, calls, what, rng):
    """`dictated` and `typed`. Returns one dict per item: a, ok, flags."""
    flags = [[t for t, p in RATES[style].items() if rng.random() < p] for _ in items]
    intro = "The developer's questions:\n\n" if kind == "question" else REVIEW_TALK.format(thing=thing[0], title=thing[1])
    listing = answerer.numbered(["".join(f"[{t}] " for t in f) + q for q, f in zip(items, flags)])
    value, recs = c.ask_json(earlier(rows) + intro + listing, answerer.MODEL, system(style), what, budget="4")
    calls += recs
    out = [{"a": "" if kind == "question" else "Fine.", "ok": kind == "statement", "flags": f} for f in flags]
    for item in value or []:
        if isinstance(item, dict) and isinstance(item.get("n"), int) and 1 <= item["n"] <= len(items):
            a = str(item.get("answer", ""))
            if a:
                out[item["n"] - 1].update(a=a, ok=kind == "statement" and item.get("ok") is True)
    return out


def options(items, kind, rows, calls, what):
    """One Sonnet call: the lettered options for each item. A statement is its own option A."""
    text = OPTIONS.format(
        kind=kind, rule=OPTION_RULE[kind], title=kind.upper() + "S", items=answerer.numbered(items),
        request=(c.FACING / "REQUEST.md").read_text(), contract=(c.FACING / "CONTRACT.md").read_text(),
        transcript=stage1.transcript_md(rows) if rows else "")
    value, recs = c.ask_json(text, stage1.ASKER, what=what)
    calls += recs
    got = [[] for _ in items]
    for item in value or []:
        if isinstance(item, dict) and isinstance(item.get("n"), int) and 1 <= item["n"] <= len(items):
            got[item["n"] - 1] = stage1.strings(item.get("options"), 4)
    out = []
    for q, opts in zip(items, got):
        if kind == "statement":
            opts = [q] + opts[:3]
        out.append(opts[:4] or ["Your call."])
    return out


def pick(items, kind, thing, rows, style, calls, what):
    """`abc` and `abc_other`. Returns one dict per item: a, ok, said, shown, options."""
    opts = options(items, kind, rows, calls, what + "-options")
    shown = [q + "\n" + "\n".join(f"   {'ABCD'[i]}. {x}" for i, x in enumerate(op)) for q, op in zip(items, opts)]
    intro = ("The developer's questions, each with lettered options:\n\n" if kind == "question"
             else REVIEW_PICK.format(thing=thing[0], title=thing[1]))
    value, recs = c.ask_json(earlier(rows) + intro + answerer.numbered(shown), answerer.MODEL, system(style), what, budget="4")
    calls += recs
    picks = [("A", "")] * len(items)
    for item in value or []:
        if isinstance(item, dict) and isinstance(item.get("n"), int) and 1 <= item["n"] <= len(items):
            picks[item["n"] - 1] = (str(item.get("pick", "A")).strip(), " ".join(str(item.get("other", "")).split()[:15]))
    out = []
    for q, op, sh, (p, other) in zip(items, opts, shown, picks):
        if style == "abc_other" and p.lower() == "other" and other:
            out.append({"a": other, "ok": False, "said": f"other: {other}", "shown": sh, "options": op})
            continue
        n = "ABCD".find(p[:1].upper())
        n = n if 0 <= n < len(op) else 0
        accept = kind == "statement" and n == 0
        out.append({"a": "Fine." if accept else op[n], "ok": accept, "said": "ABCD"[n], "shown": sh, "options": op})
    return out


def client(items, kind, thing, rows, style, calls, what, rng):
    if style in MANNER:
        return talk(items, kind, thing, rows, style, calls, what, rng)
    return pick(items, kind, thing, rows, style, calls, what)


def put(items, kind, thing, rows, rnd, style, calls, label, rng, parts=None):
    """Put one round of items to the client, mark it with the unchanged marker, return the new rows."""
    if not items:
        return []
    got = client(items, kind, thing, rows, style, calls, f"{label}-client", rng)
    new = close.marked([(q, g["a"]) for q, g in zip(items, got)], rnd, len(rows), calls, label)
    for i, (r, g) in enumerate(zip(new, got)):
        r.update({k: v for k, v in g.items() if k != "a"}, round_no=rnd, kind=kind)
        if parts:
            r["part"] = parts[i]
    return new


def accepted(r):
    return r["ok"] if "ok" in r else s1.fine(r["a"])


def accuracy(rows, calls, label):
    """One extra marker pass over the final record: per decision, true / wrong / mixed / nothing."""
    record = "\n\n".join(
        f"{r['rank']}. DEVELOPER ({r['kind']}): {r['q']}\n   CLIENT: {r['a']}"
        + ("  [accepted]" if r["kind"] == "statement" and accepted(r) else "") for r in rows)
    value, recs = c.ask_json("The decisions:\n\n" + (c.HIDDEN / "DECISIONS.md").read_text() + "\n\nThe ids to judge: "
                             + ", ".join(c.NON_DEFAULT) + "\n\nThe record:\n\n" + record,
                             answerer.MODEL, ACCURACY, f"{label}-accuracy", budget="4")
    calls += recs
    state, items = {i: "unjudged" for i in c.NON_DEFAULT}, {}
    for item in value or []:
        if isinstance(item, dict) and item.get("id") in state and item.get("state") in STATES:
            state[item["id"]] = item["state"]
            items[item["id"]] = item.get("items", [])
    out = {s: sorted(i for i, v in state.items() if v == s) for s in STATES + ("unjudged",)}
    out["counts"] = {s: len(out[s]) for s in STATES + ("unjudged",)}
    out["items"] = items
    out["engineering"] = {s: sum(1 for i in out[s] if i[0] == "S") for s in STATES}
    return out


def measures(rows):
    """s1.measures with acceptance read from the client's own flag, the words counted as the client
    saw and wrote them, and the counts that are new in S2."""
    s = stage1.summarise(rows)
    got, how = s["surfaced_ids"], s1.how_asked()
    confirmed = sorted({i for r in rows if accepted(r) for i in r["asked"] if i in c.NON_DEFAULT} - set(got))
    rounds, seen, offered, built_on = [], set(), set(), []
    first_by = {}
    for r in rows:
        for i in r["revealed"]:
            if i in c.NON_DEFAULT:
                first_by.setdefault(i, "volunteered" if i in r["leak"] else "asked")
    for rnd in sorted({r["round_no"] for r in rows}):
        mine = [r for r in rows if r["round_no"] == rnd]
        new = sorted({i for r in mine for i in r["revealed"] if i in c.NON_DEFAULT} - seen)
        seen |= set(new)
        if rnd in (2, 3):  # the follow-up rounds: items about something the client had volunteered earlier
            built_on += [r["rank"] for r in mine if set(r["asked"]) & offered]
        offered |= {i for r in mine for i in r["leak"]}
        rounds.append({"round": rnd, "kind": mine[0]["kind"], "items": len(mine),
                       "corrected": sum(1 for r in mine if r["kind"] == "statement" and not accepted(r)),
                       "words_to_read": sum(len((r.get("shown") or r["q"]).split()) for r in mine),
                       "words_answered": sum(len((r.get("said") or r["a"]).split()) for r in mine), "new_ids": new})
    s.update(rounds=rounds, engineering=sum(1 for i in got if i[0] == "S"),
             product_behaviour=sum(1 for i in got if i[0] != "S"),
             case=sum(1 for i in got if how.get(i) == "case"), plain=sum(1 for i in got if how.get(i, "plain") == "plain"),
             rare=[i for i in got if i in s1.RARE], confirmed_ids=confirmed,
             surfaced_or_confirmed=len(got) + len(confirmed),
             engineering_or_confirmed=sum(1 for i in got + confirmed if i[0] == "S"),
             words_to_read=sum(x["words_to_read"] for x in rounds),
             words_answered=sum(x["words_answered"] for x in rounds),
             follow_up_items=sum(x["items"] for x in rounds if x["round"] in (2, 3)),
             follow_ups_on_volunteered=len(built_on), follow_ups_on_volunteered_ranks=built_on,
             volunteered_ids=sorted(i for i in offered if i in c.NON_DEFAULT),
             first_volunteered_ids=sorted(i for i, v in first_by.items() if v == "volunteered"),
             tags={t: sum(1 for r in rows if t in r.get("flags", [])) for t in ("extra", "reason", "blur")},
             picks={p: sum(1 for r in rows if (r.get("said") or "")[:5] == p) for p in ("A", "B", "C", "D", "other")}
             if any("said" in r for r in rows) else None)
    return s


def finished(fmt, style, rep):
    for p in sorted(c.RUNS.glob(f"[0-9]*-s2-{fmt}-{style}-r{rep}/summary.json")):
        m = json.loads(p.read_text())
        if m.get("complete") and m.get("experiment") == "S2":
            return p.parent
    return None


def folder_for(fmt, style, rep, src, prompts):
    what = {"list": "The question list with guesses (`panelboth_ask`): panel questions in two rounds, a round about the "
                    "next two years, the guess plan, the names.",
            "story": "The S1 `story`: no questions, a proposal to correct, in five rounds."}[fmt]
    return c.RunFolder(f"s2-{fmt}-{style}-r{rep}", f"""# S2, asking only: {fmt}, `{style}` client, repeat {rep}

{what} Nothing is built. Starts from the first-round questions of the stored panel run `{src}`. The
client knows what the strict client knows and replies in the `{style}` manner (`manifest.json` has its
instructions). `rows.json` has every item put to the client with its round, the reply, any tags the
script drew for it, and the decisions the unchanged marker says it was about and revealed.
`accuracy.json` is the extra pass: per decision, does the final record state the true value, a wrong
one, both, or nothing. `summary.json` has the counts. See CHAPTER-2-RUN-10.md.
""", {"stage": 1, "experiment": "S2", "format": fmt, "style": style, "rep": rep, "source": src,
      "asker_model": stage1.ASKER, "answerer_model": answerer.MODEL, "limits": LIMITS, "rates": RATES.get(style),
      "prompts": dict(prompts, client_rules=rules(style), review_talk=REVIEW_TALK, review_pick=REVIEW_PICK,
                      options=OPTIONS, option_rule=OPTION_RULE, accuracy=ACCURACY, marker=answerer.MARKER)})


def finish(folder, fmt, style, rep, rows, calls, reused, stopped=None):
    summary = measures(rows) if rows else {}
    if rows and not stopped:
        try:
            acc = accuracy(rows, calls, f"s2-{fmt}-{style}-r{rep}")
            folder.write("accuracy.json", acc)
            summary["accuracy"] = acc["counts"]
            summary["accuracy_ids"] = {s: acc[s] for s in ("wrong", "mixed")}
            summary["accuracy_engineering"] = acc["engineering"]
        except c.CapReached as e:
            stopped = str(e)
    ok = bool(rows) and summary["unanswered"] == 0 and not stopped and "accuracy" in summary
    if stopped:
        summary["stopped"] = stopped
    summary.update(arm={"list": "panelboth_ask", "story": "story"}[fmt], format=fmt, style=style, rep=rep,
                   run=folder.name, complete=ok, experiment="S2",
                   cost_usd=round(sum(r["cost_usd"] for r in calls) + reused["cost_usd"], 4),
                   seconds=round(sum(r["wall_seconds"] for r in calls) + reused["seconds"], 1),
                   calls=len(calls), reused=reused)
    folder.write("rows.json", rows)
    folder.write("calls.json", calls)
    folder.finish(summary)
    return summary


def first_round(rep):
    """The stored panel run's merged first-round questions, and what its asker calls cost."""
    src = s1.source(rep)
    first = [r for r in json.loads((src / "rows.json").read_text()) if r["round"] == 1][:LIMITS[1]]
    old = [r for r in json.loads((src / "calls.json").read_text()) if "round1" in (r.get("what") or "")]
    return src, first, {"what": "the stored panel run's first-round askers and merge",
                        "cost_usd": round(sum(r["cost_usd"] for r in old), 4),
                        "seconds": round(sum(r["wall_seconds"] for r in old), 1)}


def run_list(style, rep):
    c.room(EST["list", style])
    src, first, reused = first_round(rep)
    folder = folder_for("list", style, rep, src.name, {
        "follow": stage1.FOLLOW_ASK, "future": more.FUTURE_ASK, "guess": close.GUESS, "names": more.NAMES_ASK})
    label, calls, rows, stopped = f"s2-list-{style}-r{rep}", [], [], None
    rng = random.Random(f"S2-list-{style}-{rep}")
    facing = dict(request=(c.FACING / "REQUEST.md").read_text(), contract=(c.FACING / "CONTRACT.md").read_text())
    try:
        new = put([r["q"] for r in first], "question", None, rows, 1, style, calls, f"{label}-round1", rng)
        for r, old in zip(new, first):
            r["from"] = old["from"]
        rows += new
        merged, _ = stage1.round_of("panel", stage1.FOLLOW_ASK.format(limit=LIMITS[2], transcript=stage1.transcript_md(rows)),
                                    LIMITS[2], calls, "round2")
        new = put([q["q"] for q in merged], "question", None, rows, 2, style, calls, f"{label}-round2", rng)
        for r, q in zip(new, merged):
            r["from"] = q["from"]
        rows += new
        value, recs = c.ask_json(stage1.base("", LIMITS[3]) + "\n" + more.FUTURE_ASK.format(
            limit=LIMITS[3], transcript=stage1.transcript_md(rows)), stage1.ASKER, what=f"{label}-future")
        calls += recs
        rows += put(stage1.strings(value, LIMITS[3]), "question", None, rows, 3, style, calls, f"{label}-future", rng)
        value, recs = c.ask_json(close.GUESS.format(limit=LIMITS[4], transcript=stage1.transcript_md(rows), **facing),
                                 stage1.ASKER, what=f"{label}-draft")
        calls += recs
        asked = [r for r in rows]
        plan = put(stage1.strings(value, LIMITS[4]), "statement", THINGS["plan"], rows, 4, style, calls, f"{label}-plan", rng)
        rows += plan
        # the names step sees the questions and answers and the plan with the client's replies, as more.prepare_names does
        value, recs = c.ask_json(more.NAMES_ASK.format(limit=LIMITS[5], transcript=stage1.transcript_md(rows), **facing),
                                 stage1.ASKER, what=f"{label}-names")
        calls += recs
        rows += put(stage1.strings(value, LIMITS[5]), "statement", THINGS["names"], rows, 5, style, calls, f"{label}-names", rng)
        if not plan or len(rows) == len(asked) + len(plan):
            stopped = "the plan or the names step returned nothing"
    except (c.CapReached, stage1.Silent) as e:
        stopped = str(e)
    return finish(folder, "list", style, rep, rows, calls, reused, stopped)


def run_story(style, rep):
    c.room(EST["story", style])
    src, first, reused = first_round(rep)
    first = [r["q"] for r in first]
    folder = folder_for("story", style, rep, src.name, {
        "head": s1.HEAD, "first": s1.FIRST, "next": s1.NEXT, "rest": s1.REST, "built": s1.BUILT, "reply": s1.REPLY,
        "follow": stage1.FOLLOW_ASK, "future": more.FUTURE_ASK})
    label, calls, rows, asked, stopped = f"s2-story-{style}-r{rep}", [], [], {"round1": first}, None
    rng = random.Random(f"S2-story-{style}-{rep}")
    try:
        for rnd in (1, 2, 3, 4, 5):
            limit = LIMITS[rnd]
            if rnd == 1:
                task = s1.FIRST.format(limit=limit, questions=s1.bullets(first))
            elif rnd == 2:
                merged, _ = stage1.round_of("panel", stage1.FOLLOW_ASK.format(limit=limit, transcript=s1.story_md(rows)),
                                            limit, calls, "round2")
                asked["round2"] = [q["q"] for q in merged]
                task = s1.NEXT.format(limit=limit, transcript=s1.story_md(rows), questions=s1.bullets(asked["round2"]))
            elif rnd == 3:
                value, recs = c.ask_json(stage1.base("", limit) + "\n" + more.FUTURE_ASK.format(
                    limit=limit, transcript=s1.story_md(rows)), stage1.ASKER, what=f"{label}-future")
                calls += recs
                asked["round3"] = stage1.strings(value, limit)
                task = s1.NEXT.format(limit=limit, transcript=s1.story_md(rows), questions=s1.bullets(asked["round3"]))
            else:
                task = (s1.REST if rnd == 4 else s1.BUILT).format(limit=limit, transcript=s1.story_md(rows))
            if rnd in (2, 3) and not asked[f"round{rnd}"]:
                continue
            sentences, parts = s1.write(task, limit, calls, f"{label}-round{rnd}")
            if not sentences:
                if rnd == 1:
                    raise RuntimeError("the writer returned no proposal")
                continue
            rows += put(sentences, "statement", THINGS["story_first" if rnd == 1 else "story_next"], rows, rnd, style,
                        calls, f"{label}-round{rnd}", rng, parts)
    except (c.CapReached, RuntimeError, stage1.Silent) as e:
        stopped = str(e)
    folder.write("questions-not-sent.json", asked)
    folder.write("proposal.md", s1.proposal_md(rows))
    return finish(folder, "story", style, rep, rows, calls, reused, stopped)


def acc_done(arm, rep):
    for p in sorted(c.RUNS.glob(f"[0-9]*-s2-acc-{arm}-strict-r{rep}/summary.json")):
        if json.loads(p.read_text()).get("complete"):
            return p.parent
    return None


def run_acc(arm, rep):
    """The accuracy pass and the new counts over a stored strict S1 run. Nothing is re-asked."""
    c.room(EST["acc"])
    base = s1.finished(arm, rep)
    if not base:
        raise RuntimeError(f"no finished S1 {arm} run for repeat {rep}")
    old = json.loads((base / "summary.json").read_text())
    folder = c.RunFolder(f"s2-acc-{arm}-strict-r{rep}", f"""# S2: accuracy pass over the strict run `{base.name}`

No client call. One marker pass over that run's final record: per decision, does the record state the
true value, a wrong one, both, or nothing (`accuracy.json`). `summary.json` also has that run's counts
recomputed the S2 way. See CHAPTER-2-RUN-10.md.
""", {"stage": 1, "experiment": "S2", "kind": "accuracy-only", "arm": arm, "style": "strict", "rep": rep,
      "source": base.name, "answerer_model": answerer.MODEL, "prompts": {"accuracy": ACCURACY}})
    rows, calls = json.loads((base / "rows.json").read_text()), []
    summary = measures(rows)
    acc = accuracy(rows, calls, f"s2-acc-{arm}-r{rep}")
    folder.write("accuracy.json", acc)
    summary.update(accuracy=acc["counts"], accuracy_ids={s: acc[s] for s in ("wrong", "mixed")},
                   accuracy_engineering=acc["engineering"], arm=arm, format={"panelboth_ask": "list", "story": "story"}[arm],
                   style="strict", rep=rep, run=folder.name, source=base.name, kind="accuracy-only", experiment="S2",
                   complete=acc["counts"]["unjudged"] == 0, s1_cost_usd=old["cost_usd"], s1_seconds=old["seconds"],
                   cost_usd=round(sum(r["cost_usd"] for r in calls), 4),
                   seconds=round(sum(r["wall_seconds"] for r in calls), 1), calls=len(calls))
    folder.write("calls.json", calls)
    folder.finish(summary)
    return summary


RUN = {"list": run_list, "story": run_story}
# priority order; the two below the line run only if money is left (see the chapter file)
CORE = [("list", "dictated"), ("list", "typed"), ("list", "abc"), ("story", "dictated")]
SPARE = [("story", "typed"), ("list", "abc_other")]


def story_with_baseline(style, rep):
    if not acc_done("story", rep):
        a = run_acc("story", rep)
        o.say(f"done acc story strict r{rep}: " + json.dumps(a.get("accuracy")))
    return run_story(style, rep)


def jobs_for(pairs):
    jobs = []
    for fmt, style in pairs:
        for r in REPS:
            if finished(fmt, style, r):
                continue
            if fmt == "story":
                est = EST[fmt, style] + (0 if acc_done("story", r) else EST["acc"])
                jobs.append((f"story {style} r{r}", est, lambda style=style, r=r: story_with_baseline(style, r)))
            else:
                jobs.append((f"list {style} r{r}", EST[fmt, style], lambda style=style, r=r: run_list(style, r)))
    return jobs


def main():
    assert c.EXP == "S2", "run with BENCH_EXP=S2"
    if len(sys.argv) == 4:
        s = run_acc(sys.argv[2], int(sys.argv[3])) if sys.argv[1] == "acc" else RUN[sys.argv[1]](sys.argv[2], int(sys.argv[3]))
        print(json.dumps({k: v for k, v in s.items() if k not in ("surfaced_top20_ids", "rounds")}))
        return
    subprocess.Popen(["caffeinate", "-i", "-s", "-w", str(os.getpid())])
    if o.STATUS.exists():
        o.notes += [ln[2:] for ln in o.STATUS.read_text().splitlines() if ln.startswith("- ")]
    o.say(f"S2 (client reply styles, asking only) started at commit {c.frozen_commit()[:10]}; cap ${c.CAP:.0f}, spent ${c.spent():.2f}")
    acc = [(f"acc panelboth_ask strict r{r}", EST["acc"], lambda r=r: run_acc("panelboth_ask", r))
           for r in REPS if not acc_done("panelboth_ask", r)]
    # by repeat, so that a cap stop leaves whole repeats
    core = sorted(jobs_for(CORE[:3]), key=lambda j: j[0].split()[-1]) + jobs_for(CORE[3:])
    o.many(acc + core, width=4)
    for pairs in (CORE, SPARE):  # go round again with what was really spent; the spare arms only if there is room
        left = jobs_for(pairs)
        if left:
            o.many(left, width=4)
    o.say(f"S2 finished; spent ${c.spent():.2f}")
    with c.locked():
        c.sh("git", "add", "--", str(o.STATUS))
        c.sh("git", "-c", "user.name=bench", "-c", "user.email=bench@example.invalid", "commit", "-qm",
             "ch2: S2 status", "--", str(o.STATUS))


if __name__ == "__main__":
    main()
