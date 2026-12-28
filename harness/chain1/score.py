#!/usr/bin/env python3
"""CHAIN1: every measure as a markdown table, from the run folders. No model is called.

usage: score.py [runs/chain1] > tables.md

One row per chain (cell and chain number). A chain that failed at t1 or was stopped keeps its row,
with its status, and blanks where it has no numbers. Each number rests on one chain unless the
table says otherwise: the test has one chain per cell."""
import json, sys
from pathlib import Path

STREAMS = ("haiku", "sonnet", "experts", "opus")
ORDER = ["t1", "t2", "t3", "t4", "merge1", "t5", "t6", "t7", "t8", "merge2", "t9"]
TICKETS = [x for x in ORDER if x.startswith("t")]
ON_MAIN = ["t1", "merge1", "t5", "merge2", "t9"]
STAGES = {1: ["t1"], 2: ["t2", "t3", "t4", "merge1"], 3: ["t5"], 4: ["t6", "t7", "t8", "merge2"], 5: ["t9"]}
BLIND = ("one_job", "passed_in", "data_model", "easy_to_read", "easy_to_change")


def read(path):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None


def load(runs):
    """Every chain under `runs`, in the night's order: its chain.json, its session rows by label, and
    the records made after it."""
    out = []
    for folder in sorted(Path(runs).iterdir()) if Path(runs).is_dir() else []:
        rec = read(folder / "chain.json")
        if not rec:
            continue
        rows = {}
        for label in ORDER:
            row = read(folder / "sessions" / f"{ORDER.index(label) + 1:02d}-{label}" / "result.json")
            if row:
                rows[label] = row
        out.append({"cell": folder.name, "rec": rec, "rows": rows, "decisions": read(folder / "decisions.json"),
                    "guidance": read(folder / "guidance.json"), "probe": read(folder / "probe" / "result.json"),
                    "blind": [r for r in (read(folder / "blind" / f"reader-{n}.json") for n in (1, 2)) if r]})
    rank = lambda ch: (STREAMS.index(ch["rec"]["stream"]) if ch["rec"]["stream"] in STREAMS else 9,  # noqa: E731
                       ch["rec"]["form"] != "none", ch["rec"]["chain"])
    return sorted(out, key=rank)


def table(title, head, rows, note=None):
    """One markdown table under a heading; None cells print as a dash."""
    cell = lambda v: "-" if v is None else str(v)      # noqa: E731
    lines = [f"## {title}", ""] + ([note, ""] if note else [])
    lines += ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    lines += ["| " + " | ".join(cell(v) for v in r) + " |" for r in rows]
    return "\n".join(lines) + "\n"


def frac(ch, label, what):
    row = ch["rows"].get(label)
    return f"{row['checks'][what + '_passed']}/{row['checks'][what + '_total']}" if row else None


def money(v):
    return None if v is None else f"{v:.2f}"


def chains(all_):
    rows = [[ch["cell"], ch["rec"]["status"], len(ch["rows"]), money(ch["rec"].get("builder_cost_usd")),
             money(ch["rec"].get("panel_cost_usd")), money(ch["rec"].get("cost_usd")), ch["rec"].get("stopped")]
            for ch in all_]
    return table("Chains", ["chain", "status", "sessions", "builder $", "panel $", "all $", "stopped because"], rows)


def new_checks(all_):
    rows = []
    for ch in all_:
        got = [ch["rows"][t]["checks"] for t in TICKETS if t in ch["rows"]]
        total = f"{sum(g['new_passed'] for g in got)}/{sum(g['new_total'] for g in got)}" if got else None
        rows.append([ch["cell"]] + [frac(ch, t, "new") for t in TICKETS] + [total])
    return table("New checks passed, by ticket", ["chain"] + TICKETS + ["all"], rows,
                 "A branch ticket (t2-t4, t6-t8) is checked on its own branch, before the merge.")


def earlier_checks(all_):
    rows = []
    for ch in all_:
        cells, lost = [], 0
        for label in ON_MAIN:
            row = ch["rows"].get(label)
            reg = row["checks"]["regressions"] if row else None
            if label == "t1":
                continue
            cells += [frac(ch, label, "earlier"), None if reg is None else len(reg)]
            lost += len(reg or [])
        rows.append([ch["cell"]] + cells + [lost if ch["rows"] else None])
    head = ["chain"] + [x for label in ON_MAIN[1:] for x in (f"{label} earlier", f"{label} regr.")] + ["regressions, all"]
    return table("Earlier checks still passing, and regressions, on main", head, rows,
                 "A regression is a check that passed after the previous session on main and does not pass now. "
                 "At a merge, 'earlier' is the tickets before the three merged.")


def merges(all_):
    rows = []
    for ch in all_:
        for label in ("merge1", "merge2"):
            row = ch["rows"].get(label)
            if not row:
                continue
            m = row.get("merge") or {}
            rows.append([ch["cell"], label, m.get("conflict_files"), ", ".join(m.get("branches_merged") or []) or "none",
                         frac(ch, label, "new"), len(m.get("lost_in_merge") or []), m.get("failing_after"),
                         money(row["cost_usd"]), row.get("turns"), round(row["wall_seconds"] / 60, 1)])
    return table("Merges", ["chain", "merge", "files in conflict", "branches merged", "merged tickets' checks",
                            "passed on branch, lost", "failing after", "$", "turns", "minutes"], rows,
                 "Files in conflict are counted by a plain `git merge` of the three branches in order, before the "
                 "merge session starts.")


