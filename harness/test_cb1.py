#!/usr/bin/env python3
"""Free tests for harness/cb1.py: a fake `claude` on PATH, no model called. python3 harness/test_cb1.py"""
import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent

FAKE = '''#!/usr/bin/env python3
import glob, json, os, sys
if "--version" in sys.argv:
    print("fake"); sys.exit(0)
assert "--verbose" in sys.argv and "stream-json" in sys.argv
assert not any(k in os.environ for k in ("BENCH_LEDGER", "BENCH_EXP", "BENCH_CAP"))
answer = "\\n".join(f"{p}: {open(p).read().splitlines()[-1]}" for p in sorted(glob.glob("filler-*.txt"))[1:])
answer += "\\nfiller-01.txt: lost"
use = {"input_tokens": 1, "cache_read_input_tokens": 190000}
for e in [{"type": "system", "subtype": "init", "tools": ["Read"]},
          {"type": "assistant", "message": {"model": "m", "usage": use, "content": []}},
          {"type": "system", "subtype": "compact_boundary", "compact_metadata": {"trigger": "auto", "pre_tokens": 150000}},
          {"type": "result", "subtype": "success", "result": answer, "total_cost_usd": 0.25, "num_turns": 3}]:
    print(json.dumps(e))
'''


def run(tmp, *args, cap="8"):
    bin_dir = Path(tmp) / "bin"
    bin_dir.mkdir(exist_ok=True)
    (bin_dir / "claude").write_text(FAKE)
    (bin_dir / "claude").chmod(0o755)
    env = {k: v for k, v in os.environ.items() if not k.startswith("BENCH_")}
    env.update(PATH=f"{bin_dir}{os.pathsep}{env['PATH']}", BENCH_EXP="CB1", BENCH_CAP=cap,
               BENCH_LEDGER=f"{tmp}/private/spend.jsonl", BENCH_PRIVATE=f"{tmp}/private",
               BENCH_RUNS_DIR=f"{tmp}/runs", BENCH_WORK=f"{tmp}/work", BENCH_NO_COMMIT="1",
               CLAUDE_CONFIG_DIR=f"{tmp}/config")
    out = subprocess.run([sys.executable, str(HERE / "cb1.py"), *args], capture_output=True, text=True, env=env)
    runs = sorted((Path(tmp) / "runs" / "ch2").glob("*/summary.json"))
    return out, json.loads(runs[-1].read_text()) if runs else None


class CB1(unittest.TestCase):
    def test_window_reads_the_stream_and_settles_the_cost(self):
        with tempfile.TemporaryDirectory() as tmp:
            out, s = run(tmp, "window", "180000")
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertEqual(s["cost_usd"], 0.25)
            self.assertEqual(s["stream"]["compact_boundaries"][0]["preTokens"], 150000)
            self.assertEqual(s["stream"]["peak_context_tokens"], 190001)
            self.assertEqual(sorted(s["last_lines"].values()), ["correct"] * 10 + ["lost"])
            self.assertFalse(s["advisor_ok"])  # no transcript here, so line 4 cannot be shown
            rows = [json.loads(x) for x in Path(tmp, "private", "spend.jsonl").read_text().splitlines()]
            self.assertEqual([(r["kind"], r["usd"]) for r in rows], [("reserve", 2.5), ("settle", 0.25)])

    def test_three_copies_the_tree_and_tickets_and_scores(self):
        with tempfile.TemporaryDirectory() as tmp:
            out, s = run(tmp, "three")
            self.assertEqual(out.returncode, 0, out.stderr)
            checks = s["checks"]
            self.assertEqual(checks["domains"]["passed"], 50)
            failed = checks["signup_and_changes"]["failed"]
            self.assertTrue(failed and all(i.startswith("X") for i in failed), failed)  # nothing built yet
            work = next(Path(tmp, "work").iterdir())
            self.assertEqual(sorted(p.name for p in work.glob("CHANGE-*.md")), [f"CHANGE-{i}.md" for i in (1, 2, 3)])

    def test_cap_refuses_before_anything_starts(self):
        with tempfile.TemporaryDirectory() as tmp:
            out, s = run(tmp, "cap-refuse", cap="0.01")
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertTrue(s["refused"])
            self.assertEqual(s["sessions_started"], 0)
            self.assertIn("needs $0.05", s["why"])
            self.assertFalse(Path(tmp, "private", "spend.jsonl").exists())


if __name__ == "__main__":
    unittest.main()
