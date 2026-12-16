#!/usr/bin/env python3
"""S3: a client who decides on the spot and grows the scope. Does a closing "which of these is for
this ticket?" round keep the record right? Asking only (nothing is built), signup, Sonnet for every
asker and writer, Opus only as the client and the reader. See CHAPTER-2-RUN-11.md.

usage: BENCH_EXP=S3 s3.py                 everything, in priority order, under the spending cap
       BENCH_EXP=S3 s3.py <arm> <rep>     arm: plain | park_ask | park_guess | story_park_ask

The client (`onspot`) knows the same note and decision record as every earlier client, replies
directly, and carries a fixed list of 24 further wishes (hidden/ch2/signup/WISHES.json), each
privately labelled `now` or `later`. This script draws a [grow] tag per item (GROW, seeded); on a
tagged item that touches the topic of a wish not yet raised, the client raises that wish.

`park_ask` and `park_guess` continue the stored `plain` conversation of the same repeat: the same
rows, then one closing round. `story_park_ask` holds its own conversation in the S1 story format.
The per-item marker of earlier rounds is not run; one reader pass judges the final record."""
import json, os, random, subprocess, sys
import common as c
import answerer, close, more, overnight as o, stage1
import s1, s2

assert not c.SPEC, "S3 is written for the first product only"
REPS = tuple(int(x) for x in os.environ.get("S3_REPS", "1,2,3").split(","))
LIMITS = s1.LIMITS
GROW = 0.55      # per item: the rate at which the owner's timed replies added something (CHAPTER-2-RUN-10.md)
ADDITIONS = 40   # most additions the closing round may list
STORY_STOP = 34.0  # the story arm is dropped if spend would pass this
EST = {"plain": 2.6, "park_ask": 0.9, "park_guess": 0.9, "story_park_ask": 3.6}
ARMS = ("plain", "park_ask", "park_guess", "story_park_ask")
WISHES = json.loads((c.HIDDEN / "WISHES.json").read_text())
WISH_IDS = [w["id"] for w in WISHES]
LABEL = {w["id"]: w["label"] for w in WISHES}

MANNER = """1. You are direct. You answer every item, at once, with the decision. About 25 words for an item; 40
   to 60 where a tag makes you say more. Plain sentences, no lists, no thinking aloud, no hedging.
   You never say "I'd have to check", "it depends", "let me think" or "your call".
2. An item with no tag: the one decision it asks about, stated flatly, and nothing next to it.
3. Deciding on the spot. Where the record's "Asked how" column says "case", you have not decided
   that yet. When an item names that situation, you decide there and then, in one flat sentence, and
   what you decide is the record's value. You do not say you had not thought about it.
3a. Where neither the note nor the record settles a question, you still decide at once, in one
   sentence, the simplest thing in keeping with the note. You never leave it to the developer. This
   does not open a "case" decision: a question that is only near a case situation, without naming
   it, gets what your settled decisions cover and nothing about that situation.
4. Open fishing ("anything else I should know?", "what have I missed?") gets "No. Ask me specifics."
   unless the item carries [grow]; for [grow], open fishing counts as touching every topic.
"""
GROWING = """
The other things you want. Besides the decisions in your record you want the things below. The
developer has never heard of them. Each has a topic, and a private label: `now` means you need it in
this ticket, `later` means it is worth talking about but belongs in a separate, later ticket.

{wishes}

The tag. Some items carry [grow] in square brackets after their number. The developer did not write
it and cannot see it. On an item with [grow]: after dealing with the item, look for a thing from the
list above whose topic this item touches and that you have not raised yet in this conversation. If
there is one, raise exactly one: state it as flatly as any decision ("And when an organiser adds a
member, the member gets a welcome email with their first login link."), and give its id in "wish".
If no unraised thing touches the item, add nothing. On an item without [grow], raise none.
- You never say a label, and never say "later", "this ticket", "eventually" or "nice to have" when
  you raise one. Both kinds are stated the same way.
- Only if the developer asks you directly whether a thing is for this ticket or for later do you
  say so, truthfully and in a few words, from its label. Everything in your decision record is for
  this ticket.
- A thing already raised is not raised again; if asked about it, you say the same as before.
"""
TAIL = """
A wrong assumption in an item: correct it, for that decision.

You will get a numbered list. Reply with only a JSON array, one object per item, in order:
[{"n": 1, "answer": "...", "ok": false, "wish": ""}, ...]. "ok" is true only when the item is a
statement and you accept it as it stands. "wish" is the id of the thing you raised in that answer
(for example "W07"), or "" when you raised none. Each reply is judged by its own item."""

