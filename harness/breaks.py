#!/usr/bin/env python3
"""Apply the break rule to runs. A break is the first stage at which a hidden test that passed at the
previous scoring fails, and stays failed at the next two scorings. A regression in the last two stages
cannot be confirmed either way and is listed as unconfirmed.

usage: breaks.py [RUN-ID-PREFIX ...]      (no arguments: every run with a summary.json)"""
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def failing(stage):
    return {f"{suite}:{t}" for suite, v in (stage["suites"] or {}).items() for t in v.get("failed_tests", [])}


def existing(stage):
    return set((stage["suites"] or {}))


def analyse(summary):
    st = summary["milestones"]
    fails = [failing(s) if s.get("started") else None for s in st]
    out = {"run": summary["run"], "stages": len(st), "break": None, "confirmed": [], "unconfirmed": [],
           "recovered": [], "never_started": [s["milestone"] for s in st if not s.get("started")]}
    for i in range(1, len(st)):
        if fails[i] is None or fails[i - 1] is None:
            continue
        old_suites = existing(st[i - 1])
        new = {t for t in fails[i] - fails[i - 1] if t.split(":")[0] in old_suites}
        for t in sorted(new):
            later = fails[i + 1:i + 3]
            item = {"stage": st[i]["milestone"], "test": t}
            if len(later) < 2:
                out["unconfirmed"].append(item)
            elif all(f is None or t in f for f in later):
                out["confirmed"].append(item)
            else:
                out["recovered"].append(item)
    if out["confirmed"]:
        out["break"] = out["confirmed"][0]["stage"]
    return out


if __name__ == "__main__":
    for f in sorted((ROOT / "runs").glob("*/summary.json")):
        if sys.argv[1:] and not any(f.parent.name.startswith(p) for p in sys.argv[1:]):
            continue
        print(json.dumps(analyse(json.loads(f.read_text())), indent=2))