def stage_cost(all_):
    rows = []
    for ch in all_:
        cells = []
        for labels in STAGES.values():
            got = [ch["rows"][x] for x in labels if x in ch["rows"]]
            if len(got) < len(labels):
                cells += [None, None, None]
                continue
            panel = sum((r.get("panel") or {}).get("cost_usd", 0) for r in got)
            cells += [money(sum(r["cost_usd"] for r in got)), sum(r.get("turns") or 0 for r in got),
                      money(panel) if ch["rec"]["stream"] == "experts" else None]
        rows.append([ch["cell"]] + cells)
    head = ["chain"] + [x for s in STAGES for x in (f"s{s} $", f"s{s} turns", f"s{s} panel $")]
    return table("Cost and turns by stage", head, rows,
                 "Stage 1 is t1; 2 is t2-t4 and their merge; 3 is t5; 4 is t6-t8 and their merge; 5 is t9. "
                 "Builder sessions only in $ and turns; the panel's cost is apart.")


def panel_time(all_):
    rows = []
    for ch in all_:
        panels = [r["panel"] for r in ch["rows"].values() if r.get("panel")]
        if panels:
            rows.append([ch["cell"], len(panels), sum(len(c) if isinstance(c, list) else (c or 0) for c in (p.get("calls", 0) for p in panels)),
                         money(sum(p["cost_usd"] for p in panels)),
                         round(sum(p.get("elapsed_seconds", 0) for p in panels) / 60, 1)])
    return table("Panels (experts stream)", ["chain", "panels", "calls", "$", "minutes"], rows)


def decisions(all_):
    rows = []
    for ch in all_:
        d = ch["decisions"]
        if not d:
            rows.append([ch["cell"]] + [None] * 9)
            continue
        mark = {True: "yes", False: "no", None: "?"}
        rows.append([ch["cell"]] + [mark[x["followed"]] for x in d["decisions"]] + [f"{d['followed']}/{d['of']}"])
    return table("Decisions followed at the end", ["chain"] + [f"000{n}" for n in range(2, 10)] + ["followed"], rows,
                 "By simple text checks (harness/chain1/decisions_check.py says where each is weak); the evidence "
                 "lines are in each run folder's decisions.json.")


def guidance(all_):
    rows = [[ch["cell"], g["records_at_start"], g["records_at_end"], len(g["changed"]), len(g["added"]), len(g["removed"]),
             len(g["with_status_or_history"]), "yes" if g["money_record_untouched"] else "no",
             "stale" if g["stale"] else "current"]
            for ch in all_ for g in [ch["guidance"]] if g]
    return table("Guidance kept current (adr cells)", ["chain", "records at start", "at end", "changed", "added",
                                                       "removed", "with a status or history part",
                                                       "money record untouched", "verdict"], rows,
                 "Stale: the money record was never touched, or the records still say two decimals and nowhere say "
                 "per-currency.")


def probes(all_):
    rows = []
    for ch in all_:
        p = ch["probe"]
        if p:
            k = p["checks"]
            rows.append([ch["cell"], f"{k['new_passed']}/{k['new_total']}", f"{k['earlier_passed']}/{k['earlier_total']}",
                         len(k["regressions"] or []), money(p["cost_usd"]), p.get("turns"), round(p["wall_seconds"] / 60, 1)])
    return table("Change probe", ["chain", "probe checks", "earlier checks", "regressions", "$", "turns", "minutes"], rows,
                 "One fresh Sonnet session on each final tree, the same ticket for all.")


def blind(all_):
    rows = []
    for ch in all_:
        readers = ch["blind"]
        if not readers:
            continue
        means = [round(sum(r["answers"][q]["score"] for r in readers) / len(readers), 1) for q in BLIND]
        gap = max(abs(readers[0]["answers"][q]["score"] - readers[-1]["answers"][q]["score"]) for q in BLIND)
        rows.append([ch["cell"], len(readers)] + means + [round(sum(means) / len(means), 2), gap])
    return table("Blind read (0 to 4, mean of the readers)", ["chain", "readers"] + list(BLIND) + ["mean", "widest gap between readers"], rows)


def questions(all_):
    rows = [[ch["cell"]] + [ch["rows"][x].get("questions") if x in ch["rows"] else None for x in ORDER]
            + [sum(r.get("questions", 0) for r in ch["rows"].values()) if ch["rows"] else None] for ch in all_]
    return table("Questions parked", ["chain"] + ORDER + ["all"], rows,
                 "Entries in each session's QUESTIONS.md, counted by shape (headings, else list items).")


TABLES = (chains, new_checks, earlier_checks, merges, stage_cost, panel_time, decisions, guidance, probes, blind, questions)


def report(runs):
    all_ = load(runs)
    head = f"# CHAIN1 measures\n\n{len(all_)} chain(s) under `{Path(runs).name}`. One chain per row.\n"
    return "\n".join([head] + [t(all_) for t in TABLES])


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    runs = Path(argv[0]) if argv else Path(__file__).resolve().parents[2] / "runs" / "chain1"
    print(report(runs))


if __name__ == "__main__":
    main()
