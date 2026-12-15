#!/usr/bin/env python3
"""Round 3 report: decisions surfaced per arm, and what each asker of a panel surfaced alone.

usage: personas_report.py      (reads runs/ch2, prints markdown)

"Alone" for an asker means: a counted decision surfaced in the run only by questions whose merged
`from` list names that asker and nobody else. Attribution is the merge model's, so it is approximate."""
import json, statistics, collections
import common as c
import stage1, summary

ARMS = ["five", "one55", "panel", "panelchar", "panelbest", "panelpicked", "panelworst", "critic", "second", "two", "twox", "mix", "panelx", "secondx", "lens2", "lens3", "lens7", "gapseat", "gapseat_odd", "futurelens", "futurelens_plus"]


def runs():
    out = collections.defaultdict(list)
    for p in sorted(c.RUNS.iterdir()):
        s = p / "summary.json"
        if not s.exists() or "-s1-" not in p.name:
            continue
        s = summary.recount(p, json.loads(s.read_text()))
        if s.get("complete") and s.get("answerer") == "strict" and s["arm"] in ARMS:
            out[s["arm"]].append((p, s))
    return out


def names(arm):
    if arm in stage1.PERSONA_SETS:
        return stage1.PERSONA_SETS[arm]
    if arm in ("two", "twox", "mix"):
        return [f"asker {i} ({m})" for i, m in enumerate(stage1.MODELS[arm], 1)]
    if arm in ("critic", "second", "secondx"):
        return ["draft"] + [f"adder {i}" for i in range(1, 6)]
    v = list(stage1.VIEWPOINTS)
    if arm in ("lens2", "lens3"):
        return v[:int(arm[-1])]
    if arm == "lens7":
        return v + list(stage1.EXTRA_VIEWPOINTS)
    if arm in ("gapseat", "gapseat_odd"):
        return v[:4] + ["gap seat"]
    if arm == "futurelens":
        return ["two years ahead" if k == "design for change" else k for k in v]
    if arm == "futurelens_plus":
        return v + ["two years ahead"]
    if arm == "five":
        return [f"asker {i}" for i in range(1, 6)]
    return list(stage1.VIEWPOINTS)


def main():
    by = runs()
    print("| Arm | Repeats | Surfaced of 40, each repeat | Mean | Range | Mean cost |\n|---|---|---|---|---|---|")
    for a in ARMS:
        if a not in by:
            continue
        v = [s["surfaced_all"] for _, s in by[a]]
        print(f"| `{a}` | {len(v)} | {', '.join(map(str, v))} | {statistics.mean(v):.1f} | {min(v)} to {max(v)} | "
              f"${statistics.mean(s['cost_usd'] for _, s in by[a]):.2f} |")
    for a in ARMS:
        if a not in by or a == "one55":
            continue
        who = names(a)
        alone, any_, asked = collections.Counter(), collections.Counter(), collections.Counter()
        for p, _ in by[a]:
            rows = [r for r in json.loads((p / "rows.json").read_text()) if r["round"] == 1]
            owners = collections.defaultdict(set)
            for r in rows:
                src = [i for i in r["from"] if isinstance(i, int) and 1 <= i <= len(who)]
                for i in src:
                    asked[i] += 1
                for d in r["revealed"]:
                    if d in c.NON_DEFAULT:
                        owners[d] |= set(src)
            for d, src in owners.items():
                for i in src:
                    any_[i] += 1
                if len(src) == 1:
                    alone[next(iter(src))] += 1
        n = len(by[a])
        print(f"\n**`{a}`** (round 1, mean per run over {n} runs)\n\n| Asker | Questions kept in the merged 40 | Decisions surfaced | Surfaced alone |\n|---|---|---|---|")
        for i, w in enumerate(who, 1):
            print(f"| {w} | {asked[i] / n:.1f} | {any_[i] / n:.1f} | {alone[i] / n:.1f} |")


if __name__ == "__main__":
    main()
