"""Harness tests on fake models and fake checks. No model call, no spend. Run: python3 -m unittest discover -s harness/ch2/tests

Each test runs the code in a child process with a temp private dir, ledger, runs dir and work dir, so nothing
leaks into the repo or the real ledger."""
import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

CH2 = Path(__file__).resolve().parent.parent


def env_for(tmp, **extra):
    e = dict(os.environ)
    e.update({"BENCH_STUB": "1", "BENCH_NO_COMMIT": "1", "BENCH_PRIVATE": f"{tmp}/private",
              "BENCH_RUNS_DIR": f"{tmp}/runs", "BENCH_WORK": f"{tmp}/work",
              "BENCH_LEDGER": f"{tmp}/private/spend.jsonl", "BENCH_EXP": "T", "BENCH_CAP": "80"})
    e.pop("BENCH_PRODUCT", None)
    e.update(extra)
    return e


def py(code, tmp, **extra):
    return subprocess.run([sys.executable, "-c", code], cwd=CH2, env=env_for(tmp, **extra), capture_output=True, text=True)


class Ledger(unittest.TestCase):
    def test_reserve_settle_cap_and_missing_cost(self):
        with tempfile.TemporaryDirectory() as tmp:
            code = """
import common as c, json
r = c.reserve("a", 10.0)
assert abs(c.spent() - 10.0) < 1e-9          # held at the full allowance
r.settle(3.0)
assert abs(c.spent() - 3.0) < 1e-9
r2 = c.reserve("b", 5.0)
r2.settle(None)                              # no cost reported: the reservation stands, flagged
rows = [json.loads(x) for x in open(c.LEDGER)]
assert any(x.get("missing_cost") for x in rows), rows
assert abs(c.spent() - 8.0) < 1e-9
try:
    c.reserve("c", 80.0); raise SystemExit("over the cap was allowed")
except c.CapReached:
    pass
"""
            p = py(code, tmp)
            self.assertEqual(p.returncode, 0, p.stderr)

    def test_exp_scope(self):
        with tempfile.TemporaryDirectory() as tmp:
            code = "import common as c; c.reserve('a', 4.0).settle(4.0); print(c.spent())"
            self.assertEqual(py(code, tmp, BENCH_EXP="A").stdout.strip(), "4.0")
            self.assertEqual(py("import common as c; print(c.spent())", tmp, BENCH_EXP="B").stdout.strip(), "0.0")


    def test_answerer_allowance_is_settable(self):
        code = """
import common as c, answerer, json
answerer.answer(["May a guest come?"])
answerer.mark([("May a guest come?", "Yes.")])
print(json.dumps([r["usd"] for r in map(json.loads, open(c.LEDGER)) if r.get("kind") == "reserve"]))
"""
        for env, want in (({}, 4.0), ({"BENCH_ANSWERER_BUDGET": "1"}, 1.0)):
            with tempfile.TemporaryDirectory() as tmp:
                p = py(code, tmp, BENCH_PRODUCT="cabins", **env)
                self.assertEqual(p.returncode, 0, p.stderr)
                self.assertEqual(json.loads(p.stdout), [want, want])


class Records(unittest.TestCase):
    def test_ceiling_record_has_no_bench_words(self):
        code = """
import stage2, common as c
txt = open(c.ROOT / 'hidden/ch2/domains/cabins/DECISIONS.md').read() if (c.ROOT / 'hidden/ch2/domains/cabins/DECISIONS.md').exists() else None
if txt is None: raise SystemExit(0)
out = stage2.ceiling_record(txt)
for w in ('Check |', 'hidden/', 'DECISIONS.md', 'asked how'):
    assert w not in out, w
"""
        with tempfile.TemporaryDirectory() as tmp:
            p = py(code, tmp)
            self.assertEqual(p.returncode, 0, p.stderr)

    def test_scoring_aggregate_flip_and_infra(self):
        code = """
import scoring
runs = [{"results": {"A": {"ok": True, "why": ""}, "B": {"ok": False, "why": "the server did not start"}}},
        {"results": {"A": {"ok": False, "why": "expected 3"}, "B": {"ok": True, "why": ""}}},
        {"results": {"A": {"ok": True, "why": ""}, "B": {"ok": True, "why": ""}}}]
agg = scoring.aggregate(runs)
assert agg["A"]["matched"] and agg["A"]["flip"], agg
assert agg["B"]["matched"] and agg["B"]["infra_runs"] == 1, agg
assert scoring.is_infra("the server did not start")
assert not scoring.is_infra("expected 3 got 4")
"""
        with tempfile.TemporaryDirectory() as tmp:
            p = py(code, tmp)
            self.assertEqual(p.returncode, 0, p.stderr)


class Runner(unittest.TestCase):
    def test_dry_run_prints_plan_and_estimate(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = subprocess.run([sys.executable, "ticket_size.py", "--dry-run"], cwd=CH2, env=env_for(tmp),
                               capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertIn("estimated total", p.stdout)
            self.assertIn("planned:all3:3", p.stdout)
            self.assertFalse(os.path.exists(f"{tmp}/private/spend.jsonl"))

    def test_smoke_and_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = env_for(tmp, BENCH_SMOKE_DIR=tmp)
            first = subprocess.run([sys.executable, "ticket_size.py", "--smoke"], cwd=CH2, env=env,
                                   capture_output=True, text=True)
            self.assertEqual(first.returncode, 0, first.stderr + first.stdout[-800:])
            results = json.loads(Path(f"{tmp}/runs/ticket-size-T/results.json").read_text())
            self.assertIn("cabins", results["conditions"])
            rows = [json.loads(x) for x in Path(f"{tmp}/runs/ticket-size-T/units.jsonl").read_text().splitlines()]
            self.assertFalse([r for r in rows if r.get("status") == "gate-failed"], "the gate failed")
            self.assertTrue([r for r in rows if r.get("status") == "done" and r.get("kind") != "gate"], "no build finished")
            n = len(Path(f"{tmp}/runs/ticket-size-T/units.jsonl").read_text().splitlines())
            second = subprocess.run([sys.executable, "ticket_size.py", "--smoke"], cwd=CH2, env=env,
                                    capture_output=True, text=True)
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertEqual(len(Path(f"{tmp}/runs/ticket-size-T/units.jsonl").read_text().splitlines()), n)
            self.assertNotIn("run floor", second.stdout)


if __name__ == "__main__":
    unittest.main()