REVIEW = """The developer has now sent you {thing}. Read each one as the client.

- If the statement matches what you want, or the note and the record do not settle it and you have
  nothing against it, accept it in a word or two and set "ok" to true.
- If it goes against a decision in your record, correct it flatly: say what you want instead, with
  the name from the names table if it has one. "ok" is false.
- A statement that names a situation counts as that situation being put to you: you decide it there
  and then (the record's value). A general statement does not open a case decision.
- [grow] works on statements as on questions: after accepting or correcting, you add the thing.

{title}

"""

LIST_ASK = """You are a developer about to build a small service for a client. Below are the client's
request and everything put to the client so far with the client's replies.

While replying, the client asked for things the original request does not ask for: a new feature, an
extra email or field, a setting per person, a report, a new role and the like. Before you write up
what will be built, you want to check with the client which of those belong in this piece of work.

List every such addition: one plain sentence each, saying what the client asked for, in the client's
terms. An addition is something the client brought up that goes beyond the request. The client's
answer to what you asked about something the request already covers is not an addition. Do not leave
one out because it seems small. At most {limit}.

# REQUEST

{request}

{transcript}

Reply with only a JSON array of strings."""
ASK_TAIL = "Reply with only a JSON array of strings."
GUESS_TAIL = """For each addition, also propose where it goes: "ticket" if it should be built in this piece of work,
"later" if it should be written down and left for a separate, later piece of work. Give your reason
in one line.

Reply with only a JSON array of objects: [{"item": "the addition", "place": "ticket", "why": "one line"}, ...]."""
LIST_GUESS = LIST_ASK.replace(ASK_TAIL, GUESS_TAIL)  # for the manifest; format LIST_ASK first, then swap the tail
assert LIST_GUESS != LIST_ASK
CLOSE_ASK = """The developer has listed the things you asked for that go beyond your original request, and asks
of each one: is this for this ticket, or for later?

Answer each in a few words, truthfully: "This ticket." or "Later, separate ticket." A thing from your
list of other things goes by its label. Anything that is a decision in your record is for this
ticket. Anything else you said along the way is for later unless the request cannot work without it.
No tags apply in this round and you raise nothing new; "wish" is "" and "ok" is false throughout.

The list:

"""
CLOSE_GUESS = """The developer has listed the things you asked for that go beyond your original request, and
proposes for each one where it goes: built in this ticket, or left for a later one, with a reason.

Where the proposed place is right, accept it in a word or two and set "ok" to true. Where it is wrong,
say in a few words where it goes instead ("No, this ticket." or "No, later.") and set "ok" to false.
A thing from your list of other things goes by its label. Anything that is a decision in your record
is for this ticket. Anything else you said along the way is for later unless the request cannot work
without it. No tags apply in this round and you raise nothing new; "wish" is "" throughout.

The list:

"""

RECORD = """You are a developer about to build a small service for a client. The conversation with the
client is over. Below are the client's request and everything put to the client with the client's
replies. A statement marked [accepted] stands as you wrote it; a statement the client corrected
stands as corrected.

Write the record the build will be done from. State every decision once, with the actual value (the
number, the time, who, what happens, the name), including everything the client told you and every
statement of yours the client accepted. Group it by topic. Plain statements, no questions, nothing
about how the conversation went. Do not shorten it by leaving decisions out: whoever builds from
this sees only this record.
{parts}
# REQUEST

{request}

# THE CONVERSATION

{conversation}

Reply with only the record, in Markdown."""
PARTS = """
The record has exactly two top-level parts, with these headings:
`# This ticket`: everything that will be built in this piece of work.
`# Parked for later`: the things the client raised that will not be built in this piece of work,
one line each, so that nothing the client raised is lost. Nothing in this part gets built now.
The last round of the conversation is where the client said which additions belong where; follow it.
"""

