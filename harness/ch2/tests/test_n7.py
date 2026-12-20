#!/usr/bin/env python3
"""Free stub tests for n7.py: no model call, and nothing written to the real ledger."""
import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

CH2 = Path(__file__).resolve().parent.parent


class Smoke(unittest.TestCase):
    def test_stop_rule(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, BENCH_SMOKE_DIR=tmp, BENCH_SMOKE_STOP="100")
            p = subprocess.run([sys.executable, str(CH2 / "n7.py"), "--smoke"], capture_output=True, text=True,
                               env=env, timeout=600)
            self.assertIn("STOP (stop rule)", p.stdout, p.stdout + p.stderr)
            out = json.loads((Path(tmp) / "runs" / "results.json").read_text())
            self.assertEqual(out["arms"]["blind"], [])

    def test_whole_run_on_stubs(self):
        real = CH2.parent.parent / "private" / "ch2-spend.jsonl"
        before = real.read_text() if real.exists() else ""
        with tempfile.TemporaryDirectory() as tmp:
            # a real ledger named in the environment must be overridden, not used
            env = dict(os.environ, BENCH_SMOKE_DIR=tmp, BENCH_LEDGER=str(real))
            p = subprocess.run([sys.executable, str(CH2 / "n7.py"), "--smoke"], capture_output=True, text=True,
                               env=env, timeout=600)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            self.assertNotIn("FAILED", p.stdout)
            out = json.loads((Path(tmp) / "runs" / "results.json").read_text())
            self.assertEqual({k: len(v) for k, v in out["arms"].items()},
                             {"build": 3, "fix": 3, "blind": 3, "record": 3}, p.stdout)
            self.assertEqual({r["checks"] for v in out["arms"].values() for r in v}, {97})  # stub adds `contract`
            runs = Path(tmp) / "runs" / "ch2-all3"
            for arm, has in (("blind", False), ("record", True)):
                seen = next(Path(tmp, "work").glob(f"*-s2-{arm}-r1-reviewer"))
                self.assertEqual((seen / "DECISIONS.md").exists(), has, arm)
                self.assertFalse((next(runs.glob(f"*-s2-{arm}-r1")) / "build" / "REVIEW.md").exists())
        after = real.read_text() if real.exists() else ""
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
