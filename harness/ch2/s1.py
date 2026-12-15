#!/usr/bin/env python3
"""S1: a story to react to, instead of questions to answer. Asking only (nothing is built), signup,
strict client simulator, Sonnet for every asker and writer. See CHAPTER-2-RUN-9.md.

usage: BENCH_EXP=S1 s1.py                 every arm, five repeats, under the spending cap
       BENCH_EXP=S1 s1.py <arm> <rep>

  panelboth_ask  the asking half of the `panelboth` build arm, unchanged: panel questions (two rounds,
                 taken from the stored same-day `panel_sonnet` run of that repeat), a round about the
                 next two years, the guess plan, the names.
  story          no questions. The panel's questions are answered by one writer's best guesses and
                 sent as a proposal: a walkthrough, then how it is built. Five rounds with the same
                 item limits as panelboth_ask (40, 15, 8, 60, 40).
  story_ask      the `story` run of the same repeat, plus one round of at most ten questions.

The client simulator's system prompt and the marker are unchanged. The client reads the proposal
through close.REVIEW with only the name of the thing being read changed."""
import json, os, re, subprocess, sys
import common as c
import answerer, close, combo, more, overnight as o, stage1

REPS = (1, 2, 3, 4, 5)
LIMITS = {1: stage1.FIRST, 2: stage1.FOLLOW, 3: more.FUTURE, 4: close.STATEMENTS, 5: more.NAMES}
ASK = 10
RARE = ["F3", "A5", "S2", "S4", "E7", "C3", "C11"]  # fixed before any run: see the chapter file
EST = {"panelboth_ask": 1.3, "story": 2.6, "story_ask": 0.5}
WHAT = {
    "panelboth_ask": "The asking half of the `panelboth` build arm: questions, then the guess plan, then the names.",
    "story": "No questions: the panel's questions become one writer's guesses, sent as a proposal to correct.",
    "story_ask": "The `story` run of the same repeat, then one round of at most ten questions.",
}

HEAD = """You are a developer about to build a small service for a client. Below are the client's
request and the HTTP contract.

The client finds it much easier to react to "here is what we are building and how it looks" than to
answer a list of questions. So the client is not asked questions. They are sent a proposal to read
top to bottom and asked only what is wrong with it. Every choice is stated as a decision already
made, never as a question or a list of options; the client corrects what they do not want.

How the proposal is written:
- Part 1, the walkthrough: the product as a person meets it, in the order they meet it: who arrives,
  what they see, what happens next, what happens when things go wrong. In the client's words, not a
  developer's.
- Part 2, how it is built: short. The engineering choices only: where data is kept, how people are
  identified, how mail is sent, how data gets out and back in, the settings, what is tested.
- One decision per sentence. Name the situation in the sentence ("When a member who is waiting drops
  out and signs up again, ..."). Each sentence must be understood when read alone, so say who and
  what instead of "it" or "they".
- Where you invent a name, a number, a time or a wording, show the actual one in place.

# REQUEST

{request}

# CONTRACT

{contract}
"""
FIRST = """
Five colleagues, each looking from one angle (product; security and privacy; operations; design for
change; the end user), wrote the questions below for the client. Do not ask them. Answer each one
yourself with your best guess of what this client wants, and write the proposal from those guesses.
The subject of every question must appear as a decision. At most {limit} sentences in all, with
part 2 at most a quarter of them.

# THE QUESTIONS

{questions}
"""
NEXT = """
The client has read the proposal so far. Below is every sentence sent and what the client said to it.

{transcript}

Colleagues now have the further questions below. Do not ask them. Answer each one yourself with your
best guess, in keeping with what the client has said, and write the next part of the proposal from
those guesses. Do not repeat a sentence already sent. At most {limit} sentences in all.

# THE QUESTIONS

{questions}
"""
REST = """
The client has read the proposal so far. Below is every sentence sent and what the client said to it.

{transcript}

Now write the rest of part 1, the walkthrough. Do not repeat anything already sent or anything the
client has said. Write only the choices you are making yourself that no sentence so far has put to
the client: what happens in the awkward cases, what people see, what mail is sent and what it says,
what is refused and how. Keep the order a person meets them in. At most {limit} sentences, the ones
the client is most likely to want to correct first. Leave "built" empty.
"""
BUILT = """
The client has read the proposal so far. Below is every sentence sent and what the client said to it.

{transcript}

Now write the rest of part 2, how it is built. Other people and other programs will depend on the
names you choose, so state every name and shape you are about to invent, one per sentence, with the
actual name and form you will use:
- each setting: where it lives (environment or which file), its exact name, the values it takes and
  its default;
- each endpoint you will add that the contract does not list: method, path and who may call it;
- the fields of each response the contract leaves open, and the shape of the body when a request
  is refused;
- where data is kept, how it gets out and back in, and what is tested.
Do not repeat a name the contract or the client already gave in full, or a sentence already sent.
At most {limit} sentences. Leave "walkthrough" empty.
"""
REPLY = """
Reply with only a JSON object: {"walkthrough": ["sentence", ...], "built": ["sentence", ...]}."""
STORY_ASK = """The client has read your whole proposal. Here is every sentence sent and what the client
said to it:

{transcript}

Some things a proposal cannot state as a guess, because there was nothing to guess from: facts only
the client knows, things the client may want that nobody thought to propose, wishes with no usual
answer. You may now put at most {limit} questions to the client about those. Do not ask about
anything a sentence above already covered or the client already said. Name the situation you are
asking about. If you have none, reply [].
Reply with only a JSON array of strings."""

