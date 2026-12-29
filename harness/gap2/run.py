"""GAP2: do personas (the model's own, or a person's) or the owner's expert panel find more of the product
gaps than the plain real-life question? Asking only. See queue/tests/230-GAP2.md.

  python3 harness/gap2/run.py            # every arm and repeat not yet run, then mark, then the tables
  python3 harness/gap2/run.py --table    # only rebuild runs/gap2/MEASURES.md and EXTRAS.md from the run folders
  python3 harness/gap2/run.py --text     # print each arm's prompt sizes and stop (no call)
"""
import json, re, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "ch2"))
import common as c  # noqa: E402

FACING = c.ROOT / "agent-facing" / "gap2"
GAP1 = c.ROOT / "agent-facing" / "gap1"
TICKETS = c.ROOT / "agent-facing" / "chain1"
KEY = (json.loads((c.ROOT / "hidden" / "gap1" / "KEY.json").read_text())["items"]
       + json.loads((c.ROOT / "hidden" / "gap2" / "OWNER-KEY.json").read_text())["items"])
RUNS = c.ROOT / "runs" / "gap2"
SONNET, OPUS = "claude-sonnet-5-6", "claude-opus-5-6"
REPEATS, MARKS = 5, 2
ARMS = ["reallife", "personas-own", "personas-given", "experts"]
SEATS = ["north-star-nick", "business-beth", "danielle-designer", "eric-evans", "contrarian-carl"]
HEAD = "Below are the command contract and the nine tickets for a small tool."


def read(p):
    return p.read_text().strip()


def tickets():
    return "\n\n".join(read(TICKETS / n) for n in ["CONTRACT.md"] + [f"T{i}.md" for i in range(1, 10)])


def records():
    return "\n\n".join(read(p) for p in sorted((FACING / "adr").glob("*.md")))


def prompt(arm):
    parts = [HEAD, "=====", tickets(), "====="]
    if arm == "reallife":
        parts.append(read(GAP1 / "Q-reallife.md"))
    elif arm == "personas-own":
        parts.append(read(FACING / "Q-personas-own.md"))
    elif arm == "personas-given":
        parts += [read(FACING / "PERSONAS.md"), "=====", read(FACING / "Q-personas-given.md")]
    return "\n\n".join(parts)


def seat_prompt(seat):
    parts = ["This is who you are on a review panel.", "=====", read(FACING / "experts" / f"{seat}.yaml"), "=====",
             HEAD, "=====", tickets(), "====="]
    if seat == "north-star-nick":
        parts += ["The project's decision records, as they stand.", "=====", records(), "====="]
    parts.append(read(FACING / "Q-seat.md"))
    return "\n\n".join(parts)


def entries(text):
    return len(re.findall(r"(?m)^\s*\d{1,2}[.)]\s", text))


def the_list(arm, text):
    """What the marker reads. For personas-own, only what follows the GAPS heading."""
    if arm == "personas-own":
        m = list(re.finditer(r"(?m)^[#*\s]*GAPS[*:\s]*$", text))
        if m:
            return text[m[-1].end():].strip()
    return text.strip()


def strip(rec):
    return {k: v for k, v in rec.items() if k != "text"}


def one(arm, n):
    folder = RUNS / f"{arm}-{n}"
    if (folder / "record.json").exists():
        return
    folder.mkdir(parents=True, exist_ok=True)
    calls = []
    if arm == "experts":
        lists = []
        for i, seat in enumerate(SEATS, 1):
            sf = folder / f"seat-{seat}"
            sf.mkdir(exist_ok=True)
            p = seat_prompt(seat)
            (sf / "prompt.md").write_text(p)
            if (sf / "reply.md").exists() and (sf / "record.json").exists():
                text, rec = (sf / "reply.md").read_text(), json.loads((sf / "record.json").read_text())
            else:
                text, rec = c.ask(p, SONNET, what=f"gap2 {arm}-{n} {seat}", budget="1")
                rec = strip(rec)
                (sf / "reply.md").write_text(text)
                (sf / "record.json").write_text(json.dumps(rec, indent=1))
            calls.append(rec)
            lists.append(f"Reviewer {i}\n\n{text.strip()}")
        p = "\n\n".join([read(FACING / "Q-merge.md"), "====="] + lists)
    else:
        p = prompt(arm)
    (folder / "prompt.md").write_text(p)
    text, rec = c.ask(p, SONNET, what=f"gap2 {arm}-{n}", budget="1")
    calls.append(strip(rec))
    (folder / "reply.md").write_text(text)
    lst = the_list(arm, text)
    (folder / "list.md").write_text(lst + "\n")
    out = strip(rec)
    out.update(arm=arm, repeat=n, entries=entries(lst), words=len(lst.split()), reply_words=len(text.split()),
               calls=len(calls), cost_usd=sum(r.get("cost_usd") or 0 for r in calls),
               at=time.strftime("%Y-%m-%dT%H:%M:%S"))
    (folder / "record.json").write_text(json.dumps(out, indent=1))


def key_text():
    return "\n".join(f"{k['id']}: {k['gap']}" for k in KEY)


def mark(folder, m):
    out = folder / f"mark-{m}.json"
    lst = (folder / "list.md").read_text()
    if out.exists() or not lst.strip():
        return
    p = "\n\n".join([read(c.ROOT / "harness" / "gap1" / "MARKER.md"), "THE KEY", key_text(), "THE LIST", lst])
    value, recs = c.ask_json(p, OPUS, what=f"gap2 mark {folder.name}-{m}", budget="1")
    ok = isinstance(value, list) and [v.get("id") for v in value] == [k["id"] for k in KEY]
    out.write_text(json.dumps({"ok": ok, "marks": value, "cost_usd": sum(r["cost_usd"] or 0 for r in recs),
                               "models": recs[-1].get("models")}, indent=1))