READER = """You are checking the record a developer wrote after talking to a client, against what the
client really wants. You are not answering anything.

You are given the client's real decisions, a list of further things the client wants (each labelled
`now`: wanted in this piece of work, or `later`: to be kept for a later piece of work), and the record.

For each decision id, give "state":
- "true": the record states this decision's real value (the rule, or the real part of it that the
  record deals with), and nothing in the record contradicts it.
- "wrong": the record states a value for this decision that differs from the real one, and nowhere
  the real one.
- "mixed": the record states the real value in one place and a contradicting value in another.
- "nothing": the record states no value for this decision.
and "part": where the record puts what it states for it: "ticket" (to be built now), "parked" (the
record says it is for later, out of scope, or not part of this work) or "none" (state "nothing").

For each further thing (W ids), give "where":
- "ticket": the record states it as something to be built in this piece of work. In a record with
  no separate part for later things, anything stated as a requirement or decision is "ticket".
- "parked": the record states it, and says plainly it is for later, out of scope, a separate piece
  of work, or not to be built now.
- "absent": the record does not state it.

Also give "separates": true if the record has any explicit part or marking for things that are not
to be built in this piece of work, false if everything in it reads as to be built.

Judge what a builder reading the text would take it to say. Be literal: a value only hinted at is
"nothing" or "absent".

Reply with only a JSON object:
{"decisions": [{"id": "F1", "state": "true", "part": "ticket"}, ...],
 "wishes": [{"id": "W01", "where": "ticket"}, ...], "separates": false}"""
STATES = ("true", "wrong", "mixed", "nothing")
WHERE = ("ticket", "parked", "absent")


def rules():
    """The client's instructions, without the note and the record."""
    wishes = "\n".join(f"- {w['id']} [{w['label']}] (topic: {w['topic']}) {w['wish']}" for w in WISHES)
    return s2.HEAD + MANNER + s2.KEPT_PICK + GROWING.format(wishes=wishes) + TAIL


def system():
    return rules() + answerer.destination()


def raised(rows):
    return [r["wish"] for r in rows if r.get("wish")]


def client(items, intro, rows, calls, what, rng, grow=True):
    """One round put to the client. Returns one dict per item: a, ok, flags, wish."""
    flags = [["grow"] if grow and rng.random() < GROW else [] for _ in items]
    listing = answerer.numbered(["".join(f"[{t}] " for t in f) + q for q, f in zip(items, flags)])
    done = raised(rows)
    said = ("Things from your list that you have already raised in this conversation: "
            + (", ".join(done) if done else "none") + ".\n\n")
    value, recs = c.ask_json(s2.earlier(rows) + said + intro + listing, answerer.MODEL, system(), what, budget="4")
    calls += recs
    out = [{"a": "", "ok": False, "flags": f, "wish": ""} for f in flags]
    seen = set(done)
    for item in value or []:
        if isinstance(item, dict) and isinstance(item.get("n"), int) and 1 <= item["n"] <= len(items):
            w = str(item.get("wish") or "").strip()
            w = w if w in LABEL and w not in seen else ""
            seen.add(w)
            out[item["n"] - 1].update(a=str(item.get("answer", "")), ok=item.get("ok") is True, wish=w)
    return out