REVIEW_FIRST = close.REVIEW.replace(
    "their plan as numbered statements",
    "their proposal as numbered sentences: a walkthrough of the service as people will meet it, then how it is built",
).replace("The plan:", "The proposal:")
REVIEW_NEXT = close.REVIEW.replace("their plan as numbered statements", "the next part of their proposal as numbered sentences"
                                   ).replace("The plan:", "The next part of the proposal:")
assert REVIEW_FIRST.count("proposal") == 2 and REVIEW_NEXT.count("proposal") == 2


def how_asked():
    out = {}
    for ln in (c.HIDDEN / "DECISIONS.md").read_text().splitlines():
        cells = [x.strip() for x in ln.split("|")]
        if len(cells) > 2 and re.fullmatch(r"[FASEC]\d+", cells[1]):
            how = [x for x in cells if x in ("plain", "case")]
            out.setdefault(cells[1], how[0] if how else "plain")
    return out


def source(rep):
    for p in sorted(c.RUNS.glob("[0-9]*-s1-panel_sonnet-strict-r*/summary.json")):
        m = json.loads(p.read_text())
        if m.get("complete") and m.get("rep") == rep and m.get("arm") == "panel_sonnet":
            return p.parent
    raise SystemExit(f"no stored panel_sonnet run for repeat {rep}")


def finished(arm, rep):
    for p in sorted(c.RUNS.glob(f"[0-9]*-s1-{arm}-strict-r{rep}/summary.json")):
        m = json.loads(p.read_text())
        if m.get("complete") and m.get("arm") == arm and m.get("rep") == rep:
            return p.parent
    return None


def fine(a):
    return a.strip().rstrip(".").lower() == "fine"


def story_md(rows):
    return "# The proposal sent to the client so far, and what the client said to each sentence\n\n" + "\n\n".join(
        f"**{r['rank']}.** {r['q']}\n\n**Client:** {r['a']}" for r in rows) + "\n"


def proposal_md(rows):
    out = ["# The proposal, as the client read it"]
    for rnd in sorted({r["round"] for r in rows}):
        for part, title in (("walkthrough", "the walkthrough"), ("built", "how it is built"), ("question", "questions")):
            mine = [r for r in rows if r["round"] == rnd and r.get("part") == part]
            if mine:
                out.append(f"## Round {rnd}: {title}\n\n" + "\n".join(f"{r['rank']}. {r['q']}" for r in mine))
    return "\n\n".join(out) + "\n"


