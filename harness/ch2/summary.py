#!/usr/bin/env python3
"""Rebuild runs/ch2/SUMMARY.md from the run folders. Nothing in it is typed by hand.

usage: summary.py [--since NNNN]   (only runs numbered NNNN or later; the frozen runs)"""
import json, statistics, sys
import common as c
import stage1 as s1


def load(since=0):
    out = []
    for p in sorted(c.RUNS.glob("[0-9]*/summary.json")):
        if int(p.parent.name[:4]) >= since:
            try:
                out.append(recount(p.parent, json.loads(p.read_text())))
            except ValueError:
                pass
    return out


def recount(folder, s):
    """Count again from the raw files with today's list of decisions, so runs made before D6 was
    moved out of the defaults are counted the same way as later ones. summary.json is left alone."""
    rows = folder / "rows.json"
    if s.get("run", "")[5:7] == "s1" and rows.exists():
        fresh = json.loads(rows.read_text())
        for r in fresh:
            r["leak"] = [i for i in r["revealed"] if i not in r["asked"] and i not in c.DEFAULTS]
        s.update(s1.summarise(fresh))
    if "matched_ids" in s:
        s["matched_non_default"] = len([d for d in s["matched_ids"] if d in c.NON_DEFAULT])
        s["matched_default"] = len([d for d in s["matched_ids"] if d in c.DEFAULTS])
    return s


def mean(xs):
    return round(statistics.mean(xs), 1) if xs else None


def stage1(runs):
    lines = ["## Stage 1: decisions surfaced by asking (of 40 that are not defaults)", "",
             "| Arm | Answerer | Runs | Top 10 | Top 20 | All | Questions | Surfaced nothing | Leaked answers | Cost |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    groups = {}
    for r in runs:
        if r.get("run", "")[5:7] == "s1" and r.get("complete"):
            groups.setdefault((r["arm"], r["answerer"]), []).append(r)
    for (arm, mode), rs in sorted(groups.items(), key=lambda kv: (kv[0][1] != "strict", ["one", "one55", "checklist", "five", "panel"].index(kv[0][0]))):
        each = lambda k: "/".join(str(r[k]) for r in rs)
        lines.append(f"| {arm} | {mode} | {len(rs)} | {mean([r['surfaced_top10'] for r in rs])} ({each('surfaced_top10')}) "
                     f"| {mean([r['surfaced_top20'] for r in rs])} ({each('surfaced_top20')}) "
                     f"| {mean([r['surfaced_all'] for r in rs])} ({each('surfaced_all')}) | {each('questions')} "
                     f"| {each('questions_surfacing_nothing')} | {each('answers_with_a_leak')} "
                     f"| ${sum(r['cost_usd'] for r in rs):.2f} |")
    return lines, groups


def rule(groups, mode="strict"):
    g = lambda arm: mean([r["surfaced_top20"] for r in groups.get((arm, mode), [])])
    one, chk, five, panel = g("one"), g("checklist"), g("five"), g("panel")
    if None in (one, chk, five, panel):
        return f"Decision rule ({mode}): not all four arms finished."
    d = panel - one
    if d >= 5 and panel - chk >= 3 and panel - five >= 3:
        verdict = "viewpoints help"
    elif d >= 5 and (abs(panel - chk) <= 2 or abs(panel - five) <= 2):
        verdict = "more asking helps, viewpoints do not"
    elif abs(d) <= 2:
        verdict = "no gain"
    else:
        verdict = "inconclusive"
    return (f"Decision rule ({mode} answerer, top 20 questions): one {one}, checklist {chk}, five plain {five}, "
            f"panel {panel}: **{verdict}** (one product only, three repeats: an indication, not proof).")


def stage2(runs):
    builds = [r for r in runs if r.get("run", "")[5:7] == "s2" and r.get("complete")]
    if not builds:
        return ["## Stage 2: no finished builds"]
    by = {}
    for r in builds:
        by.setdefault(r["arm"], []).append(r)
    floor, ceiling = by.get("floor", []), by.get("ceiling", [])
    hard = [d for d in c.NON_DEFAULT if any(d not in r["matched_ids"] for r in floor)] if floor else c.NON_DEFAULT
    share = lambda rs: statistics.mean(len([d for d in hard if d in r["matched_ids"]]) / len(hard) for rs_ in [rs] for r in rs_) if rs and hard else None
    f, t = share(floor), share(ceiling)
    lines = ["## Stage 2: what the builds matched", "",
             f"Decisions the floor missed in at least one build: {len(hard)} of {len(c.NON_DEFAULT)}. Alignment is over those: "
             "(arm - floor) / (ceiling - floor).", "",
             f"| Arm | Builds | Started | Matched of {len(c.NON_DEFAULT)} | Defaults of {len(c.DEFAULTS)} | Share of floor-missed | Alignment | Asked, missed | Not asked, matched | Questions | Judge (mean of 4 scores) | Code lines | Cost |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    order = ["floor", "one", "verify", "std", "follow", "draft", "one55", "checklist", "five", "panel", "paneldraft", "panelguess", "review", "selfcheck", "reviewfix", "reviewclient", "panelnames", "panelfuture", "panelboth", "panelcases", "paneltests", "while", "ceiling"]
    for arm in sorted(by, key=order.index):
        rs = by[arm]
        s = share(rs)
        align = "" if None in (s, f, t) or t == f else f"{(s - f) / (t - f):.2f}"
        each = lambda fn: "/".join(str(fn(r)) for r in rs)
        js = [statistics.mean(r["judge"].values()) for r in rs if r.get("judge")]
        lines.append(f"| {arm} | {len(rs)} | {each(lambda r: 'yes' if r['starts'] else 'no')} "
                     f"| {mean([r['matched_non_default'] for r in rs])} ({each(lambda r: r['matched_non_default'])}) "
                     f"| {each(lambda r: r['matched_default'])} | {'' if s is None else f'{s:.2f}'} | {align} "
                     f"| {each(lambda r: r['outcome_counts'].get('asked, missed', 0))} "
                     f"| {each(lambda r: r['outcome_counts'].get('not asked, matched', 0))} "
                     f"| {each(lambda r: r['questions'])} | {'' if not js else round(statistics.mean(js), 2)} "
                     f"| {each(lambda r: r['code_lines'])} | ${sum(r['cost_usd'] for r in rs):.2f} |")
    lines += ["", "### Per decision: builds that matched it, by arm", "",
              "| Decision | " + " | ".join(a for a in order if a in by) + " |", "|---|" + "---|" * len(by)]
    for d in c.ALL:
        lines.append(f"| {d} | " + " | ".join(
            f"{sum(1 for r in by[a] if d in r['matched_ids'])}/{len(by[a])}" for a in order if a in by) + " |")
    return lines


def build(since=0):
    runs = load(since)
    s1, groups = stage1(runs)
    text = ["# Chapter 2 results, rebuilt from the run folders", "",
            f"Runs read: {len(runs)}" + (f" (numbered {since:04d} or later)" if since else "") +
            f". Total cost recorded in them: ${sum(r.get('cost_usd', 0) for r in runs):.2f}.", ""]
    text += s1 + ["", rule(groups, "strict"), "", rule(groups, "lenient"), ""] + stage2(runs)
    return "\n".join(text) + "\n"


if __name__ == "__main__":
    since = int(sys.argv[2]) if sys.argv[1:2] == ["--since"] else 0
    out = c.RUNS / "SUMMARY.md"
    out.write_text(build(since))
    print(out.read_text())
