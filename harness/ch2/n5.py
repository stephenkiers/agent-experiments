#!/usr/bin/env python3
"""N5: a fixed set of five generic lenses against five chosen per request from a library.
Stage 1 only (asking), strict client simulator, both products.

usage: BENCH_EXP=N5 BENCH_PRODUCT=signup n5.py
       BENCH_EXP=N5 BENCH_PRODUCT=claims n5.py

  fixed5    five generic one-line lenses (FIXED5), the same on both products.
  routed5   one router call per run reads the request and the contract and picks five lenses from
            LIBRARY; those five ask as in `panel`.
  panel     the existing arm (the experimenter's five lenses), repeated on the same day.

Everything else is the `panel` arm: one-line view prompt, 40 first questions, 15 follow-ups, merge.
The lens texts below were written once, before any run, and are not changed afterwards."""
import json, os, subprocess, sys, threading
import common as c
import overnight as o, stage1

FIXED5 = {
    "purpose": "purpose: what this is for, who it is for, and what would make the client call it wrong",
    "people": "the people involved: each kind of person who touches it, what each may do and see, and what each is told",
    "rules": "the rules: the limits, deadlines, amounts and conditions the client has in mind, and what happens at each edge",
    "failure": "things going wrong: mistakes, misuse, repeats, things arriving late or twice, and how each is put right",
    "keeping": "keeping it going: how it is set up and run, what is recorded and kept, and what will need to change later",
}

LIBRARY = dict(stage1.VIEWPOINTS, **stage1.EXTRA_VIEWPOINTS, **{
    "next two years": stage1.FUTURE,
    "data and records": "data and records: what is stored, for how long, who can get it out, and what must be deletable",
    "messages": "messages: every notice or email the service sends, to whom, when, and what it says",
    "money and limits": "money and limits: amounts, quotas, caps and counts, and what happens when one is reached",
    "time": "time: deadlines, expiry, ordering and what happens when something is late or the clock matters",
    "roles and handover": "roles and handover: who is in charge, how that changes, and what happens when someone leaves",
    "other systems": "other systems: what will call this service or be built on it, and what they need it to promise",
    "setup": "setup: how it is configured and started, what can be changed without touching the code",
})
assert len(LIBRARY) == 15

ROUTER = """A developer is about to put questions to a client about the request below. Five people will
each write questions from one viewpoint. Choose the five viewpoints from the library that, together,
would surface the most of what this client has in mind and has not said.

# The request

{request}

# The contract the tests use

{contract}

# The library

{library}

Reply with only a JSON array of exactly five viewpoint names from the library."""

stage1.ARMS.update({
    "fixed5": "As `panel`, with five generic viewpoints written once for any request (see `n5.py` FIXED5).",
    "routed5": "As `panel`, with five viewpoints picked for this request by one router call from a library of 15 (see `n5.py`).",
})
local = threading.local()
plain_views = stage1.views


def route():
    library = "\n".join(f"- {k}: {v.split(': ', 1)[-1]}" for k, v in LIBRARY.items())
    value, recs = c.ask_json(ROUTER.format(request=(c.FACING / "REQUEST.md").read_text(),
                                           contract=(c.FACING / "CONTRACT.md").read_text(), library=library),
                             stage1.ASKER, what="s1-routed5-router")
    picks = [k for k in dict.fromkeys(str(x).strip() for x in value or []) if k in LIBRARY][:5]
    for k in LIBRARY:  # a short or invalid answer is filled in library order, and recorded as such
        if len(picks) < 5 and k not in picks:
            picks.append(k)
    return {"picks": picks, "raw": value, "cost_usd": round(sum(r["cost_usd"] for r in recs), 4)}


def views(arm):
    if arm == "fixed5":
        return [stage1.ONE_VIEW.format(v=v) for v in FIXED5.values()]
    if arm == "routed5":
        if getattr(local, "route", None) is None:
            local.route = route()
        return [stage1.ONE_VIEW.format(v=LIBRARY[k]) for k in local.route["picks"]]
    return plain_views(arm)


stage1.views = views


def run(arm, rep):
    local.route = None
    s = stage1.run(arm, "strict", rep)
    if arm == "routed5" and local.route:
        (c.RUNS / s["run"] / "router.json").write_text(json.dumps(
            dict(local.route, prompt=ROUTER, library=LIBRARY), indent=1))
        with c.locked():
            c.sh("git", "add", "--", str(c.RUNS / s["run"] / "router.json"))
            c.sh("git", "-c", "user.name=bench", "-c", "user.email=bench@example.invalid", "commit", "-qm",
                 f"ch2 run {s['run']}: router picks", "--", str(c.RUNS / s["run"] / "router.json"))
    return s


def main():
    if len(sys.argv) == 3:
        print(json.dumps(run(sys.argv[1], int(sys.argv[2]))))
        return
    subprocess.Popen(["caffeinate", "-i", "-s", "-w", str(os.getpid())])
    o.say(f"N5 ({c.PRODUCT}: fixed, routed and panel lenses) started at commit {c.frozen_commit()[:10]}; cap ${c.CAP:.0f}, spent ${c.spent():.2f}")
    done = set()
    for p in c.RUNS.glob("[0-9]*/summary.json"):
        m = json.loads(p.read_text())
        if m.get("complete") and m.get("answerer") == "strict":
            done.add((m["arm"], m["rep"]))
    fresh = (11, 12, 13) if c.PRODUCT == "signup" else (4, 5, 6, 7, 8)  # same-day `panel` repeats
    jobs = [(a, r) for r in (1, 2, 3, 4, 5) for a in ("fixed5", "routed5")] + [("panel", r) for r in fresh]
    o.many([(f"stage 1 {a} strict r{r}", 1.0, lambda a=a, r=r: run(a, r)) for a, r in jobs if (a, r) not in done], width=4)
    o.say(f"N5 ({c.PRODUCT}) finished; spent ${c.spent():.2f}")


if __name__ == "__main__":
    main()