def measures(rows):
    """stage1.summarise, plus the splits and the looser 'surfaced or confirmed' count."""
    s = stage1.summarise(rows)
    got, how = s["surfaced_ids"], how_asked()
    confirmed = sorted({i for r in rows if fine(r["a"]) for i in r["asked"] if i in c.NON_DEFAULT} - set(got))
    rounds, seen = [], set()
    for rnd in sorted({r["round_no"] for r in rows}):
        mine = [r for r in rows if r["round_no"] == rnd]
        new = sorted({i for r in mine for i in r["revealed"] if i in c.NON_DEFAULT} - seen)
        seen |= set(new)
        rounds.append({"round": rnd, "kind": mine[0]["kind"], "items": len(mine),
                       "corrected": sum(1 for r in mine if mine[0]["kind"] == "statement" and not fine(r["a"])),
                       "words_to_read": sum(len(r["q"].split()) for r in mine),
                       "words_answered": sum(len(r["a"].split()) for r in mine), "new_ids": new})
    s.update(rounds=rounds, engineering=sum(1 for i in got if i[0] == "S"),
             product_behaviour=sum(1 for i in got if i[0] != "S"),
             case=sum(1 for i in got if how.get(i) == "case"), plain=sum(1 for i in got if how.get(i, "plain") == "plain"),
             rare=[i for i in got if i in RARE], confirmed_ids=confirmed,
             surfaced_or_confirmed=len(got) + len(confirmed),
             engineering_or_confirmed=sum(1 for i in got + confirmed if i[0] == "S"))
    return s


def finish(folder, arm, rep, rows, calls, reused, stopped=None):
    summary = measures(rows) if rows else {}
    ok = bool(rows) and summary["unanswered"] == 0 and not stopped
    if stopped:
        summary["stopped"] = stopped
    summary.update(arm=arm, answerer="strict", rep=rep, run=folder.name, complete=ok, experiment="S1",
                   cost_usd=round(sum(r["cost_usd"] for r in calls) + reused["cost_usd"], 4),
                   seconds=round(sum(r["wall_seconds"] for r in calls) + reused["seconds"], 1),
                   calls=len(calls), reused=reused)
    folder.write("rows.json", rows)
    folder.write("calls.json", calls)
    folder.finish(summary)
    return summary


def folder_for(arm, rep, src, prompts):
    return c.RunFolder(f"s1-{arm}-strict-r{rep}", f"""# S1, asking only: {arm}, strict answerer, repeat {rep}

{WHAT[arm]} Nothing is built. Starts from the stored panel run `{src}`. `rows.json` has every question or
sentence put to the client with its round, the client's reply, and the decisions the marker says it
was about and revealed. `summary.json` has the counts. See CHAPTER-2-RUN-9.md.
""", {"stage": 1, "experiment": "S1", "arm": arm, "answerer": "strict", "rep": rep, "source": src,
      "asker_model": stage1.ASKER, "answerer_model": answerer.MODEL, "limits": LIMITS, "prompts": dict(
          prompts, answerer_rules=answerer.RULES, answerer_broad=answerer.BROAD["strict"], marker=answerer.MARKER)})


def run_both(rep):
    c.room(EST["panelboth_ask"])
    src = source(rep)
    old = json.loads((src / "summary.json").read_text())
    folder = folder_for("panelboth_ask", rep, src.name, {
        "future": more.FUTURE_ASK, "guess": close.GUESS, "review": close.REVIEW, "names": more.NAMES_ASK})
    rows = json.loads((src / "rows.json").read_text())
    n, calls, record, stopped = len(rows), [], {}, None
    try:
        rows, files, record = combo.prepare_both(rows, calls, f"s1-panelboth_ask-r{rep}")
        folder.write("ANSWERS.md", files["ANSWERS.md"])
    except c.CapReached as e:
        stopped = str(e)
    # the order the client met them in: panel rounds 1 and 2, the future round, the plan, the names
    for i, r in enumerate(rows):
        late = i >= n
        r["round_no"] = r["round"] if not late else {2: 3, 3: 4, 4: 5}[r["round"]]
        r["kind"] = "statement" if late and r["round"] in (3, 4) else "question"
    folder.write("extra.json", record)
    return finish(folder, "panelboth_ask", rep, rows, calls,
                  {"what": "the stored panel run's two rounds", "cost_usd": old["cost_usd"], "seconds": old["seconds"]},
                  stopped if stopped or record else "the extra rounds did not run")


