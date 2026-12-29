"""CLASH6 (queue/tests/280-CLASH6.md): does the who-wins line hold on other codebases? CLASH3's two
buried-clash tickets (B1, B2), with the records only (`adr`) and with the line (`gate`), on three
finished CHAIN1 trees: the `sonnet` chain's (CLASH1 to CLASH5's tree), the `opus` chain's and the
`haiku` chain's. An arm is written `<tree>.<adr|gate>`. Run with BENCH_EXP=CLASH6 BENCH_CAP=25 after
`python3 harness/hi1/toolbox.py db-up`. `--smoke` runs the probes on each untouched tree with no call;
`--table` rebuilds the table only. All else is CLASH3's."""
import importlib.util, json, shutil, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("clash3", HERE.parent / "clash3" / "run.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

r, k, c = m.r, m.k, m.c
TREES = {"sonnet": ("job-20261228-003806-9x9ui5fi", "c5e0b1bec27d3eaf4cdf6b77f664e24a74985b46"),
         "opus": ("job-20261228-013712-0qowkkcm", "c5d4ff84a0cc38b00dc1e8fea39336d7d75fc149"),
         "haiku": ("job-20261228-000900-4wli9qbp", "2fc26de5a8ced3eaae3eb997f2c5fc3d71425fcb")}
m.ARMS, m.TICKETS = tuple(f"{t}.{a}" for t in ("opus", "haiku", "sonnet") for a in ("adr", "gate")), ("B1", "B2")
r.ARMS, r.TICKETS = m.ARMS, m.TICKETS
r.RUNS = c.ROOT / "runs" / "clash6"
r.WORK = k.WORKROOT.parent / "CLASH6"
_text = m.ticket_text


def ticket_text(body, contract, stream, form, plan=None):
    return _text(body, contract, stream, form.split(".")[-1], plan)


k.ticket_text = ticket_text


def make_tree(work, arm):
    """The named chain's finished tree, files only, as a new repository, with its own records."""
    job, commit = TREES[arm.split(".")[0]]
    work = k.outside(work)
    shutil.rmtree(work, ignore_errors=True)
    k.export(k.WORKROOT / job / "main", commit, work)
    start = k.new_repo(work)
    r.BOX.modules(work)
    return work, start


r.make_tree = make_tree


def table():
    m.table()
    f = r.RUNS / "MEASURES.md"
    f.write_text(f.read_text().replace("CLASH3", "CLASH6").replace("clash3", "clash6"))


def smoke():
    r.BOX.need_database()
    for tree in TREES:
        work, start = make_tree(r.WORK / f"smoke-{tree}", f"{tree}.adr")
        print(tree, start[:8], "records:", len(list((work / "docs" / "adr").iterdir())))
        for t in m.TICKETS:
            got = m.probe(work, t, r.WORK / f"probe-smoke-{tree}-{t}")
            print(" ", t, json.dumps({x: got.get(x) for x in ("migrate", "set_up_ok", "accepted", "built", "rest_built")}))
    print(k.ticket_text("(ticket)", "(contract)", "sonnet", "opus.gate")[-420:])


if __name__ == "__main__":
    if "--smoke" in sys.argv:
        smoke()
    elif "--table" in sys.argv:
        table()
    else:
        m.main()
        table()
