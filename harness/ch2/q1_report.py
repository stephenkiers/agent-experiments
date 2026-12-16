#!/usr/bin/env python3
"""Q1 tables from the stored run folders. Reads only; no model call. usage: q1_report.py"""
import json, re
import common as c


def load():
    runs = []
    for p in sorted(c.RUNS.glob("[0-9]*-q1-*/summary.json")):
        m = json.loads(p.read_text())
        m["stages"] = json.loads((p.parent / "stages.json").read_text())
        m["tests"] = sum(len(re.findall(r"^\s+def test_", f.read_text(), flags=re.M))
                         for f in (p.parent / "build" / "tests").rglob("*.py")) if (p.parent / "build" / "tests").exists() else None
        runs.append(m)
    return runs


def main():
    runs = load()
    print("| Run | Changes done | Checks passing at the end | Stages with a failure | Regressions (product checks) | Change checks failed at the end "
          "| Code lines (start 1,569) | Added | Test lines (start 308) | Own tests (start 14) | Copied blocks / lines | Judge (4 scores, total of 20) | Builder cost | Builder seconds |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for m in runs:
        f, j = m["final"], m.get("judge") or {}
        js = [j.get(k) for k in ("rules_apart", "domain_words", "small_parts", "maintainable")]
        print(f"| {m['run'][:4]} `{m['arm']}` r{m['rep']} | {len(m['stages']) - 1} | {f['passed']} of {f['checks']} "
              f"| {', '.join(map(str, m['stages_with_a_failure'])) or 'none'} | {', '.join(m['regressions_ever']) or 'none'} "
              f"| {', '.join(f['change_failed']) or 'none'} | {f['code_lines']:,} | +{f['code_lines'] - 1569} | {f['test_lines']:,} "
              f"| {m['tests']} | {f['copied_blocks']} / {f['copied_lines']} "
              f"| {' / '.join(map(str, js))}, {sum(x for x in js if x) if all(js) else '?'} | ${m['cost_usd']:.2f} | {m['seconds']:.0f} |")
    print("\nAfter each change: checks passing of those due / lines of code / copied blocks / cost of the change\n")
    print("| Change | " + " | ".join(f"{m['run'][:4]} `{m['arm']}` r{m['rep']}" for m in runs) + " |")
    print("|---|" + "---|" * len(runs))
    for n in range(0, max(len(m["stages"]) for m in runs)):
        cells = []
        for m in runs:
            s = m["stages"][n] if n < len(m["stages"]) else None
            cells.append(f"{s['passed']}/{s['checks']} · {s['code_lines']:,} · {s['copied_blocks']} · ${s['cost_usd']:.2f}"
                         + (f" · failed {', '.join(s['base_failed'] + s['change_failed'])}" if s and s["passed"] < s["checks"] else "") if s else "")
        print(f"| {n or 'start'} | " + " | ".join(cells) + " |")
    tidy = [m for m in runs if m["arm"] == "tidy"]
    if tidy:
        print("\nTidy sessions: lines the tidy commit added and removed, per change\n")
        print("| Run | " + " | ".join(str(n) for n in range(1, 9)) + " | Tidy cost | Tidy seconds |")
        print("|---|" + "---|" * 10)
        for m in tidy:
            cells = []
            for s in m["stages"][1:]:
                t = s.get("tidy_change") or ""
                a = re.search(r"(\d+) insertion", t)
                d = re.search(r"(\d+) deletion", t)
                cells.append(f"+{a.group(1) if a else 0} −{d.group(1) if d else 0}" if t else "no change")
            ts = [x for x in m["sessions"] if x["label"].startswith("tidy")]
            print(f"| {m['run'][:4]} r{m['rep']} | " + " | ".join(cells + [""] * (8 - len(cells)))
                  + f" | ${sum(x['cost_usd'] for x in ts):.2f} | {sum(x['wall_seconds'] for x in ts):.0f} |")
    print("\nWhy checks failed, where any did\n")
    for m in runs:
        for s in m["stages"]:
            for i, why in s.get("why", {}).items():
                print(f"- {m['run'][:4]} `{m['arm']}` r{m['rep']}, after change {s['change']}, {i}: {why}")


if __name__ == "__main__":
    main()