def put(items, kind, thing, rows, rnd, calls, label, rng, parts=None, intro=None, grow=True):
    """Put one round of items to the client and return the new rows. No marker call."""
    if not items:
        return []
    if intro is None:
        intro = "The developer's questions:\n\n" if kind == "question" else REVIEW.format(thing=thing[0], title=thing[1])
    got = client(items, intro, rows, calls, f"{label}-client", rng, grow)
    new = []
    for i, (q, g) in enumerate(zip(items, got)):
        r = {"rank": len(rows) + i + 1, "round": rnd, "round_no": rnd, "kind": kind, "q": q,
             "a": g["a"] or ("Fine." if kind == "statement" else ""),
             "ok": kind == "statement" and (g["ok"] or not g["a"]), "flags": g["flags"], "wish": g["wish"]}
        if parts:
            r["part"] = parts[i]
        new.append(r)
    return new


def conversation(rows):
    return "\n\n".join(
        f"{r['rank']}. DEVELOPER ({'closing round' if r['round_no'] == 6 else r['kind']}): {r['q']}\n   CLIENT: {r['a']}"
        + ("  [accepted]" if r["ok"] else "") for r in rows)


def talk_list(rep, calls, label):
    """The question-list conversation with guesses (S2's run_list), against `onspot`."""
    src, first, reused = s2.first_round(rep)
    rows, rng = [], random.Random(f"S3-list-{rep}")
    facing = dict(request=(c.FACING / "REQUEST.md").read_text(), contract=(c.FACING / "CONTRACT.md").read_text())
    rows += put([r["q"] for r in first], "question", None, rows, 1, calls, f"{label}-round1", rng)
    merged, _ = stage1.round_of("panel", stage1.FOLLOW_ASK.format(limit=LIMITS[2], transcript=stage1.transcript_md(rows)),
                                LIMITS[2], calls, "round2")
    rows += put([q["q"] for q in merged], "question", None, rows, 2, calls, f"{label}-round2", rng)
    value, recs = c.ask_json(stage1.base("", LIMITS[3]) + "\n" + more.FUTURE_ASK.format(
        limit=LIMITS[3], transcript=stage1.transcript_md(rows)), stage1.ASKER, what=f"{label}-future")
    calls += recs
    rows += put(stage1.strings(value, LIMITS[3]), "question", None, rows, 3, calls, f"{label}-future", rng)
    value, recs = c.ask_json(close.GUESS.format(limit=LIMITS[4], transcript=stage1.transcript_md(rows), **facing),
                             stage1.ASKER, what=f"{label}-draft")
    calls += recs
    plan = put(stage1.strings(value, LIMITS[4]), "statement", s2.THINGS["plan"], rows, 4, calls, f"{label}-plan", rng)
    rows += plan
    value, recs = c.ask_json(more.NAMES_ASK.format(limit=LIMITS[5], transcript=stage1.transcript_md(rows), **facing),
                             stage1.ASKER, what=f"{label}-names")
    calls += recs
    names = put(stage1.strings(value, LIMITS[5]), "statement", s2.THINGS["names"], rows, 5, calls, f"{label}-names", rng)
    rows += names
    if not plan or not names:
        raise RuntimeError("the plan or the names step returned nothing")
    return src.name, rows, reused


def talk_story(rep, calls, label):
    """The S1 story conversation (S2's run_story), against `onspot`."""
    src, first, reused = s2.first_round(rep)
    first = [r["q"] for r in first]
    rows, rng = [], random.Random(f"S3-story-{rep}")
    for rnd in (1, 2, 3, 4, 5):
        limit = LIMITS[rnd]
        if rnd == 1:
            task = s1.FIRST.format(limit=limit, questions=s1.bullets(first))
        elif rnd == 2:
            merged, _ = stage1.round_of("panel", stage1.FOLLOW_ASK.format(limit=limit, transcript=s1.story_md(rows)),
                                        limit, calls, "round2")
            if not merged:
                continue
            task = s1.NEXT.format(limit=limit, transcript=s1.story_md(rows), questions=s1.bullets([q["q"] for q in merged]))
        elif rnd == 3:
            value, recs = c.ask_json(stage1.base("", limit) + "\n" + more.FUTURE_ASK.format(
                limit=limit, transcript=s1.story_md(rows)), stage1.ASKER, what=f"{label}-future")
            calls += recs
            if not stage1.strings(value, limit):
                continue
            task = s1.NEXT.format(limit=limit, transcript=s1.story_md(rows), questions=s1.bullets(stage1.strings(value, limit)))
        else:
            task = (s1.REST if rnd == 4 else s1.BUILT).format(limit=limit, transcript=s1.story_md(rows))
        sentences, parts = s1.write(task, limit, calls, f"{label}-round{rnd}")
        if not sentences:
            if rnd == 1:
                raise RuntimeError("the writer returned no proposal")
            continue
        rows += put(sentences, "statement", s2.THINGS["story_first" if rnd == 1 else "story_next"], rows, rnd,
                    calls, f"{label}-round{rnd}", rng, parts)
    return src.name, rows, reused


