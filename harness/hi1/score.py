#!/usr/bin/env python3
"""HI1: fit per build and per arm, and how far the two markers agree (queue/tests/160-HI1.md).

usage: score.py RUNS_FOLDER [--json FILE]

RUNS_FOLDER holds one folder per build, each with build.json (from build.py) and marks-1.json and
marks-2.json (from mark.py). No model is called.

Fit of a build under one marker: checks passed out of all checks (a check that marker did not mark counts
as not passed). A build's fit is the mean of its two markers. An arm's fit is the mean of its builds.
Agreement: Krippendorff's alpha, nominal, over every (build, check) both markers marked."""
import argparse, json, sys
from collections import Counter
from pathlib import Path

ARMS = ("bare", "telling", "corrected-spec", "records", "ask")
ALPHA_FLOOR = 0.667     # the spec's stop rule: below this the scores are reported as unreliable


def alpha_nominal(units):
    """Krippendorff's alpha for nominal data. `units` is a list of lists: the values given to one unit by
    its coders (None for no value). Units with fewer than two values are left out. Returns None when it is
    undefined (nothing to pair, or every value the same)."""
    pairs = Counter()                       # the coincidence matrix
    for values in units:
        values = [v for v in values if v is not None]
        m = len(values)
        if m < 2:
            continue
        for i, a in enumerate(values):
            for j, b in enumerate(values):
                if i != j:
                    pairs[(a, b)] += 1 / (m - 1)
    totals = Counter()
    for (a, _), n in pairs.items():
        totals[a] += n
    n = sum(totals.values())
    if n < 2:
        return None
    observed = sum(v for (a, b), v in pairs.items() if a != b) / n
    expected = sum(totals[a] * totals[b] for a in totals for b in totals if a != b) / (n * (n - 1))
    if expected == 0:
        return None
    return 1 - observed / expected


def passes(marks):
    """{check: True, False or None} from a marks file's rows."""
    return {m["check"]: m["pass"] for m in marks}


def load(runs):
    """One row per build folder that has a finished build.json."""
    builds = []
    for folder in sorted(Path(runs).iterdir()):
        f = folder / "build.json"
        if not f.is_file():
            continue
        b = json.loads(f.read_text())
        if b.get("status") != "finished":
            continue
        marks = {}
        for k in (1, 2):
            m = folder / f"marks-{k}.json"
            if m.is_file():
                marks[k] = json.loads(m.read_text())
        builds.append({"folder": folder.name, "build": b, "marks": marks})
    return builds


def build_row(item):
    b, marks = item["build"], item["marks"]
    row = {"folder": item["folder"], "arm": b["arm"], "repeat": b["repeat"], "cost_usd": b.get("cost_usd"),
           "wall_seconds": b.get("wall_seconds"), "stopped": b.get("stopped"), "hit_budget": b.get("hit_budget"),
           "questions": b.get("questions"), "interruptions": b.get("interruptions"),
           "from_bank": b.get("from_bank"), "not_in_bank_share": b.get("not_in_bank_share"),
           "person_wait_seconds": b.get("person_wait_seconds"), "checks": None, "m1": None, "m2": None,
           "fit": None, "both": None, "unmarked": 0, "disagree": [],
           "mark_cost_usd": round(sum(m.get("cost_usd") or 0 for m in marks.values()), 4)}
    got = {k: passes(m["marks"]) for k, m in marks.items()}
    if got:
        row["checks"] = max(len(g) for g in got.values())
        row["unmarked"] = sum(1 for g in got.values() for v in g.values() if v is None)
    for k in (1, 2):
        if k in got:
            row[f"m{k}"] = sum(1 for v in got[k].values() if v)
    if len(got) == 2:
        row["fit"] = (row["m1"] + row["m2"]) / 2
        row["both"] = sum(1 for n, v in got[1].items() if v and got[2].get(n))
        row["disagree"] = sorted(n for n, v in got[1].items()
                                 if v is not None and got[2].get(n) is not None and v != got[2][n])
        row["units"] = [[v, got[2].get(n)] for n, v in got[1].items()]
    return row


