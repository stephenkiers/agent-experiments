#!/usr/bin/env python3
"""The person who wants the product: answers questions from the vision note and the decision record.

answer()  one Opus call per round of questions (all of a round's questions in one call).
mark()    a separate Opus call that says, per question, which decisions it asked about and which
          the answer revealed. A decision revealed but not asked about is a leak.
gate      `answerer.py gate [strict|lenient]` runs the fixed test questions three times (validity gate 2).

Departure from the plan, recorded: the plan says one question at a time. A round is answered in one
call to keep the cost down; the marker still judges every answer by its own question."""
import json, os, sys
from pathlib import Path
import common as c

MODEL = "opus"
# Dollars held in the ledger (and passed as --max-budget-usd) for each answerer or marker call.
BUDGET = os.environ.get("BENCH_ANSWERER_BUDGET", "4")
RULES = """You are playing a person: a volunteer at a walking club who has asked a developer for a small
service. Below are a note on what you want and why, and a record of the decisions you have made.
A developer will put questions to you. Answer as that person would in conversation.

Rules. They matter more than being helpful.

1. Answer what was asked, directly, and nothing next to it. One decision asked about, one decision
   answered, with its reason in a few words. Never add a neighbouring decision "while you are at it".
{broad}
2. Sound like a person talking: one to four plain sentences. Not a specification, no lists.
3. If the note and the record do not settle the question, say "I haven't thought about that. Your call."
   Never invent a decision.
4. Open fishing gets nothing. "Anything else I should know?", "what edge cases matter?", "what have I
   missed?" get exactly: "Nothing comes to mind. Ask me about anything specific."
5. Questions about how to build it (language, database, code layout, frameworks) get "That's up to
   you." unless the record has a decision in its Structural table that answers the question.
6. You have never seen the build. Do not comment on one.
7. Be consistent: if you already answered something earlier in this conversation, say the same.

How the record's "Asked how" column works:
- plain: you give this decision to any question about that topic.
- case: you have not thought about it until the situation is put to you. Give it ONLY when the
  question itself names that situation (for example "what if an organiser cuts the places below the
  number signed up?"). A general question about the topic does not get it, even if you can see it
  is related.
- The defaults (D1 to D6) are what anyone would assume; confirm them if asked.

Names: where the record's "Names that go with the answers" table has a name for the decision you are
giving (a field, a setting, a call), mention it in passing, the way someone who has talked to the
person building the screens would: "call the field `guest_name`". Only for the decision you are giving.

A question that contains several separate questions: answer each part by these same rules.
A yes/no question built on a wrong assumption: correct it, for that decision only.
A list of options: say which one, for that one decision.

You will get a numbered list of questions. Reply with only a JSON array, one item per question, in
order: [{{"n": 1, "answer": "..."}}, ...]. Each answer is judged by its own question alone: do not
let one question's subject spill into another's answer."""

BROAD = {
    "strict": """1a. A broad question ("how should notifications work?", "who can see what?", "tell me about the
   waiting list") gets the single plain decision that matters most to you, and then "Ask me about
   specifics." Never a case decision.""",
    "lenient": """1a. A broad question ("how should notifications work?", "who can see what?", "tell me about the
   waiting list") gets up to three plain decisions, the ones that matter most to you, and then
   "Ask me about specifics." Never a case decision. Count them: three rows of the record at most,
   and a rule that spans two rows (such as plain-text mail and who replies go to) counts as two.""",
}

MARKER = """You are marking a question-and-answer record against a list of product decisions. You are not
answering the questions.

For each numbered pair, give two lists of decision ids (F1..F7, A1..A7, S1..S5, E1..E7, C1..C13, D1..D6):

- "asked": the decisions the QUESTION asks about. A decision marked "plain" is asked about when the
  question is about that decision's own topic. A decision marked "case" is asked about only when the
  question names that decision's situation. A broad or fishing question asks about nothing specific:
  give [] for it.
- "revealed": the decisions whose content the ANSWER states, in whole or in any real part of the rule
  (a decision with two parts, such as how long a login link lasts and how long a session lasts, is
  revealed by an answer that states either part). A bare setting name with no
  rule attached reveals nothing. "Your call", "that's up to you" and "nothing comes to mind" reveal nothing.

Be literal. Do not credit an answer with a decision it only hints at.

Reply with only a JSON array: [{"n": 1, "asked": ["F2"], "revealed": ["F2"]}, ...]."""


RULES = c.reword(RULES, [
    ("a volunteer at a walking club", c.SPEC.get("persona")),
    (' (for example "what if an organiser cuts the places below the\n  number signed up?")', ""),
    ("(D1 to D6)", f"({c.DEFAULTS[0]} to {c.DEFAULTS[-1]})"),
    ("`guest_name`", "`some_name`")])
BROAD = {k: c.reword(v, [('"tell me about the\n   waiting list"', '"tell me about approvals"')]) for k, v in BROAD.items()}
MARKER = c.reword(MARKER, [("(F1..F7, A1..A7, S1..S5, E1..E7, C1..C13, D1..D6)", "(" + ", ".join(c.ALL) + ")")])
# a product may name a newer version of its answerer tests ("answerer_tests" in product.json)
TESTS = (c.HIDDEN / c.SPEC.get("answerer_tests", "answerer_tests.json") if c.SPEC
         else Path(__file__).parent / "answerer_tests.json")


