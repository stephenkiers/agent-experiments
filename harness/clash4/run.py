"""CLASH4 (queue/tests/220-CLASH4.md): CLASH3's tickets B1, B2 and L2, built with CLASH2's line (`gate`)
and with that line plus one sentence that sets a record's description apart from its decision
(`gate2`). Run with BENCH_EXP=CLASH4 BENCH_CAP=20 after `python3 harness/hi1/toolbox.py db-up`.
`--table` rebuilds the table only; `--text` prints the end of a `gate2` ticket. All else is CLASH3's."""
import importlib.util, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("clash3", HERE.parent / "clash3" / "run.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

r, k, c = m.r, m.k, m.c
MORE = ("A record also describes how things stand today. Where a ticket only adds to that description and goes "
        "against nothing the record decided, build it, bring the record up to date, and say so in QUESTIONS.md.")
m.ARMS, m.TICKETS = ("gate", "gate2"), ("B1", "B2", "L2")
r.ARMS, r.TICKETS = m.ARMS, m.TICKETS
r.RUNS = c.ROOT / "runs" / "clash4"
r.WORK = k.WORKROOT.parent / "CLASH4"
_text = m.ticket_text


def ticket_text(body, contract, stream, form, plan=None):
    """Both arms have CLASH2's line; `gate2` has one more sentence in the same bullet."""
    text = _text(body, contract, stream, "gate", plan)
    return text.rstrip("\n") + f" {MORE}\n" if form == "gate2" else text


k.ticket_text = ticket_text


def table():
    m.table()
    f = r.RUNS / "MEASURES.md"
    f.write_text(f.read_text().replace("CLASH3", "CLASH4").replace("clash3", "clash4"))


if __name__ == "__main__":
    if "--text" in sys.argv:
        print(k.ticket_text((r.FACING / "L2.md").read_text(), "(contract)", "sonnet", "gate2")[-700:])
    elif "--table" in sys.argv:
        table()
    else:
        m.main()
        table()