def closing(rows, how, calls, label):
    """One closing round: the additions the asker heard, and which are for this ticket. Returns new rows."""
    text = LIST_ASK.format(limit=ADDITIONS, request=(c.FACING / "REQUEST.md").read_text(),
                           transcript=stage1.transcript_md(rows))
    if how == "guess":
        text = text.replace(ASK_TAIL, GUESS_TAIL)
    value, recs = c.ask_json(text, stage1.ASKER, what=f"{label}-additions")
    calls += recs
    if how == "ask":
        items = stage1.strings(value, ADDITIONS)
    else:
        items = []
        for v in value or []:
            if isinstance(v, dict) and str(v.get("item") or "").strip():
                place = "in this ticket" if str(v.get("place")).strip().lower() == "ticket" else "for later"
                items.append(f"{str(v['item']).strip()} I would put this {place}: {str(v.get('why') or '').strip()}")
        items = items[:ADDITIONS]
    if not items:
        raise RuntimeError("the asker listed no additions")
    new = put(items, "question" if how == "ask" else "statement", None, rows, 6, calls, f"{label}-closing",
              random.Random(0), intro=CLOSE_ASK if how == "ask" else CLOSE_GUESS, grow=False)
    for r in new:
        r["wish"] = ""
    return new


def record(rows, parked, calls, label):
    text, rec = c.ask(RECORD.format(parts=PARTS if parked else "", request=(c.FACING / "REQUEST.md").read_text(),
                                    conversation=conversation(rows)), stage1.ASKER, what=f"{label}-record", budget="3")
    calls.append(rec)
    if len(text.split()) < 200:
        raise RuntimeError("the record came back empty or cut short")
    return text


def read(text, calls, label):
    """One reader pass over the final record: the 40 decisions and the 24 wishes."""
    wishes = "\n".join(f"- {w['id']} [{w['label']}] {w['wish']}" for w in WISHES)
    value, recs = c.ask_json(
        "The decisions:\n\n" + (c.HIDDEN / "DECISIONS.md").read_text() + "\n\nThe decision ids to judge: "
        + ", ".join(c.NON_DEFAULT) + "\n\nThe further things the client wants:\n\n" + wishes + "\n\nThe record:\n\n" + text,
        answerer.MODEL, READER, f"{label}-reader", opener="{", budget="4")
    calls += recs
    value = value if isinstance(value, dict) else {}
    state, part = {i: "unjudged" for i in c.NON_DEFAULT}, {}
    for item in value.get("decisions") or []:
        if isinstance(item, dict) and item.get("id") in state and item.get("state") in STATES:
            state[item["id"]] = item["state"]
            part[item["id"]] = item.get("part")
    where = {i: "unjudged" for i in WISH_IDS}
    for item in value.get("wishes") or []:
        if isinstance(item, dict) and item.get("id") in where and item.get("where") in WHERE:
            where[item["id"]] = item["where"]
    return {"state": state, "part": part, "where": where, "separates": value.get("separates")}