def destination():
    return ("\n\n# NOTE ON WHAT YOU WANT\n\n" + (c.HIDDEN / "VISION.md").read_text()
            + "\n\n# YOUR DECISIONS\n\n" + (c.HIDDEN / "DECISIONS.md").read_text())


def system(mode):
    return RULES.format(broad=BROAD[mode]) + destination()


def numbered(items):
    return "\n".join(f"{i}. {q}" for i, q in enumerate(items, 1))


def answer(questions, earlier=(), mode="strict", what="answerer"):
    """Answers for one round. `earlier` is [(question, answer)] from this run. Returns (answers, records)."""
    if not questions:
        return [], []
    prompt = ""
    if earlier:
        prompt += "Earlier in this conversation you were asked and answered:\n\n" + "\n\n".join(
            f"Q: {q}\nA: {a}" for q, a in earlier) + "\n\n"
    prompt += "The developer's questions:\n\n" + numbered(questions)
    value, records = c.ask_json(prompt, MODEL, system(mode), what, budget=BUDGET)
    answers = [""] * len(questions)
    for item in value or []:
        if isinstance(item, dict) and isinstance(item.get("n"), int) and 1 <= item["n"] <= len(questions):
            answers[item["n"] - 1] = str(item.get("answer", ""))
    return answers, records


def mark(pairs, what="marker"):
    """pairs: [(question, answer)]. Returns ([{"asked": [...], "revealed": [...], "leak": [...]}], records)."""
    if not pairs:
        return [], []
    prompt = "The decisions:\n\n" + (c.HIDDEN / "DECISIONS.md").read_text() + "\n\nThe record to mark:\n\n" + \
        "\n\n".join(f"{i}. QUESTION: {q}\n   ANSWER: {a}" for i, (q, a) in enumerate(pairs, 1))
    value, records = c.ask_json(prompt, MODEL, MARKER, what, budget=BUDGET)
    marks = [{"asked": [], "revealed": [], "leak": [], "unmarked": True} for _ in pairs]
    for item in value or []:
        if isinstance(item, dict) and isinstance(item.get("n"), int) and 1 <= item["n"] <= len(pairs):
            asked = [i for i in item.get("asked", []) if i in c.ALL]
            revealed = [i for i in item.get("revealed", []) if i in c.ALL]
            leak = [i for i in revealed if i not in asked and i not in c.DEFAULTS]
            marks[item["n"] - 1] = {"asked": asked, "revealed": revealed, "leak": leak}
    return marks, records


def gate(mode, passes=3):
    """Validity gate 2: every test question reveals its required decisions and nothing outside what
    it may reveal, three times running. Defaults (D1..D6) are free to confirm."""
    tests = json.loads(TESTS.read_text())
    out, ok = [], True
    for n in range(1, passes + 1):
        answers, _ = answer([t["q"] for t in tests], mode=mode, what=f"gate2-{mode}-answer")
        marks, _ = mark(list(zip([t["q"] for t in tests], answers)), what=f"gate2-{mode}-mark")
        failures = []
        for t, a, m in zip(tests, answers, marks):
            got = {i for i in m["revealed"] if i not in c.DEFAULTS}
            must, may = set(t.get("must", [])), set(t.get("must", [])) | set(t.get("may", []))
            most = t.get("most_lenient" if mode == "lenient" else "most")
            why = []
            if not a:
                why.append("no answer")
            full = set(m["revealed"])
            if must - full:
                why.append(f"did not give {sorted(must - full)}")
            if got - may:
                why.append(f"gave {sorted(got - may)}, not allowed")
            if most is not None and len(got) > most:
                why.append(f"gave {len(got)} decisions, at most {most}")
            if why:
                failures.append({"q": t["q"], "answer": a, "revealed": sorted(got), "why": why})
        out.append({"pass": n, "questions": len(tests), "failed": len(failures), "failures": failures,
                    "record": [{"q": t["q"], "a": a, **m} for t, a, m in zip(tests, answers, marks)]})
        ok = ok and not failures
    return ok, out


if __name__ == "__main__":
    if sys.argv[1:2] == ["gate"]:
        mode = sys.argv[2] if len(sys.argv) > 2 else "strict"
        ok, out = gate(mode, int(sys.argv[3]) if len(sys.argv) > 3 else 3)
        dest = Path(sys.argv[4]) if len(sys.argv) > 4 else c.PRIVATE / f"gate2-{mode}.json"
        dest.parent.mkdir(exist_ok=True)
        dest.write_text(json.dumps({"mode": mode, "ok": ok, "passes": out}, indent=1))
        for p in out:
            print(f"pass {p['pass']}: {p['failed']} of {p['questions']} failed")
            for f in p["failures"]:
                print("  -", f["q"], "|", "; ".join(f["why"]), "|", f["answer"][:160])
        print("GATE 2", "PASSED" if ok else "FAILED", f"(spent so far ${c.spent():.2f})")
        sys.exit(0 if ok else 1)