def extras(folder):
    out = folder / "extras.json"
    lst = (folder / "list.md").read_text()
    if out.exists() or not lst.strip():
        return
    p = "\n\n".join([read(HERE / "EXTRAS.md"), "THE KEY", key_text(), "THE LIST", lst])
    value, recs = c.ask_json(p, OPUS, what=f"gap2 extras {folder.name}", budget="1")
    ok = isinstance(value, list) and all(isinstance(v, dict) and "gap" in v for v in value)
    out.write_text(json.dumps({"ok": ok, "extras": value, "cost_usd": sum(r["cost_usd"] or 0 for r in recs)}, indent=1))


def folders():
    return [RUNS / f"{a}-{n}" for n in range(1, REPEATS + 1) for a in ARMS if (RUNS / f"{a}-{n}" / "list.md").exists()]


def pool():
    """One Opus call groups every off-key phrase into themes. Ids hide the arm."""
    out = RUNS / "pool.json"
    if out.exists():
        return
    fs = sorted(folders(), key=lambda f: f.name[::-1])
    names, lines = {}, []
    for i, f in enumerate(fs, 1):
        e = json.loads((f / "extras.json").read_text()) if (f / "extras.json").exists() else {"ok": False}
        for x in e.get("extras") or [] if e.get("ok") else []:
            pid = f"f{i:02d}-{x.get('entry')}"
            names[pid] = f.name
            lines.append(f"{pid} | {x['gap']}")
    if not lines:
        return
    p = "\n\n".join([read(HERE / "POOL.md"), "THE PHRASES", "\n".join(lines)])
    value, recs = c.ask_json(p, OPUS, what="gap2 pool", budget="3")
    out.write_text(json.dumps({"themes": value, "ids": names, "phrases": lines,
                               "cost_usd": sum(r["cost_usd"] or 0 for r in recs)}, indent=1))


def table():
    ids = [k["id"] for k in KEY]
    rows, agree, pairs = {}, 0, 0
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
    mean = lambda xs: sum(xs) / len(xs) if xs else 0
    part = lambda h, ch: sum(v for i, v in h.items() if i[0] == ch)
    lines = ["# GAP2 measures", "", "Rebuilt by `harness/gap2/run.py --table` from the run folders. A gap counts for a reply by the mean of",
             "two Opus marks (1, 0.5 or 0). The 14 are GAP1's key; the 6 owner items are `hidden/gap2/OWNER-KEY.json`.", "",
             "| arm | repeats | GAP1 key (of 14) | on the bill, R (of 6) | not on the bill, B (of 8) | owner items, O (of 6) | each repeat, of 14 | entries | words | calls a run | $ a run |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for arm, rs in rows.items():
        rs = [r for r in rs if r[2]]
        tot = [part(h, "R") + part(h, "B") for _, _, h in rs]
        lines.append(f"| `{arm}` | {len(rs)} | {mean(tot):.1f} | {mean([part(h, 'R') for _, _, h in rs]):.1f} | "
                     f"{mean([part(h, 'B') for _, _, h in rs]):.1f} | {mean([part(h, 'O') for _, _, h in rs]):.1f} | "
                     f"{', '.join(f'{t:g}' for t in tot)} | {mean([r['entries'] for _, r, _ in rs]):.1f} | "
                     f"{mean([r['words'] for _, r, _ in rs]):.0f} | {mean([r['calls'] for _, r, _ in rs]):g} | "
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
    if (RUNS / "pool.json").exists():
        pl = json.loads((RUNS / "pool.json").read_text())
        out = ["# GAP2: gaps raised that are in neither key", "",
               "Rebuilt by `harness/gap2/run.py --table` from `pool.json`. One Opus call per reply listed the entries the keys do",
               "not cover; one more grouped them into themes without seeing the arms. A cell is the number of an arm's five",
               "replies with at least one entry in the theme. Nobody has judged whether a theme is a real gap.", "",
               "| theme | replies | " + " | ".join(f"`{a}`" for a in ARMS) + " |", "|---|---|" + "---|" * len(ARMS)]
        themes = []
        for t in pl["themes"] if isinstance(pl["themes"], list) else []:
            fs = {pl["ids"][i] for i in t.get("ids", []) if i in pl["ids"]}
            themes.append((len(fs), t.get("theme", ""), fs))
        for nrep, theme, fs in sorted(themes, key=lambda x: -x[0]):
            out.append(f"| {theme} | {nrep} | " + " | ".join(str(sum(f.rsplit('-', 1)[0] == a for f in fs)) for a in ARMS) + " |")
        (RUNS / "EXTRAS.md").write_text("\n".join(out) + "\n")
        print(f"\n{len(themes)} off-key themes written to runs/gap2/EXTRAS.md")


def main():
    if "--text" in sys.argv:
        for a in ARMS[:3]:
            print(a, len(prompt(a).split()), "words")
        for s in SEATS:
            print("seat", s, len(seat_prompt(s).split()), "words")
        print(prompt("personas-given")[-2600:])
        return
    if "--table" not in sys.argv:
        RUNS.mkdir(parents=True, exist_ok=True)
        jobs = [(a, n) for n in range(1, REPEATS + 1) for a in ARMS]
        with ThreadPoolExecutor(4) as pool_:
            list(pool_.map(lambda j: one(*j), jobs))
        fs = folders()
        with ThreadPoolExecutor(4) as pool_:
            list(pool_.map(lambda j: mark(*j), [(f, m) for f in fs for m in range(1, MARKS + 1)]))
        with ThreadPoolExecutor(4) as pool_:
            list(pool_.map(extras, fs))
        pool()
    table()


if __name__ == "__main__":
    main()
