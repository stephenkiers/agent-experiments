"""GAP3 (queue/tests/250-GAP3.md): do a person's own people and one real bill find different product gaps,
and does one call hold both? Asking only. GAP2's harness, marker and keys, with other arms.

  BENCH_EXP=GAP3 BENCH_CAP=15 python3 harness/gap3/run.py
  python3 harness/gap3/run.py --table | --text
"""
import json, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "gap2"))
import run as g  # noqa: E402

c = g.c
FACING = c.ROOT / "agent-facing" / "gap3"
g.RUNS = c.ROOT / "runs" / "gap3"
g.ARMS = ["reallife", "people", "bill", "people-bill", "people-bill-open", "two-calls"]
PEOPLE, BILL = g.read(g.FACING / "PERSONAS.md"), g.read(g.GAP1 / "RECEIPT.md")
Q_PLAIN, Q_PEOPLE, Q_OPEN = g.read(g.GAP1 / "Q-reallife.md"), g.read(g.FACING / "Q-personas-given.md"), g.read(FACING / "Q-people-open.md")


def prompt(arm):
    """`reallife` and `bill` are GAP1's prompts word for word; `people` is GAP2's `personas-given`."""
    parts = [g.HEAD, "=====", g.tickets(), "====="]
    if arm in ("people", "people-bill", "people-bill-open"):
        parts += [PEOPLE, "====="]
    if arm in ("bill", "people-bill", "people-bill-open"):
        parts += [BILL, "====="]
    parts.append({"reallife": Q_PLAIN, "bill": Q_PLAIN, "people-bill-open": Q_OPEN}.get(arm, Q_PEOPLE))
    return "\n\n".join(parts)


g.prompt = prompt
_one = g.one


def one(arm, n):
    """`two-calls` is a fresh `people` call and a fresh `bill` call; the marker reads both lists, unmerged."""
    if arm != "two-calls":
        return _one(arm, n)
    folder = g.RUNS / f"{arm}-{n}"
    if (folder / "record.json").exists():
        return
    folder.mkdir(parents=True, exist_ok=True)
    calls, lists = [], []
    for part in ("people", "bill"):
        pf = folder / f"part-{part}"
        pf.mkdir(exist_ok=True)
        p = prompt(part)
        (pf / "prompt.md").write_text(p)
        text, rec = c.ask(p, g.SONNET, what=f"gap3 {arm}-{n} {part}", budget="1")
        (pf / "reply.md").write_text(text)
        calls.append(g.strip(rec))
        lists.append(text.strip())
    lst = "FIRST LIST\n\n" + lists[0] + "\n\nSECOND LIST\n\n" + lists[1]
    (folder / "list.md").write_text(lst + "\n")
    out = dict(calls[-1])
    out.update(arm=arm, repeat=n, entries=g.entries(lst), words=len(lst.split()), reply_words=len(lst.split()),
               calls=2, cost_usd=sum(r.get("cost_usd") or 0 for r in calls), at=time.strftime("%Y-%m-%dT%H:%M:%S"))
    (folder / "record.json").write_text(json.dumps(out, indent=1))


def table():
    g.table()
    for name in ("MEASURES.md", "EXTRAS.md"):
        f = g.RUNS / name
        if f.exists():
            f.write_text(f.read_text().replace("# GAP2", "# GAP3").replace("harness/gap2/run.py", "harness/gap3/run.py"))


def main():
    if "--text" in sys.argv:
        for a in g.ARMS[:5]:
            print(a, len(prompt(a).split()), "words")
        print("reallife as GAP1's:", prompt("reallife") == "\n\n".join([g.HEAD, "=====", g.tickets(), "=====", Q_PLAIN]))
        sys.path.insert(0, str(HERE.parent / "gap1"))
        import importlib.util
        spec = importlib.util.spec_from_file_location("gap1run", HERE.parent / "gap1" / "run.py")
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        print("bill as GAP1's reallife-receipt:", prompt("bill") == m.prompt("reallife-receipt"))
        return
    if "--table" not in sys.argv:
        g.RUNS.mkdir(parents=True, exist_ok=True)
        with ThreadPoolExecutor(4) as ex:
            list(ex.map(lambda j: one(*j), [(a, n) for n in range(1, g.REPEATS + 1) for a in g.ARMS]))
        fs = g.folders()
        with ThreadPoolExecutor(4) as ex:
            list(ex.map(lambda j: g.mark(*j), [(f, m) for f in fs for m in range(1, g.MARKS + 1)]))
        with ThreadPoolExecutor(4) as ex:
            list(ex.map(g.extras, fs))
        g.pool()
    table()


if __name__ == "__main__":
    main()
