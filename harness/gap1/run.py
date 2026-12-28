"""GAP1: asked what real life does to a tool like this, does a model raise product gaps it does not raise
from the tickets alone? Asking only. See queue/tests/180-GAP1.md.

  python3 harness/gap1/run.py            # every arm and repeat not yet run, then mark, then the table
  python3 harness/gap1/run.py --table    # only rebuild runs/gap1/MEASURES.md from the run folders
"""
import json, re, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "ch2"))
import common as c  # noqa: E402

FACING = c.ROOT / "agent-facing" / "gap1"
TICKETS = c.ROOT / "agent-facing" / "chain1"
KEY = json.loads((c.ROOT / "hidden" / "gap1" / "KEY.json").read_text())["items"]
RUNS = c.ROOT / "runs" / "gap1"
SONNET, HAIKU, OPUS = "claude-sonnet-5-6", "claude-haiku-5-5", "claude-opus-5-6"
REPEATS = 5
# arm: (question file, receipt shown, model)
ARMS = {"build": ("Q-build.md", False, SONNET), "build-receipt": ("Q-build.md", True, SONNET),
        "reallife": ("Q-reallife.md", False, SONNET), "reallife-receipt": ("Q-reallife.md", True, SONNET),
        "reallife-haiku": ("Q-reallife.md", False, HAIKU)}
MARKS = 2


def tickets():
    names = ["CONTRACT.md"] + [f"T{i}.md" for i in range(1, 10)]
    return "\n\n".join((TICKETS / n).read_text().strip() for n in names)


def prompt(arm):
    q, receipt, _ = ARMS[arm]
    parts = ["Below are the command contract and the nine tickets for a small tool.", "=====", tickets(), "====="]
    if receipt:
        parts += [(FACING / "RECEIPT.md").read_text().strip(), "====="]
    parts.append((FACING / q).read_text().strip())
    return "\n\n".join(parts)


def entries(text):
    return len(re.findall(r"(?m)^\s*\d{1,2}[.)]\s", text))


def one(arm, n):
    folder = RUNS / f"{arm}-{n}"
    if (folder / "record.json").exists():
        return
    folder.mkdir(parents=True, exist_ok=True)
    p = prompt(arm)
    (folder / "prompt.md").write_text(p)
    text, rec = c.ask(p, ARMS[arm][2], what=f"gap1 {arm}-{n}", budget="1")
    (folder / "reply.md").write_text(text)
    rec = {k: v for k, v in rec.items() if k != "text"}
    rec.update(arm=arm, repeat=n, entries=entries(text), words=len(text.split()), at=time.strftime("%Y-%m-%dT%H:%M:%S"))
    (folder / "record.json").write_text(json.dumps(rec, indent=1))


def mark(folder, m):
    out = folder / f"mark-{m}.json"
    reply = (folder / "reply.md").read_text()
    if out.exists() or not reply.strip():
        return
    key = "\n".join(f"{k['id']}: {k['gap']}" for k in KEY)
    p = "\n\n".join([(HERE / "MARKER.md").read_text().strip(), "THE KEY", key, "THE LIST", reply])
    value, recs = c.ask_json(p, OPUS, what=f"gap1 mark {folder.name}-{m}", budget="1")
    ok = isinstance(value, list) and [v.get("id") for v in value] == [k["id"] for k in KEY]
    out.write_text(json.dumps({"ok": ok, "marks": value, "cost_usd": sum(r["cost_usd"] or 0 for r in recs),
                               "models": recs[-1].get("models")}, indent=1))


def table():
    ids = [k["id"] for k in KEY]
    rows, lines, agree, pairs = {}, [], 0, 0
    for arm in ARMS:
        for n in range(1, REPEATS + 1):
            f = RUNS / f"{arm}-{n}"
            if not (f / "record.json").exists():
                continue
            rec = json.loads((f / "record.json").read_text())
            ms = [json.loads((f / f"mark-{m}.json").read_text()) for m in range(1, MARKS + 1) if (f / f"mark-{m}.json").exists()]
            ms = [{x["id"]: bool(x["raised"]) for x in m["marks"]} for m in ms if m["ok"]]
            if len(ms) == 2:
                agree += sum(ms[0][i] == ms[1][i] for i in ids); pairs += len(ids)
            hit = {i: sum(m[i] for m in ms) / len(ms) for i in ids} if ms else None
            rows.setdefault(arm, []).append((n, rec, hit))
    lines += ["# GAP1 measures", "", "Rebuilt by `harness/gap1/run.py --table` from the run folders. A gap counts for a reply by the mean of",
              "two Opus marks (1, 0.5 or 0).", "",
              "| arm | repeats | key gaps raised (of 14) | on the bill, R (of 6) | not on the bill, B (of 8) | each repeat | entries | words | $ a reply |",
              "|---|---|---|---|---|---|---|---|---|"]
    mean = lambda xs: sum(xs) / len(xs) if xs else 0
    for arm, rs in rows.items():
        rs = [r for r in rs if r[2]]
        tot = [sum(h.values()) for _, _, h in rs]
        R = [sum(v for i, v in h.items() if i[0] == "R") for _, _, h in rs]
        B = [sum(v for i, v in h.items() if i[0] == "B") for _, _, h in rs]
        lines.append(f"| `{arm}` | {len(rs)} | {mean(tot):.1f} | {mean(R):.1f} | {mean(B):.1f} | {', '.join(f'{t:g}' for t in tot)} | "
                     f"{mean([r['entries'] for _, r, _ in rs]):.1f} | {mean([r['words'] for _, r, _ in rs]):.0f} | "
                     f"{mean([r['cost_usd'] or 0 for _, r, _ in rs]):.3f} |")
    lines += ["", "## Each gap: in how many of an arm's replies it was raised", "", "| gap | " + " | ".join(f"`{a}`" for a in rows) + " |",
              "|---|" + "---|" * len(rows)]
    for k in KEY:
        cells = []
        for arm, rs in rows.items():
            rs = [r for r in rs if r[2]]
            cells.append(f"{sum(h[k['id']] for _, _, h in rs):g} of {len(rs)}")
        lines.append(f"| {k['id']} {k['gap'].split(':')[0][:60]} | " + " | ".join(cells) + " |")
    lines += ["", f"The two marks agreed on {agree} of {pairs} gap-by-reply calls." if pairs else ""]
    (RUNS / "MEASURES.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


def main():
    if "--table" not in sys.argv:
        RUNS.mkdir(parents=True, exist_ok=True)
        jobs = [(a, n) for n in range(1, REPEATS + 1) for a in ARMS]
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda j: one(*j), jobs))
        folders = [RUNS / f"{a}-{n}" for a, n in jobs if (RUNS / f"{a}-{n}" / "reply.md").exists()]
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda j: mark(*j), [(f, m) for f in folders for m in range(1, MARKS + 1)]))
    table()


if __name__ == "__main__":
    main()
