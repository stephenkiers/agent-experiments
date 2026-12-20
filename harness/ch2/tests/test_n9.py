#!/usr/bin/env python3
"""Free stub tests for n9.py and n9_faults.py: no model call, and nothing written to the real ledger."""
import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

CH2 = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CH2))


class Parts(unittest.TestCase):
    def test_test_diff(self):
        import n9
        before = {"tests/test_a.py": "class T:\n def test_a(self):\n  self.assertEqual(1, 1)\n"
                                     " def test_b(self):\n  self.assertTrue(x)\n def test_c(self):\n  assert y\n"}
        after = {"tests/test_a.py": "class T:\n def test_a(self):\n  self.assertEqual(1, 2)\n"
                                    " def test_new(self):\n  self.assertTrue(z)\n",
                 "tests/test_c.py": "class U:\n def test_c(self):\n  assert y\n"}
        d = n9.test_diff(before, after)
        self.assertEqual(d["tests_edited"], ["tests/test_a.py::T.test_a"])
        self.assertEqual(d["tests_deleted"], ["tests/test_a.py::T.test_b"])
        self.assertEqual(d["tests_moved"], 1)
        self.assertEqual(d["assertions_removed_or_changed"], 2)
        self.assertEqual(n9.test_diff(before, before)["assertions_removed_or_changed"], 0)

    def test_lost(self):
        import n9
        stages = [{"upto": 0, "failed": ["A1"]}, {"upto": 1, "failed": ["A1", "A2"]},
                  {"upto": 2, "failed": ["A2", "X2", "X1"]}]
        n9.lost(stages)
        self.assertEqual(stages[1]["newly_broken"], ["A2"])
        self.assertEqual(stages[2]["newly_broken"], ["X1"])
        self.assertEqual(stages[2]["broken_now"], ["A2", "X1"])

    def test_mutants(self):
        import n9_faults as f
        src = "def g(a):\n    if a == 1 and not a:\n        a.x = 2\n        print(True)\n    return a\n"
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "m.py").write_text(src)
            found = f.candidates(tmp)
            self.assertEqual(sorted(x[2] for x in found),
                             sorted(["number", "compare", "not", "and-or", "number", "drop-store", "bool",
                                     "drop-call"]))
            import ast
            same = ast.unparse(ast.parse(src))
            self.assertTrue(all(f.mutate(src, x[1]) != same for x in found))


class Smoke(unittest.TestCase):
    def test_whole_run_on_stubs(self):
        real = CH2.parent.parent / "private" / "ch2-spend.jsonl"
        before = real.read_text() if real.exists() else ""
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, BENCH_SMOKE_DIR=tmp, BENCH_LEDGER=str(real))
            p = subprocess.run([sys.executable, str(CH2 / "n9.py"), "--smoke"], capture_output=True, text=True,
                               env=env, timeout=900)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            got = [json.loads(x.read_text()) for x in Path(tmp, "runs", "ch2").glob("*-n9-*/summary.json")]
            self.assertEqual(len(got), 12, p.stdout)
            self.assertTrue(all(s["complete"] for s in got), [s.get("failed") for s in got])
        self.assertEqual(before, real.read_text() if real.exists() else "")


if __name__ == "__main__":
    unittest.main()