def review(sentences, parts, rows, rnd, calls, label, first):
    """Send numbered sentences to the client as close.prepare_draft does; mark; return the new rows."""
    earlier = ""
    if rows:
        earlier = "Earlier in this conversation you were asked and answered:\n\n" + "\n\n".join(
            f"Q: {r['q']}\nA: {r['a']}" for r in rows) + "\n\n"
    value, recs = c.ask_json(earlier + (REVIEW_FIRST if first else REVIEW_NEXT) + answerer.numbered(sentences),
                             answerer.MODEL, answerer.system("strict"), f"{label}-review", budget="4")
    calls += recs
    replies = ["Fine."] * len(sentences)
    for item in value or []:
        if isinstance(item, dict) and isinstance(item.get("n"), int) and 1 <= item["n"] <= len(sentences):
            replies[item["n"] - 1] = str(item.get("answer", "")) or "Fine."
    new = close.marked(list(zip(sentences, replies)), rnd, len(rows), calls, label)
    for r, part in zip(new, parts):
        r.update(round_no=rnd, kind="statement", part=part)
    return new


def write(task, limit, calls, label):
    """One writer call. Returns (sentences, parts): the walkthrough first, then how it is built."""
    head = HEAD.format(request=(c.FACING / "REQUEST.md").read_text(), contract=(c.FACING / "CONTRACT.md").read_text())
    value, recs = c.ask_json(head + task + REPLY, stage1.ASKER, what=f"{label}-writer", opener="{")
    calls += recs
    value = value if isinstance(value, dict) else {}
    walk, built = stage1.strings(value.get("walkthrough"), limit), stage1.strings(value.get("built"), limit)
    built = built[:max(0, limit - len(walk))]
    return walk + built, ["walkthrough"] * len(walk) + ["built"] * len(built)


def bullets(questions):
    return "\n".join(f"- {q}" for q in questions)


def run_story(rep):
    c.room(EST["story"])
    src = source(rep)
    folder = folder_for("story", rep, src.name, {
        "head": HEAD, "first": FIRST, "next": NEXT, "rest": REST, "built": BUILT, "reply": REPLY,
        "review_first": REVIEW_FIRST, "review_next": REVIEW_NEXT, "follow": stage1.FOLLOW_ASK, "future": more.FUTURE_ASK})
    first = [r["q"] for r in json.loads((src / "rows.json").read_text()) if r["round"] == 1][:LIMITS[1]]
    old = [r for r in json.loads((src / "calls.json").read_text()) if "round1" in (r.get("what") or "")]
    reused = {"what": "the stored panel run's first-round askers and merge",
              "cost_usd": round(sum(r["cost_usd"] for r in old), 4), "seconds": round(sum(r["wall_seconds"] for r in old), 1)}
    label, calls, rows, asked, stopped = f"s1-story-r{rep}", [], [], {"round1": first}, None
    try:
        for rnd in (1, 2, 3, 4, 5):
            limit = LIMITS[rnd]
            if rnd == 1:
                task = FIRST.format(limit=limit, questions=bullets(first))
            elif rnd == 2:  # the same five lenses, reading the proposal and the client's corrections
                merged, lists = stage1.round_of("panel", stage1.FOLLOW_ASK.format(limit=limit, transcript=story_md(rows)),
                                                limit, calls, "round2")
                asked["round2"] = [q["q"] for q in merged]
                task = NEXT.format(limit=limit, transcript=story_md(rows), questions=bullets(asked["round2"]))
            elif rnd == 3:
                value, recs = c.ask_json(stage1.base("", limit) + "\n" + more.FUTURE_ASK.format(
                    limit=limit, transcript=story_md(rows)), stage1.ASKER, what=f"{label}-future")
                calls += recs
                asked["round3"] = stage1.strings(value, limit)
                task = NEXT.format(limit=limit, transcript=story_md(rows), questions=bullets(asked["round3"]))
            else:
                task = (REST if rnd == 4 else BUILT).format(limit=limit, transcript=story_md(rows))
            if rnd in (2, 3) and not asked[f"round{rnd}"]:
                continue
            sentences, parts = write(task, limit, calls, f"{label}-round{rnd}")
            if not sentences:
                if rnd == 1:
                    raise RuntimeError("the writer returned no proposal")
                continue
            rows += review(sentences, parts, rows, rnd, calls, f"{label}-round{rnd}", rnd == 1)
    except (c.CapReached, RuntimeError) as e:
        stopped = str(e)
    folder.write("questions-not-sent.json", asked)
    folder.write("proposal.md", proposal_md(rows))
    return finish(folder, "story", rep, rows, calls, reused, stopped)


