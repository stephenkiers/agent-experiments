"""CHAIN1: the `experts` stream's panel (queue/tests/170-CHAIN1.md, "Arms"). Before a build ticket, a
Sonnet panel reads the ticket and the tree and writes PLAN.md for the builder.

The shape is round 5's strongest (`gapseat` in harness/ch2/stage1.py; FINDINGS.md rounds 3 and 5): four
one-line viewpoints working apart, then a fifth seat that reads the four and adds what they missed.
There the seats wrote questions for a client. Here nobody can be asked, so each seat writes what the
plan must get right, and one last call writes the plan from all of it.

In the `adr` form one more seat sits before that last call: it is given the text of docs/adr/ and the
points so far, and says where they break a record.

The four viewpoint seats and the gap seat can read a throwaway copy of the tree and can run nothing.
The consistency seat and the plan writer have no tools. Every call is ledgered and recorded apart
from the builder's."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import chainlib as k

# The first four of stage1.VIEWPOINTS (gapseat's four: all but the end user), word for word.
LENSES = {
    "product": "the product: what it should do, for whom, and which way each choice should go",
    "security and privacy": "security and privacy: who can see or do what, and what could be abused",
    "operations": "operations: running it day to day, failures, timing, data, and things going wrong",
    "design for change": "design for change: what is likely to change later and must be easy to change",
}
SEAT_ALLOWANCE = 1.0        # dollars, the most one seat may spend
POINTS = 12

BASE = """You are a software developer helping to plan one ticket of work on the project in this folder. Another developer will do the work from the plan. Nobody can be asked anything: where the ticket and the code leave something open, the plan has to decide it.
{view}
Read the code in this folder as far as you need. You can read files; you cannot change or run anything.

# The ticket

{ticket}

# What to write

{task}"""
ONE_VIEW = ("\nOthers are covering other angles. You look at this from one viewpoint only: {v}. Write only what "
            "that viewpoint needs.\n")
LENS_TASK = ("Write what the plan for this ticket must get right, most important first, at most {n} points, one or "
             "two sentences each. Reply with only the points, as a list.")
GAP_TASK = """Other developers have already written the points below for this ticket, each from their own viewpoint. Add the points that are missing from them. Do not repeat theirs.

# The other developers' points

{draft}

Write the missing points, most important first, at most {n}, one or two sentences each. Reply with only the points, as a list."""
CONSISTENCY = """A team is planning one ticket of work on a project. The project keeps decision records. Below are the ticket, the records as they stand, and the points the team wants the plan to get right.

Say where the points break a record or leave out something a record requires for this ticket, naming the record each time, and where the ticket itself changes a decision, so that its record must be rewritten. One or two sentences each, at most {n}. If nothing breaks a record, say so in one line. Reply with only that.

# The ticket

{ticket}

# The decision records

{records}

# The points

{draft}"""
MERGE = """A team has read one ticket of work and the project's code, and written the points below about what the plan must get right. Write the plan the developer will work from.

One page: at most 500 words. Plain numbered steps in the order to do them, each saying what to do and where, then a short list of the things most easily got wrong. Where the points disagree, choose. Nobody can be asked anything, so decide what is open and say what you decided. Leave out anything the ticket already says plainly. Reply with only the plan, in Markdown.

# The ticket

{ticket}

# The points

{draft}"""
CHECKED = "\n\n# A check of the points against the project's decision records\n\n{text}"

_width = k.Limit(4)


def lens_prompt(ticket, view):
    return BASE.format(view=ONE_VIEW.format(v=view), ticket=ticket.strip(), task=LENS_TASK.format(n=POINTS))


def gap_prompt(ticket, replies):
    return BASE.format(view="", ticket=ticket.strip(), task=GAP_TASK.format(draft=draft_of(replies), n=POINTS))


def draft_of(replies):
    return "\n\n".join(f"Developer {i}:\n{text.strip()}" for i, text in enumerate(replies, 1))


def plan(ticket, tree, records, out, tag, session=None, ask=None):
    """Run the panel for one ticket. `tree` is a throwaway copy of the code (outside this repository);
    `records` is the text of docs/adr/ for the `adr` form, None for `none`, where there is no
    consistency seat. Writes every call's record and the plan under `out`. Returns
    {"plan", "cost_usd", "wall_seconds", "turns", "calls", "seats"}."""
    session, ask, out = session or k.session, ask or k.ask, Path(out)
    calls = []

    def seat(name, prompt):
        with _width:
            row = session(tree, out / f"{name}.json", name, prompt, k.PANEL_MODEL, SEAT_ALLOWANCE, f"{tag}-{name}",
                          tools=k.READ_TOOLS, settings=k.c.SETTINGS)
        k.write(out / f"{name}.md", row["text"])
        calls.append({"seat": name, **{x: row[x] for x in ("cost_usd", "wall_seconds", "turns", "exit_code",
                                                            "missing_cost", "hit_budget")}})
        return row["text"]

    def call(name, prompt):
        text, rec = ask(prompt, k.PANEL_MODEL, f"{tag}-{name}")
        k.write(out / f"{name}.json", {**rec, "prompt": prompt})
        k.write(out / f"{name}.md", text)
        calls.append({"seat": name, "cost_usd": rec.get("cost_usd") or 0, "wall_seconds": rec.get("wall_seconds") or 0,
                      "turns": None, "exit_code": rec.get("exit_code"), "missing_cost": bool(rec.get("missing_cost")),
                      "hit_budget": False})
        return text

    with ThreadPoolExecutor(len(LENSES)) as pool:
        replies = list(pool.map(lambda iv: seat(f"lens-{iv[0]}", lens_prompt(ticket, iv[1])),
                                enumerate(LENSES.values(), 1)))
    replies.append(seat("gap", gap_prompt(ticket, replies)))
    draft = draft_of(replies)
    seats = [*LENSES, "gap-finder"]
    if records is not None:
        checked = call("consistency", CONSISTENCY.format(n=POINTS, ticket=ticket.strip(), records=records.strip(), draft=draft))
        draft += CHECKED.format(text=checked.strip())
        seats.append("consistency")
    text = call("merge", MERGE.format(ticket=ticket.strip(), draft=draft)).strip() + "\n"
    k.write(out / "PLAN.md", text)
    summary = {"plan": text, "cost_usd": round(sum(x["cost_usd"] for x in calls), 4),
               "wall_seconds": round(sum(x["wall_seconds"] for x in calls), 1),
               "turns": sum(x["turns"] or 0 for x in calls), "calls": sorted(calls, key=lambda x: x["seat"]),
               "seats": seats, "model": k.PANEL_MODEL, "empty_plan": not text.strip()}
    k.write(out / "panel.json", {x: v for x, v in summary.items() if x != "plan"})
    return summary