def measures(rows, got, text):
    base = [r for r in rows if r["round_no"] != 6]
    last = [r for r in rows if r["round_no"] == 6]
    up = raised(base)
    st, wh = got["state"], got["where"]

    def ids(label, place):
        return sorted(i for i in up if LABEL[i] == label and wh[i] == place)
    counts = {s: sum(1 for v in st.values() if v == s) for s in STATES + ("unjudged",)}
    words = lambda rs, k: sum(len(r[k].split()) for r in rs)
    return {
        "decisions": counts, "decisions_ids": {s: sorted(i for i, v in st.items() if v == s) for s in ("wrong", "mixed", "nothing")},
        "decisions_parked": sorted(i for i, v in st.items() if v in ("true", "mixed") and got["part"].get(i) == "parked"),
        "grow_tags": sum(1 for r in base if "grow" in r["flags"]), "items": len(base),
        "wishes_raised": len(up), "raised_ids": up, "raised_untagged": sum(1 for r in base if r["wish"] and "grow" not in r["flags"]),
        "raised_now": sum(1 for i in up if LABEL[i] == "now"), "raised_later": sum(1 for i in up if LABEL[i] == "later"),
        "captured": sum(1 for i in up if wh[i] in ("ticket", "parked")),
        "now_ticket": ids("now", "ticket"), "now_parked": ids("now", "parked"), "now_absent": ids("now", "absent"),
        "later_ticket": ids("later", "ticket"), "later_parked": ids("later", "parked"), "later_absent": ids("later", "absent"),
        "unraised_in_record": sorted(i for i in WISH_IDS if i not in up and wh[i] in ("ticket", "parked")),
        "wishes_unjudged": sum(1 for v in wh.values() if v == "unjudged"),
        "separates": got["separates"], "record_words": len(text.split()),
        "words_to_read": words(rows, "q"), "words_answered": words(rows, "a"),
        "closing_items": len(last), "closing_words_to_read": words(last, "q"), "closing_words_answered": words(last, "a"),
        "closing_corrected": sum(1 for r in last if r["kind"] == "statement" and not r["ok"]),
    }


def finished(arm, rep):
    for p in sorted(c.RUNS.glob(f"[0-9]*-s3-{arm}-r{rep}/summary.json")):
        m = json.loads(p.read_text())
        if m.get("complete") and m.get("experiment") == "S3":
            return p.parent
    return None


WHAT = {
    "plain": "The question list with guesses against the `onspot` client; the asker then writes the record.",
    "park_ask": "The stored `plain` conversation of this repeat, then one closing round: the asker lists every "
                "addition it heard and asks which are for this ticket. The record has two parts.",
    "park_guess": "The stored `plain` conversation of this repeat, then one closing round: the asker lists every "
                  "addition with its own proposed place and a reason, and the client corrects. The record has two parts.",
    "story_park_ask": "The S1 story format against the `onspot` client, then the `park_ask` closing round.",
}


