#!/usr/bin/env python3
"""S4 tables from the stored run summaries. Reads only; no model call. usage: s4_report.py"""
import json
import common as c

BASELINE = ("0281", "0289", "0292")  # S2's abc runs of 2026-12-15


def load():
    rows = []
    for p in sorted(c.RUNS.glob("[0-9]*-s4-*/summary.json")):
        m = json.loads(p.read_text())
        if m.get("complete"):
            rows.append(("S4 " + m["style"], m))
    for n in BASELINE:
        for p in c.RUNS.glob(f"{n}-*/summary.json"):
            rows.append(("S2 abc (day before)", json.loads(p.read_text())))
    return rows


def mean(xs):
    return sum(xs) / len(xs) if xs else 0.0


def line(name, ms, one=False):
    a = lambda k: mean([m["accuracy"][k] for m in ms])
    f = (lambda v: f"{v:.0f}") if one else (lambda v: f"{v:.1f}")
    used = [m.get("other_used") for m in ms if m.get("other_used") is not None]
    items = [m.get("items") or m["questions"] for m in ms]
    return (f"| {name} | {f(a('true'))} | {f(a('wrong'))} | {f(a('mixed'))} | {f(a('nothing'))} "
            f"| {f(mean([m['surfaced_all'] for m in ms]))} | {mean([m['words_to_read'] for m in ms]):,.0f} "
            f"| {mean([m['words_answered'] for m in ms]):.0f} | {mean(items):.0f} "
            f"| {f'{mean([m.get("other_open", 0) for m in ms]):.0f}' if used else ''} "
            f"| {f'{mean(used):.0f} ({100 * sum(used) / sum(items):.1f}%)' if used else ''} "
            f"| ${mean([m['cost_usd'] + m.get('s1_cost_usd', 0) for m in ms]):.2f} "
            f"| {mean([m['seconds'] + m.get('s1_seconds', 0) for m in ms]):.0f} |")


def main():
    rows = load()
    print("| Run | True | Wrong | Mixed | Nothing | Surfaced | Words read | Words written | Items | Tagged | Other used | Cost | Seconds |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    groups = {}
    for g, m in rows:
        groups.setdefault(g, []).append(m)
    for g, ms in groups.items():
        for m in ms:
            print(line(f"{g}, {m['run'][:4]} (r{m['rep']})", [m], True))
        if len(ms) > 1:
            print(line(f"**{g}, mean of {len(ms)}**", ms))
    print("\n| Run | Wrong ids | Mixed ids | Picks A / B / C / D / other |")
    print("|---|---|---|---|")
    for g, m in rows:
        p = m.get("picks") or {}
        print(f"| {g}, {m['run'][:4]} | {', '.join(m['accuracy_ids']['wrong']) or 'none'} "
              f"| {', '.join(m['accuracy_ids']['mixed']) or 'none'} "
              f"| {' / '.join(str(p.get(k, 0)) for k in ('A', 'B', 'C', 'D', 'other'))} |")


if __name__ == "__main__":
    main()