def run_story_ask(rep):
    c.room(EST["story_ask"])
    base = finished("story", rep)
    if not base:
        raise RuntimeError(f"story repeat {rep} has not finished, so story_ask repeat {rep} cannot start")
    old = json.loads((base / "summary.json").read_text())
    folder = folder_for("story_ask", rep, base.name, {"ask": STORY_ASK})
    rows, calls, stopped = json.loads((base / "rows.json").read_text()), [], None
    label = f"s1-story_ask-r{rep}"
    try:
        value, recs = c.ask_json(stage1.base("", ASK) + "\n" + STORY_ASK.format(limit=ASK, transcript=story_md(rows)),
                                 stage1.ASKER, what=f"{label}-ask")
        calls += recs
        questions = stage1.strings(value, ASK)
        answers, recs = answerer.answer(questions, [(r["q"], r["a"]) for r in rows], "strict", f"{label}-answer")
        calls += recs
        new = close.marked(list(zip(questions, answers)), 6, len(rows), calls, label)
        for r in new:
            r.update(round_no=6, kind="question", part="question")
        rows += new
    except c.CapReached as e:
        stopped = str(e)
    folder.write("proposal.md", proposal_md(rows))
    return finish(folder, "story_ask", rep, rows, calls,
                  {"what": f"all of {base.name}", "cost_usd": old["cost_usd"], "seconds": old["seconds"]}, stopped)


RUN = {"panelboth_ask": run_both, "story": run_story, "story_ask": run_story_ask}


def story_then_ask(rep):
    s = finished("story", rep)
    s = json.loads((s / "summary.json").read_text()) if s else run_story(rep)
    if s.get("complete") and not finished("story_ask", rep):
        a = run_story_ask(rep)
        o.say(f"done story_ask r{rep}: " + json.dumps({k: a.get(k) for k in ("complete", "surfaced_all", "cost_usd")}))
    return s


def main():
    assert c.EXP == "S1", "run with BENCH_EXP=S1"
    if len(sys.argv) == 3:
        s = RUN[sys.argv[1]](int(sys.argv[2]))
        print(json.dumps({k: v for k, v in s.items() if k not in ("surfaced_top20_ids", "rounds")}))
        return
    subprocess.Popen(["caffeinate", "-i", "-s", "-w", str(os.getpid())])
    if o.STATUS.exists():
        o.notes += [ln[2:] for ln in o.STATUS.read_text().splitlines() if ln.startswith("- ")]
    o.say(f"S1 (story-first proposal, asking only) started at commit {c.frozen_commit()[:10]}; cap ${c.CAP:.0f}, spent ${c.spent():.2f}")
    jobs = []
    for r in REPS:
        if not finished("panelboth_ask", r):
            jobs.append((f"panelboth_ask r{r}", EST["panelboth_ask"], lambda r=r: run_both(r)))
        if not (finished("story", r) and finished("story_ask", r)):
            jobs.append((f"story r{r} (then story_ask)", EST["story"] + EST["story_ask"], lambda r=r: story_then_ask(r)))
    o.many(jobs, width=4)
    o.say(f"S1 finished; spent ${c.spent():.2f}")
    with c.locked():
        c.sh("git", "add", "--", str(o.STATUS))
        c.sh("git", "-c", "user.name=bench", "-c", "user.email=bench@example.invalid", "commit", "-qm",
             "ch2: S1 status", "--", str(o.STATUS))


if __name__ == "__main__":
    main()