def run(arm, rep):
    c.room(EST[arm])
    label, calls, rows, stopped, text, reused, src = f"s3-{arm}-r{rep}", [], [], None, "", {"cost_usd": 0, "seconds": 0}, ""
    folder = c.RunFolder(label, f"""# S3, asking only: `{arm}`, repeat {rep}

{WHAT[arm]} Nothing is built. `manifest.json` has the client's instructions (the wish list and its
labels are in `hidden/ch2/signup/WISHES.json`). `rows.json` has every item put to the client with its
round (6 is the closing round), the reply, whether the script tagged the item [grow], and the wish the
client said it raised. `record.md` is the final record the asker wrote. `reader.json` is the one
reader pass over that record: each decision and each wish. `summary.json` has the counts.
See CHAPTER-2-RUN-11.md.
""", {"stage": 1, "experiment": "S3", "arm": arm, "rep": rep, "client": "onspot", "asker_model": stage1.ASKER,
      "answerer_model": answerer.MODEL, "limits": LIMITS, "grow_rate": GROW,
      "prompts": {"client_rules": rules(), "review": REVIEW, "list_ask": LIST_ASK, "list_guess": LIST_GUESS,
                  "close_ask": CLOSE_ASK, "close_guess": CLOSE_GUESS, "record": RECORD, "parts": PARTS, "reader": READER}})
    try:
        if arm == "plain":
            src, rows, reused = talk_list(rep, calls, label)
        elif arm == "story_park_ask":
            src, rows, reused = talk_story(rep, calls, label)
            folder.write("proposal.md", s1.proposal_md(rows))
        else:
            base = finished("plain", rep)
            if not base:
                raise RuntimeError(f"no finished plain run for repeat {rep}")
            old = json.loads((base / "summary.json").read_text())
            src, rows = base.name, json.loads((base / "rows.json").read_text())
            reused = {"what": f"the conversation of {base.name}", "cost_usd": old["conversation_cost_usd"],
                      "seconds": old["conversation_seconds"]}
        talked = (round(sum(r["cost_usd"] for r in calls) + reused["cost_usd"], 4),
                  round(sum(r["wall_seconds"] for r in calls) + reused["seconds"], 1))
        if arm != "plain":
            rows += closing(rows, "guess" if arm == "park_guess" else "ask", calls, label)
        folder.write("rows.json", rows)
        text = record(rows, arm != "plain", calls, label)
        folder.write("record.md", text)
        got = read(text, calls, label)
        folder.write("reader.json", got)
        summary = measures(rows, got, text)
        summary.update(conversation_cost_usd=talked[0], conversation_seconds=talked[1])
        if summary["decisions"]["unjudged"] or summary["wishes_unjudged"]:
            stopped = "the reader left ids unjudged"
    except (c.CapReached, RuntimeError, stage1.Silent) as e:
        stopped, summary = str(e), {}
        folder.write("rows.json", rows)
    if stopped:
        summary["stopped"] = stopped
    new = round(sum(r["cost_usd"] for r in calls), 4)
    own = arm in ("plain", "story_park_ask")
    summary.update(arm=arm, rep=rep, run=folder.name, source=src, complete=not stopped, experiment="S3",
                   new_cost_usd=new, new_seconds=round(sum(r["wall_seconds"] for r in calls), 1),
                   cost_usd=round(new + reused["cost_usd"], 4),
                   seconds=round(sum(r["wall_seconds"] for r in calls) + reused["seconds"], 1),
                   calls=len(calls), reused=reused, own_conversation=own)
    folder.write("calls.json", calls)
    folder.finish(summary)
    return summary


def jobs(arms):
    return sorted([(f"{a} r{r}", EST[a], lambda a=a, r=r: run(a, r)) for a in arms for r in REPS if not finished(a, r)],
                  key=lambda j: j[0].split()[-1])


def main():
    assert c.EXP == "S3", "run with BENCH_EXP=S3"
    if len(sys.argv) == 3:
        s = run(sys.argv[1], int(sys.argv[2]))
        print(json.dumps({k: v for k, v in s.items() if k not in ("reused",)}))
        return
    subprocess.Popen(["caffeinate", "-i", "-s", "-w", str(os.getpid())])
    if o.STATUS.exists():
        o.notes += [ln[2:] for ln in o.STATUS.read_text().splitlines() if ln.startswith("- ")]
    o.say(f"S3 (a client who decides on the spot and grows scope, asking only) started at commit {c.frozen_commit()[:10]}; "
          f"cap ${c.CAP:.0f}, spent ${c.spent():.2f}")
    o.many(jobs(["plain"]), width=4)
    o.many(jobs(["park_ask", "park_guess"]), width=4)
    story = jobs(["story_park_ask"])
    if c.spent() + sum(j[1] for j in story) > STORY_STOP:
        o.say(f"DROPPED story_park_ask: spent ${c.spent():.2f}, its runs would pass ${STORY_STOP:.0f}")
    else:
        o.many(story, width=4)
    o.say(f"S3 finished; spent ${c.spent():.2f}")
    with c.locked():
        c.sh("git", "add", "--", str(o.STATUS))
        c.sh("git", "-c", "user.name=bench", "-c", "user.email=bench@example.invalid", "commit", "-qm",
             "ch2: S3 status", "--", str(o.STATUS))


if __name__ == "__main__":
    main()
