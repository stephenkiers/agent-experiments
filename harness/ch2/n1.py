#!/usr/bin/env python3
"""N1: guesses with a recommendation and a reason. Two build arms, three repeats each.

usage: BENCH_EXP=N1 n1.py
       BENCH_EXP=N1 n1.py <arm> <rep>

  guesswhy        one change from `panelguess` (runs 0072 to 0074: 29, 31, 31): each guess is written
                  as the situation, what the developer will do, why, and the assumption it rests on.
  guesswhy_names  `guesswhy` followed by the existing names step, unchanged. Compare with
                  `panelnames` (runs 0078 to 0080: 34, 36, 34).

The client's REVIEW prompt, the limit of 60 statements, the source transcript and the builder are the
same as the baselines. Only the wording of the guess prompt differs."""
import json, os, subprocess, sys
import common as c
import close, more, stage2
import overnight as o

SOURCE = close.PANEL_SOURCE

OLD = "Name the situation in\neach one."
NEW = ("Write each one in four\nshort parts: the situation; what you will do; why, in one sentence; and the "
       "assumption about the\nclient or their users that it rests on.")
GUESSWHY = close.GUESS.replace(OLD, NEW)
assert GUESSWHY != close.GUESS


def prepare_guesswhy(rows, calls, label):
    return close.prepare_draft(rows, calls, label, GUESSWHY)


# more.prepare_names looks close.prepare_guess up when it runs; this process runs only N1 arms.
close.prepare_guess = prepare_guesswhy

EXTRA = {
    "guesswhy": {"what": "One change from the `panelguess` builds: each guess gives the situation, what the developer "
                 "will do, why, and the assumption it rests on (`extra.json`, `rows.json`).",
                 "prepare": prepare_guesswhy, "draft_prompt": GUESSWHY, "review_prompt": close.REVIEW},
    "guesswhy_names": {"what": "`guesswhy` followed by the names step of `panelnames`, unchanged (`extra.json`, `rows.json` round 4).",
                       "prepare": more.prepare_names, "draft_prompt": GUESSWHY, "names_prompt": more.NAMES_ASK},
}


def run(arm, rep):
    return stage2.run(arm, rep, SOURCE, extra=EXTRA[arm])


def main():
    if len(sys.argv) == 3:
        s = run(sys.argv[1], int(sys.argv[2]))
        print(json.dumps({k: v for k, v in s.items() if k not in ("sessions", "matched_ids", "asked_ids")}))
        return
    subprocess.Popen(["caffeinate", "-i", "-s", "-w", str(os.getpid())])
    if o.STATUS.exists():
        o.notes += [ln[2:] for ln in o.STATUS.read_text().splitlines() if ln.startswith("- ")]
    o.say(f"N1 (guesses with reasons) started at commit {c.frozen_commit()[:10]}; cap ${c.CAP:.0f}, spent ${c.spent():.2f}")
    done = set()
    for p in c.RUNS.glob("[0-9]*/summary.json"):
        m = json.loads(p.read_text())
        if m.get("complete"):
            done.add((m.get("arm"), m.get("rep")))
    try:
        o.many([(f"build {arm} r{r}", 2.2, lambda arm=arm, r=r: run(arm, r))
                for arm in EXTRA for r in (1, 2, 3) if (arm, r) not in done])
    finally:
        o.say(f"N1 finished; spent ${c.spent():.2f}")
        with c.locked():
            c.sh("git", "add", "--", str(o.STATUS))
            c.sh("git", "-c", "user.name=bench", "-c", "user.email=bench@example.invalid", "commit", "-qm",
                 "ch2: N1 status", "--", str(o.STATUS))


if __name__ == "__main__":
    sys.exit(main())
