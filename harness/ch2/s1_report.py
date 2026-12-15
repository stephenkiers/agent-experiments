#!/usr/bin/env python3
"""Tables for S1 (CHAPTER-2-RUN-9.md), read from the run folders. No model calls.

usage: s1_report.py"""
import json, statistics
import common as c

ARMS = ["panelboth_ask", "story", "story_ask"]


def runs():
    out = {a: [] for a in ARMS}
    for p in sorted(c.RUNS.glob("[0-9]*-s1-*-strict-r*/summary.json")):
        m = json.loads(p.read_text())
        if m.get("experiment") == "S1" and m.get("complete"):
            out[m["arm"]].append(m)
    return {a: sorted(v, key=lambda m: m["rep"]) for a, v in out.items()}


def mean(xs):
    return statistics.mean(xs) if xs else float("nan")


def row(label, values, fmt="{:.1f}"):
    return f"| {label} | " + " | ".join(str(v) for v in values) + f" | {fmt.format(mean(values))} |"


def main():
    data = runs()
    print("## Per run\n")
    for key, title, fmt in (("surfaced_all", "Decisions surfaced (of 40)", "{:.1f}"),
                            ("surfaced_or_confirmed", "Surfaced or confirmed (upper bound)", "{:.1f}"),
                            ("words_to_read", "Words the client read", "{:.0f}"),
                            ("words_answered", "Words the client wrote", "{:.0f}"),
                            ("questions", "Items put to the client", "{:.0f}"),
                            ("cost_usd", "Cost ($)", "{:.2f}"), ("seconds", "Seconds (sum over calls)", "{:.0f}")):
        print(f"**{title}**\n\n| Arm | r1 | r2 | r3 | r4 | r5 | Mean |\n|---|---|---|---|---|---|---|")
        for a in ARMS:
            vals = [m[key] for m in data[a]]
            print(row(f"`{a}`", [round(v, 2) if key == "cost_usd" else round(v) if key == "seconds" else v for v in vals], fmt))
        print()
    print("## Split of decisions surfaced (means over five runs)\n")
    print("| Arm | Product behaviour (of 35) | Engineering (of 5) | Edge behaviour, \"case\" (of 17) | Plain (of 23) | Rarely reached (of 7) | Engineering, surfaced or confirmed |")
    print("|---|---|---|---|---|---|---|")
    for a in ARMS:
        d = data[a]
        print(f"| `{a}` | {mean([m['product_behaviour'] for m in d]):.1f} | {mean([m['engineering'] for m in d]):.1f} | "
              f"{mean([m['case'] for m in d]):.1f} | {mean([m['plain'] for m in d]):.1f} | {mean([len(m['rare']) for m in d]):.1f} | "
              f"{mean([m['engineering_or_confirmed'] for m in d]):.1f} |")
    print("\n## By round (means over five runs)\n")
    print("| Arm | Round | Kind | Items | Corrected | Words read | Words written | New decisions |")
    print("|---|---|---|---|---|---|---|---|")
    for a in ARMS:
        for rnd in sorted({r["round"] for m in data[a] for r in m["rounds"]}):
            rs = [r for m in data[a] for r in m["rounds"] if r["round"] == rnd]
            n = len(data[a])
            print(f"| `{a}` | {rnd} | {rs[0]['kind']} | {sum(r['items'] for r in rs) / n:.1f} | "
                  f"{sum(r['corrected'] for r in rs) / n:.1f} | {sum(r['words_to_read'] for r in rs) / n:.0f} | "
                  f"{sum(r['words_answered'] for r in rs) / n:.0f} | {sum(len(r['new_ids']) for r in rs) / n:.1f} |")
    print("\n## How often each decision surfaced (runs of five)\n")
    print("| Decision | " + " | ".join(f"`{a}`" for a in ARMS) + " |\n|---|---|---|---|")
    for i in c.NON_DEFAULT:
        counts = [sum(1 for m in data[a] if i in m["surfaced_ids"]) for a in ARMS]
        if len(set(counts)) > 1:
            print(f"| {i} | " + " | ".join(map(str, counts)) + " |")
    print("\n(Decisions with the same count in all three arms are left out.)\n")
    print("Runs:", {a: [m["run"][:4] for m in data[a]] for a in ARMS})
    print("Paired differences, story minus panelboth_ask:",
          [s["surfaced_all"] - b["surfaced_all"] for s, b in zip(data["story"], data["panelboth_ask"])])
    print("Paired differences, story_ask minus story:",
          [s["surfaced_all"] - b["surfaced_all"] for s, b in zip(data["story_ask"], data["story"])])


if __name__ == "__main__":
    main()
