#!/usr/bin/env python3
"""S2 tables from the stored run summaries. Reads only; no model call. usage: s2_report.py"""
import json
import common as c

STYLES = ("strict", "dictated", "typed", "abc", "abc_other")


def load():
    runs = {}
    for p in sorted(c.RUNS.glob("[0-9]*-s2-*/summary.json")):
        m = json.loads(p.read_text())
        if m.get("experiment") == "S2" and m.get("complete"):
            runs[(m["format"], m["style"], m["rep"])] = m  # the latest finished run wins
    return runs


def mean(xs):
    return sum(xs) / len(xs) if xs else 0.0


def main():
    runs = load()
    for fmt in ("list", "story"):
        print(f"\n## {fmt}\n")
        print("| Style | Repeats | Surfaced, each run | Mean | True | Wrong | Mixed | Nothing | Words read | Words written | Cost | Seconds |")
        print("|---|---|---|---|---|---|---|---|---|---|---|---|")
        for st in STYLES:
            ms = [runs[k] for k in sorted(runs) if k[0] == fmt and k[1] == st]
            if not ms:
                continue
            acc = lambda s: mean([m["accuracy"][s] for m in ms])
            cost = lambda m: m["cost_usd"] + m.get("s1_cost_usd", 0)
            secs = lambda m: m["seconds"] + m.get("s1_seconds", 0)
            print(f"| `{st}` | {len(ms)} | {', '.join(str(m['surfaced_all']) for m in ms)} | {mean([m['surfaced_all'] for m in ms]):.1f} "
                  f"| {acc('true'):.1f} | {acc('wrong'):.1f} | {acc('mixed'):.1f} | {acc('nothing'):.1f} "
                  f"| {mean([m['words_to_read'] for m in ms]):.0f} | {mean([m['words_answered'] for m in ms]):.0f} "
                  f"| ${mean([cost(m) for m in ms]):.2f} | {mean([secs(m) for m in ms]):.0f} |")
        print("\n| Style | Wrong, each run | Wrong or mixed ids (runs) | Product surfaced | Engineering surfaced (of 5) | Engineering true | Surfaced or accepted |")
        print("|---|---|---|---|---|---|---|")
        for st in STYLES:
            ms = [runs[k] for k in sorted(runs) if k[0] == fmt and k[1] == st]
            if not ms:
                continue
            ids = {}
            for m in ms:
                for i in m["accuracy_ids"]["wrong"] + m["accuracy_ids"]["mixed"]:
                    ids[i] = ids.get(i, 0) + 1
            print(f"| `{st}` | {', '.join(str(m['accuracy']['wrong']) for m in ms)} "
                  f"| {', '.join(f'{i} ({n})' for i, n in sorted(ids.items(), key=lambda x: -x[1])) or 'none'} "
                  f"| {mean([m['product_behaviour'] for m in ms]):.1f} | {mean([m['engineering'] for m in ms]):.1f} "
                  f"| {mean([m['accuracy_engineering']['true'] for m in ms]):.1f} | {mean([m['surfaced_or_confirmed'] for m in ms]):.1f} |")
        print("\n| Style | Follow-up items | of them about something volunteered | Decisions first seen volunteered | Items tagged extra / reason / blur | Picks A / B / C / D / other |")
        print("|---|---|---|---|---|---|")
        for st in STYLES:
            ms = [runs[k] for k in sorted(runs) if k[0] == fmt and k[1] == st]
            if not ms:
                continue
            tags = " / ".join(f"{mean([m['tags'][t] for m in ms]):.0f}" for t in ("extra", "reason", "blur"))
            picks = " / ".join(f"{mean([m['picks'][p] for m in ms]):.0f}" for p in ("A", "B", "C", "D", "other")) if ms[0].get("picks") else ""
            print(f"| `{st}` | {mean([m['follow_up_items'] for m in ms]):.1f} | {mean([m['follow_ups_on_volunteered'] for m in ms]):.1f} "
                  f"| {mean([len(m['first_volunteered_ids']) for m in ms]):.1f} | {tags} | {picks} |")
        print("\nBy round, mean new decisions (items; client words written):\n")
        for st in STYLES:
            ms = [runs[k] for k in sorted(runs) if k[0] == fmt and k[1] == st]
            if not ms:
                continue
            cells = []
            for rnd in (1, 2, 3, 4, 5):
                xs = [x for m in ms for x in m["rounds"] if x["round"] == rnd]
                cells.append(f"r{rnd} {sum(len(x['new_ids']) for x in xs) / len(ms):.1f} ({sum(x['items'] for x in xs) / len(ms):.0f}; "
                             f"{sum(x['words_answered'] for x in xs) / len(ms):.0f})")
            print(f"- `{st}`: " + ", ".join(cells))
    print("\nRuns:\n")
    for k in sorted(runs):
        m = runs[k]
        print(f"- {k[0]} `{k[1]}` r{k[2]}: `{m['run']}`" + (f" (over `{m['source']}`)" if m.get("kind") else ""))
    spent = sum(m["cost_usd"] - (m.get("reused") or {}).get("cost_usd", 0) for m in runs.values())
    print(f"\nNew spend in finished S2 runs: ${spent:.2f}; ledger: ${c.spent():.2f}")


if __name__ == "__main__":
    main()