def summarise(builds):
    rows = [build_row(x) for x in builds]
    arms = {}
    for arm in ARMS:
        fits = [r["fit"] for r in rows if r["arm"] == arm and r["fit"] is not None]
        if fits:
            arms[arm] = {"builds": len(fits), "fit": sum(fits) / len(fits), "low": min(fits), "high": max(fits)}
    if "bare" in arms and len(arms) > 1:
        floor = arms["bare"]["fit"]
        top = max(a["fit"] for a in arms.values())
        for a in arms.values():
            a["gap_closed"] = (a["fit"] - floor) / (top - floor) if top > floor else None
    units = [u for r in rows for u in r.get("units", [])]
    both = [u for u in units if u[0] is not None and u[1] is not None]
    return {"builds": [{k: v for k, v in r.items() if k != "units"} for r in rows], "arms": arms,
            "alpha": alpha_nominal(units), "units": len(both),
            "agree": sum(1 for u in both if u[0] == u[1])}


def num(x, spec=".1f"):
    return "-" if x is None else format(x, spec)


def report(s):
    out = ["Fit per build (checks passed; m1 and m2 are the two markers, fit is their mean)", "",
           f"{'folder':<28} {'arm':<15} {'rep':>3} {'checks':>6} {'m1':>4} {'m2':>4} {'fit':>5} {'both':>4} "
           f"{'differ':>6} {'unmkd':>5} {'build $':>7} {'mark $':>6} {'wall s':>7} {'asked':>5} {'person':>6}"]
    for r in s["builds"]:
        out.append(f"{r['folder'][:28]:<28} {r['arm']:<15} {r['repeat']:>3} {num(r['checks'], 'd'):>6} "
                   f"{num(r['m1'], 'd'):>4} {num(r['m2'], 'd'):>4} {num(r['fit']):>5} {num(r['both'], 'd'):>4} "
                   f"{len(r['disagree']):>6} {r['unmarked']:>5} {num(r['cost_usd'], '.2f'):>7} "
                   f"{num(r['mark_cost_usd'], '.2f'):>6} {num(r['wall_seconds'], '.0f'):>7} "
                   f"{num(r['questions'], 'd'):>5} {num(r['interruptions'], 'd'):>6}"
                   + ("   stopped: " + r["stopped"] if r["stopped"] else "") + ("   hit budget" if r["hit_budget"] else ""))
    out += ["", "asked = questions the builder asked; person = questions that went to the person (interruptions).", "",
            "Fit per arm (mean of its builds)", "",
            f"{'arm':<15} {'builds':>6} {'fit':>6} {'low':>5} {'high':>5} {'gap closed':>10}"]
    for arm, a in s["arms"].items():
        gap = a.get("gap_closed")
        out.append(f"{arm:<15} {a['builds']:>6} {a['fit']:>6.1f} {a['low']:>5.1f} {a['high']:>5.1f} "
                   f"{'-' if gap is None else format(gap, '.0%'):>10}")
    out += ["", "gap closed = (arm - bare) / (top arm - bare). A difference under about 2 checks of 40 is noise.", ""]
    if s["alpha"] is None:
        out.append(f"Marker agreement: Krippendorff's alpha is undefined ({s['units']} doubly marked checks"
                   + ("; every mark is the same value)." if s["units"] else ")."))
    else:
        out.append(f"Marker agreement: Krippendorff's alpha (nominal, 2 markers) = {s['alpha']:.3f} over {s['units']} "
                   f"doubly marked checks; the markers gave the same mark on {s['agree']} of them.")
        if s["alpha"] < ALPHA_FLOOR:
            out.append(f"That is below {ALPHA_FLOOR}: by the spec's stop rule the scores are unreliable; stop before any claim.")
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("runs")
    ap.add_argument("--json", help="also write the numbers to this file")
    a = ap.parse_args(argv)
    s = summarise(load(a.runs))
    if not s["builds"]:
        sys.exit(f"no finished builds under {a.runs}")
    print(report(s))
    if a.json:
        Path(a.json).write_text(json.dumps(s, indent=1))


if __name__ == "__main__":
    main()
