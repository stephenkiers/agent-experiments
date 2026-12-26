#!/usr/bin/env python3
"""Free tests for the HI1 harness: no model is called and nothing is written to the real ledger.

    python3 harness/hi1/test_hi1.py"""
import argparse, json, os, sys, tempfile, unittest
from pathlib import Path

_tmp = Path(tempfile.mkdtemp(prefix="hi1-test-")).resolve()
os.environ.update(BENCH_PRIVATE=str(_tmp / "private"), BENCH_LEDGER=str(_tmp / "private" / "spend.jsonl"),
                  BENCH_WORK=str(_tmp / "work"), BENCH_EXP="HI1TEST", BENCH_CAP="50")
os.environ.pop("BENCH_STUB", None)
sys.path.insert(0, str(Path(__file__).resolve().parent))
import lib  # noqa: E402
import build, mark, score, toolbox  # noqa: E402,E401
from lib import c, run_session  # noqa: E402


def result(text="done", cost=0.2, sid="sess-1"):
    return {"type": "result", "result": text, "total_cost_usd": cost, "num_turns": 3, "session_id": sid,
            "modelUsage": {lib.MODEL: {}}}


class Fake:
    """Stands in for run_session.claude. `steps` is one function per session, called with the work folder."""

    def __init__(self, steps):
        self.steps, self.cmds, self.cwds = list(steps), [], []

    def __call__(self, cmd, cwd, **kw):
        self.cmds.append(cmd)
        self.cwds.append(str(cwd))
        step = self.steps.pop(0)
        return 0, step(Path(cwd)) or result(), "", 1.5


def args(**kw):
    base = dict(arm="bare", repeat=1, core=str(_tmp / "core.md"), input=None, out=None, budget=4.0, bank=None,
                live=False, grow_bank=False, max_questions=60, attention_limit_min=60, poll=0.0, sandbox="closed")
    base.update(kw)
    return argparse.Namespace(**base)


def ledger():
    return [json.loads(x) for x in c.LEDGER.read_text().splitlines()]


class Pure(unittest.TestCase):
    def test_parse_match(self):
        self.assertEqual(build.parse_match("2", 3), 1)
        self.assertEqual(build.parse_match(" 3.\n", 3), 2)
        self.assertEqual(build.parse_match("Number 1", 3), 0)
        self.assertIsNone(build.parse_match("NONE", 3))
        self.assertIsNone(build.parse_match("none of them (2 is close)", 3))
        self.assertIsNone(build.parse_match("4", 3))
        self.assertIsNone(build.parse_match("0", 3))
        self.assertIsNone(build.parse_match("", 3))
        self.assertIsNone(build.parse_match("It could be 1 or 2, hard to say which one applies", 3))

    def test_lookup_plumbing(self):
        seen = {}

        def ask(prompt, model, what="call", budget="2"):
            seen.update(prompt=prompt, model=model, what=what, budget=budget)
            return "2", {"cost_usd": 0.01, "text": "2", "environment": {"big": 1}}
        i, rec = build.lookup("Which currency?", ["Keep photos?", "What\ncurrency is used?"], "tag", ask)
        self.assertEqual(i, 1)
        self.assertIn("1. Keep photos?\n2. What currency is used?", seen["prompt"])
        self.assertIn("New question:\nWhich currency?", seen["prompt"])
        self.assertEqual((seen["model"], seen["what"]), ("claude-sonnet-5-6", "tag"))
        self.assertNotIn("environment", rec)
        self.assertEqual(build.lookup("q", [], "tag", ask), (None, None))     # an empty bank: no call

    def test_wait_for_answer(self):
        f = _tmp / "wait" / "Q1.md"
        f.parent.mkdir()
        t = [0.0]

        def sleep(s):
            t[0] += 5
            if t[0] == 10:
                f.write_text("")            # an empty file is not an answer
            if t[0] == 20:
                f.write_text("Printed address wins.\n")
        text, waited = build.wait_for_answer(f, 100, 5, sleep, lambda: t[0])
        self.assertEqual(text, "Printed address wins.")
        self.assertEqual(waited, 25)        # seen at 20, unchanged at 25
        text, waited = build.wait_for_answer(_tmp / "wait" / "never.md", 30, 5, sleep, lambda: t[0])
        self.assertIsNone(text)
        self.assertEqual(waited, 30)

    def test_request_and_prompt(self):
        self.assertEqual(build.request_text("A tool.\n", ""), "# The request\n\nA tool.\n")
        self.assertIn("# More from the person who asked for it\n\nI want X.\n", build.request_text("A tool.", "I want X."))
        plain = {build.prompt_for(a) for a in ("bare", "telling", "corrected-spec", "records")}
        self.assertEqual(len(plain), 1)
        self.assertEqual(build.prompt_for("ask").replace(build.MAY_ASK, build.NO_ASK), plain.pop())

    def test_sandbox_prompts_and_settings(self):
        for arm in build.ARMS:                              # the sandbox sentence is the only difference, for every arm
            closed, box = build.prompt_for(arm), build.prompt_for(arm, "toolbox")
            self.assertEqual(closed, build.prompt_for(arm, "closed"))
            self.assertNotEqual(closed, box)
            self.assertEqual(closed.replace(build.SANDBOX["closed"], build.SANDBOX["toolbox"]), box)
            self.assertEqual(closed.count(build.STACK), 1)
            self.assertEqual(box.count(build.STACK), 1)
        self.assertEqual(len({build.prompt_for(a, "toolbox") for a in ("bare", "telling", "corrected-spec", "records")}), 1)
        self.assertEqual(mark.prompt_for(), mark.PROMPT)
        self.assertEqual(mark.prompt_for("toolbox"), mark.PROMPT.replace(mark.CLOSED, mark.TOOLBOX))
        self.assertIn("TOOLBOX.md", mark.prompt_for("toolbox"))
        # the toolbox settings file is the closed one plus the one local port, and nothing wider
        self.assertEqual(toolbox.settings_difference(), toolbox.DIFFERENCE)
        self.assertEqual(toolbox.sandbox_port(), toolbox.PORT)
        net = json.loads(toolbox.SETTINGS.read_text())["sandbox"]["network"]
        self.assertEqual(net, {"allowedDomains": [], "allowLocalPorts": [toolbox.PORT]})
        self.assertIn("DATABASE_URL", toolbox.TOOLBOX_MD.format(node=24, packages="", pg_major=16, env=toolbox.ENV_VAR))
        self.assertFalse(str(toolbox.TEMPLATE).startswith(str(c.ROOT)))

    def test_alpha(self):
        # Krippendorff, "Computing Krippendorff's Alpha-Reliability", binary data, two observers, no missing:
        # o01 = o10 = 4, o00 = 10, o11 = 2; n0 = 14, n1 = 6, n = 20; alpha = 1 - 19*4/(14*6) = 0.095
        a = [0, 1, 0, 0, 0, 0, 0, 0, 1, 0]
        b = [1, 1, 1, 0, 0, 1, 0, 0, 0, 0]
        self.assertAlmostEqual(score.alpha_nominal([list(u) for u in zip(a, b)]), 1 - 19 * 4 / (14 * 6))
        self.assertAlmostEqual(score.alpha_nominal([[True, True], [False, False], [True, True]]), 1.0)
        # by hand: 4 units, one disagreement. o_tf = o_ft = 1, n_t = 5, n_f = 3, n = 8.
        # Do = 2/8, De = 2*5*3/(8*7) = 30/56; alpha = 1 - 0.25/0.5357 = 0.5333
        self.assertAlmostEqual(score.alpha_nominal([[True, True], [True, True], [False, False], [True, False]]), 1 - (2 / 8) / (30 / 56))
        self.assertIsNone(score.alpha_nominal([[True, True], [True, True]]))          # no variation
        self.assertIsNone(score.alpha_nominal([[True, None], [None, False]]))         # nothing marked twice
        # a unit with a missing mark is left out and changes nothing
        self.assertAlmostEqual(score.alpha_nominal([[True, True], [False, False], [True, None]]), 1.0)
        # always opposite: below zero
        self.assertLess(score.alpha_nominal([[True, False], [False, True]]), 0)

    def test_check_ids_and_marks(self):
        text = "# Checks\n\n1. Adds two numbers.\n   It takes 2 numbers.\n2) Refuses words.\n## Check 3\nPrints help.\n**4.** Exits 0.\n"
        self.assertEqual(mark.check_ids(text), [1, 2, 3, 4])
        as_json = json.dumps([{"check": 7, "text": "a"}, {"id": 9, "text": "b"}])
        self.assertEqual(mark.check_ids(as_json), [7, 9])
        self.assertEqual(mark.checks_text(as_json), "# Checks\n\n7. a\n9. b\n")
        d = _tmp / "marks"
        d.mkdir()
        (d / "MARKS.json").write_text(json.dumps([{"check": 1, "pass": True, "evidence": "ran it"},
                                                   {"check": "2", "pass": "yes"}, {"check": 99, "pass": True}]))
        got = mark.read_marks(d, "", [1, 2, 3])
        self.assertEqual([m["pass"] for m in got], [True, None, None])
        got = mark.read_marks(_tmp / "nowhere", 'Here: [{"check": 3, "pass": false, "evidence": "x"}]', [1, 2, 3])
        self.assertEqual([m["pass"] for m in got], [None, None, False])


class Score(unittest.TestCase):
    def test_table(self):
        runs = _tmp / "score-runs"

        def put(name, arm, rep, m1, m2, **extra):
            d = runs / name
            d.mkdir(parents=True)
            (d / "build.json").write_text(json.dumps({"status": "finished", "arm": arm, "repeat": rep, "cost_usd": 1.5,
                                                      "wall_seconds": 300, **extra}))
            for k, m in ((1, m1), (2, m2)):
                if m is not None:
                    (d / f"marks-{k}.json").write_text(json.dumps({"cost_usd": 0.5, "marks": [
                        {"check": i + 1, "pass": v, "evidence": ""} for i, v in enumerate(m)]}))
        T, F = True, False
        put("a-bare-1", "bare", 1, [T, F, F, F], [T, F, F, F])            # 1 and 1: fit 1.0
        put("b-bare-2", "bare", 2, [T, T, F, F], [T, F, F, F])            # 2 and 1: fit 1.5, differ on check 2
        put("c-records-1", "records", 1, [T, T, T, F], [T, T, T, F])      # 3 and 3: fit 3.0
        put("d-ask-1", "ask", 1, [T, T, T, T], [T, T, T, None], questions=5, interruptions=2)   # 4 and 3: fit 3.5
        put("e-telling-1", "telling", 1, [T, T, F, F], None)              # marked once: no fit yet
        (runs / "f-running").mkdir()
        (runs / "f-running" / "build.json").write_text(json.dumps({"status": "running", "arm": "bare", "repeat": 3}))
        s = score.summarise(score.load(runs))
        rows = {r["folder"]: r for r in s["builds"]}
        self.assertEqual(len(rows), 5)
        self.assertEqual((rows["b-bare-2"]["m1"], rows["b-bare-2"]["m2"], rows["b-bare-2"]["fit"]), (2, 1, 1.5))
        self.assertEqual(rows["b-bare-2"]["disagree"], [2])
        self.assertEqual(rows["b-bare-2"]["both"], 1)
        self.assertEqual((rows["d-ask-1"]["fit"], rows["d-ask-1"]["unmarked"]), (3.5, 1))
        self.assertIsNone(rows["e-telling-1"]["fit"])
        self.assertEqual(s["arms"]["bare"], {"builds": 2, "fit": 1.25, "low": 1.0, "high": 1.5, "gap_closed": 0.0})
        self.assertAlmostEqual(s["arms"]["records"]["gap_closed"], (3.0 - 1.25) / (3.5 - 1.25))
        self.assertEqual(s["arms"]["ask"]["gap_closed"], 1.0)
        self.assertNotIn("telling", s["arms"])
        # 15 doubly marked checks (16 less the unmarked one), one disagreement
        self.assertEqual((s["units"], s["agree"]), (15, 14))
        # by hand: values T: 2*8 agreeing pairs + 1 = 17, F: 2*6 + 1 = 13, n = 30; Do = 2/30; De = 2*17*13/(30*29)
        self.assertAlmostEqual(s["alpha"], 1 - (2 / 30) / (2 * 17 * 13 / (30 * 29)))
        text = score.report(s)
        self.assertIn("alpha (nominal, 2 markers) = 0.869 over 15", text)
        self.assertIn("ask", text)


class Sessions(unittest.TestCase):
    def setUp(self):
        (_tmp / "core.md").write_text("A command-line tool that adds two numbers.\n")
        self.real = run_session.claude

    def tearDown(self):
        run_session.claude = self.real

    def test_bare_build(self):
        def step(work):
            self.assertEqual(sorted(p.name for p in work.iterdir() if p.name != ".git"), ["REQUEST.md"])
            (work / "add.py").write_text("print(1)\n")
            (work / "QUESTION.md").write_text("ignored: this arm cannot ask\n")
        fake = run_session.claude = Fake([step])
        out = _tmp / "runs" / "bare-1"
        rec = build.build(args(out=str(out)))
        work = Path(fake.cwds[0])
        self.assertTrue(str(work).startswith(str(_tmp / "work" / "HI1" / "job-")))
        self.assertNotIn(str(c.ROOT), " ".join(fake.cmds[0][:-0 or None]).replace(str(c.SETTINGS), ""))  # no repo path but the settings file
        cmd = fake.cmds[0]
        self.assertEqual(cmd[cmd.index("--model") + 1], "claude-sonnet-5-6")
        self.assertEqual(cmd[cmd.index("--max-budget-usd") + 1], "4.00")
        self.assertEqual(cmd[2], build.prompt_for("bare"))
        self.assertEqual((rec["status"], rec["cost_usd"], rec["stopped"], len(rec["sessions"])), ("finished", 0.2, None, 1))
        saved = json.loads((out / "build.json").read_text())
        self.assertTrue(saved["work"].startswith("~") or str(Path.home()) not in saved["work"])
        self.assertIn("add.py", (out / "files.txt").read_text())
        self.assertTrue((out / "sessions" / "01-build.json").exists())
        rows = [r for r in ledger() if r["what"] == "hi1-bare-r1-build"]
        self.assertEqual([(r["kind"], r["usd"]) for r in rows], [("reserve", 4.0), ("settle", 0.2)])
        self.assertTrue(all(r["exp"] == "HI1TEST" for r in rows))
        with self.assertRaises(SystemExit):                 # a run folder is never rewritten
            build.build(args(out=str(out)))
        for k in ("BENCH_LEDGER", "BENCH_PRIVATE", "BENCH_EXP", "BENCH_CAP", "BENCH_WORK"):
            self.assertNotIn(k, os.environ)                 # not handed on to a session

    def fake_toolbox(self):
        """A small template where prepare would put the real one, and a database that is only a name."""
        t = toolbox.TEMPLATE
        if not t.exists():
            for name, version in toolbox.PACKAGES.items():
                d = t / "node_modules" / name
                d.mkdir(parents=True)
                (d / "package.json").write_text(json.dumps({"name": name, "version": version}))
            (t / "node_modules" / ".bin").mkdir()
            (t / "node_modules" / ".bin" / "tsc").symlink_to("../typescript/package.json")   # as npm links them
            (t / "package.json").write_text(json.dumps({"dependencies": toolbox.PACKAGES}))
            (t / "package-lock.json").write_text("{}")
            (t / ".gitignore").write_text("node_modules/\n")
            (t / "TOOLBOX.md").write_text("what is here\n")
        made = []

        def new_database(name=None):
            made.append(f"db_{len(made) + 1}")
            return {"name": made[-1], "url": f"postgresql://u:p@127.0.0.1:{toolbox.PORT}/{made[-1]}"}
        real = toolbox.new_database, toolbox.db_running
        toolbox.new_database, toolbox.db_running = new_database, lambda: True
        self.addCleanup(lambda: (setattr(toolbox, "new_database", real[0]), setattr(toolbox, "db_running", real[1])))
        return made

    def test_toolbox_build(self):
        made = self.fake_toolbox()
        seen = {}

        def step(work):
            seen["url"] = os.environ.get("DATABASE_URL")
            self.assertEqual(sorted(p.name for p in work.iterdir() if p.name != ".git"),
                             [".gitignore", "REQUEST.md", "TOOLBOX.md", "node_modules", "package-lock.json", "package.json"])
            self.assertFalse((work / "node_modules").is_symlink())           # a copy, never a link
            self.assertNotEqual((work / "node_modules" / "pg").stat().st_ino, (toolbox.TEMPLATE / "node_modules" / "pg").stat().st_ino)
            self.assertTrue((work / "node_modules" / ".bin" / "tsc").resolve().is_relative_to(work))
            (work / "notes.ts").write_text("export {}\n")
        fake = run_session.claude = Fake([step])
        out = _tmp / "runs" / "toolbox-bare-1"
        rec = build.build(args(out=str(out), sandbox="toolbox"))
        cmd = fake.cmds[0]
        self.assertEqual(cmd[cmd.index("--settings") + 1], str(toolbox.SETTINGS))
        self.assertEqual(cmd[2], build.prompt_for("bare", "toolbox"))
        self.assertEqual(seen["url"], f"postgresql://u:p@127.0.0.1:{toolbox.PORT}/db_1")
        self.assertNotIn("DATABASE_URL", os.environ)                         # taken back after the session
        self.assertIs(run_session.claude, fake)                              # and so is the settings swap
        saved = json.loads((out / "build.json").read_text())
        self.assertEqual((saved["sandbox"], saved["toolbox"]["packages"], saved["toolbox"]["database"]),
                         ("toolbox", toolbox.PACKAGES, "db_1"))
        self.assertEqual(saved["toolbox"]["template_sha256"], toolbox.template_hash())
        self.assertEqual(saved["toolbox"]["settings"], "sandbox-settings-toolbox.json")
        self.assertNotIn("u:p@", (out / "build.json").read_text())           # the connection string is not kept
        files = (out / "files.txt").read_text()
        self.assertIn("notes.ts", files)
        self.assertNotIn("node_modules", files)
        self.assertEqual(rec["status"], "finished")
        # the same arm, closed: the bench's own settings file, no template, no database, no variable
        def closed(work):
            self.assertEqual(sorted(p.name for p in work.iterdir() if p.name != ".git"), ["REQUEST.md"])
            self.assertNotIn("DATABASE_URL", os.environ)
        fake = run_session.claude = Fake([closed])
        rec = build.build(args(out=str(_tmp / "runs" / "toolbox-closed-1")))
        cmd = fake.cmds[0]
        self.assertEqual(cmd[cmd.index("--settings") + 1], str(c.SETTINGS))
        self.assertEqual((rec["sandbox"], rec["toolbox"], made), ("closed", None, ["db_1"]))

    def test_toolbox_refusals(self):
        self.fake_toolbox()
        toolbox.db_running = lambda: False                  # no database: nothing is started
        run_session.claude = Fake([])
        with self.assertRaises(SystemExit):
            build.build(args(out=str(_tmp / "runs" / "toolbox-nodb"), sandbox="toolbox"))
        toolbox.db_running = lambda: True
        nm = toolbox.TEMPLATE / "node_modules"              # a linked node_modules is refused, not followed
        nm.rename(nm.with_name("nm-real"))
        nm.symlink_to("nm-real")
        try:
            with self.assertRaises(SystemExit):
                build.build(args(out=str(_tmp / "runs" / "toolbox-linked"), sandbox="toolbox"))
        finally:
            nm.unlink()
            nm.with_name("nm-real").rename(nm)
        (nm / "pg" / "package.json").write_text(json.dumps({"version": "0.0.1"}))     # not the pinned version
        try:
            with self.assertRaises(SystemExit):
                toolbox.info()
        finally:
            (nm / "pg" / "package.json").write_text(json.dumps({"name": "pg", "version": toolbox.PACKAGES["pg"]}))
        self.assertEqual(toolbox.info()["packages"], toolbox.PACKAGES)

    def test_toolbox_mark(self):
        made = self.fake_toolbox()
        built = _tmp / "work" / "HI1" / "job-t"
        built.mkdir(parents=True)
        toolbox.copy_into(built)
        for name in ("REQUEST.md", "notes.ts", "README.md"):
            (built / name).write_text(name)
        checks = _tmp / "checks-t.md"
        checks.write_text("1. Stores a note.\n")

        def first(tmp):
            self.assertEqual(sorted(p.name for p in tmp.iterdir() if p.name != ".git"), ["CHECKS.md", "TOOLBOX.md", "build"])
            self.assertTrue((tmp / "build" / "node_modules" / "pg" / "package.json").exists())
            self.assertFalse((tmp / "build" / "node_modules").is_symlink())
            self.assertFalse((tmp / "build" / "REQUEST.md").exists())
            self.assertEqual(os.environ.get("DATABASE_URL"), f"postgresql://u:p@127.0.0.1:{toolbox.PORT}/db_1")
            (tmp / "MARKS.json").write_text(json.dumps([{"check": 1, "pass": True, "evidence": "stored and listed"}]))
        fake = run_session.claude = Fake([first])
        out = _tmp / "runs" / "toolbox-bare-1" / "marks-1.json"
        rec = mark.mark(argparse.Namespace(build=str(built), checks=str(checks), out=str(out), marker_id=1, budget=2.0,
                                           sandbox="toolbox"))
        cmd = fake.cmds[0]
        self.assertEqual(cmd[2], mark.prompt_for("toolbox"))
        self.assertEqual(cmd[cmd.index("--settings") + 1], str(toolbox.SETTINGS))
        self.assertEqual((rec["sandbox"], rec["toolbox"]["database"], rec["toolbox"]["build_packages"], rec["passed"]),
                         ("toolbox", "db_1", toolbox.PACKAGES, 1))
        self.assertFalse(any("node_modules" in line for line in rec["marker_folder_files"]))
        self.assertNotIn("DATABASE_URL", os.environ)
        self.assertEqual(made, ["db_1"])                    # one fresh database for this marking

    def test_arm_inputs(self):
        (_tmp / "telling.md").write_text("I want it to round to cents.\n")
        with self.assertRaises(SystemExit):
            build.build(args(arm="telling", out=str(_tmp / "runs" / "x1")))
        with self.assertRaises(SystemExit):
            build.build(args(arm="bare", input=str(_tmp / "telling.md"), out=str(_tmp / "runs" / "x2")))
        with self.assertRaises(SystemExit):
            build.build(args(arm="ask", out=str(_tmp / "runs" / "x3")))

        def step(work):
            self.assertIn("round to cents", (work / "REQUEST.md").read_text())
        fake = run_session.claude = Fake([step])
        out = _tmp / "runs" / "telling-1"
        rec = build.build(args(arm="telling", input=str(_tmp / "telling.md"), out=str(out)))
        self.assertEqual(fake.cmds[0][2], build.prompt_for("bare"))       # the same prompt as bare
        self.assertNotIn("round to cents", (out / "build.json").read_text() + (out / "sessions" / "01-build.json").read_text())
        self.assertEqual(rec["input_bytes"], 29)

    def test_ask_replay(self):
        bank = _tmp / "bank.jsonl"
        bank.write_text(json.dumps({"question": "Whole numbers only?", "answer": "No, decimals too."}) + "\n")
        before = bank.read_text()

        def asks(text, sid):
            def step(work):
                (work / "QUESTION.md").write_text(text + "\n")
                return result("asked", 0.3, sid)
            return step

        def last(work):
            answers = (work / "ANSWERS.md").read_text()
            self.assertIn("**The person's answer:** No, decimals too.", answers)
            self.assertIn("**The person's answer:** Print an error and exit 2.", answers)
            self.assertFalse((work / "QUESTION.md").exists())
            return result("built", 0.4, "sess-1")
        fake = run_session.claude = Fake([asks("Are decimals allowed?", "sess-1"), asks("What if a word is given?", "sess-1"),
                                          asks("And for words, what happens?", "sess-1"), last])
        replies = iter(["1", "NONE", "2"])
        asked = []

        def ask(prompt, model, what="call", budget="2"):
            asked.append(prompt)
            return next(replies), {"cost_usd": 0.01}
        out = _tmp / "runs" / "ask-2"

        def wait(path, timeout, poll):
            self.assertEqual(path, out / "answers" / "Q2.md")
            self.assertIn("What if a word is given?", (out / "pending-questions.md").read_text())
            return "Print an error and exit 2.", 90.0
        rec = build.build(args(arm="ask", out=str(out), bank=str(bank)), ask=ask, wait=wait)
        self.assertEqual(fake.cmds[0][2], build.prompt_for("ask"))
        for cmd in fake.cmds[1:]:
            self.assertEqual(cmd[2], build.RESUME)
            self.assertEqual(cmd[cmd.index("--resume") + 1], "sess-1")
        self.assertEqual([float(cmd[cmd.index("--max-budget-usd") + 1]) for cmd in fake.cmds], [4.0, 3.7, 3.4, 3.1])
        self.assertEqual((rec["questions"], rec["from_bank"], rec["interruptions"], rec["person_wait_seconds"]), (3, 1, 1, 90.0))
        self.assertAlmostEqual(rec["not_in_bank_share"], 0.667)
        self.assertAlmostEqual(rec["cost_usd"], 0.3 * 3 + 0.4 + 0.03)
        self.assertEqual(bank.read_text(), before)          # a replay leaves the bank as it was
        self.assertIn("1. Whole numbers only?\n2. What if a word is given?", asked[2])   # this build's own answers can match
        log = [json.loads(x) for x in (out / "ask-log.private.jsonl").read_text().splitlines()]
        self.assertEqual([(r["from_bank"], r["interruption"], r["answer"]) for r in log],
                         [(True, False, "No, decimals too."), (False, True, "Print an error and exit 2."),
                          (False, False, "Print an error and exit 2.")])
        self.assertEqual(log[2]["matched_source"], "this build")
        self.assertTrue(all(r["asked_at"] and r["answered_at"] for r in log))
        public = (out / "ask-log.jsonl").read_text()
        self.assertNotIn("exit 2", public)
        self.assertIn("answer_sha256", public)
        self.assertNotIn("exit 2", "".join(p.read_text() for p in (out / "sessions").iterdir()) + (out / "build.json").read_text())

    def test_ask_live(self):
        bank = _tmp / "live-bank.jsonl"

        def asks(work):
            (work / "QUESTION.md").write_text("Decimals?")
        fake = run_session.claude = Fake([asks, lambda work: None])

        def ask(*a, **k):
            raise AssertionError("a live build never looks in the bank")
        out = _tmp / "runs" / "ask-1"
        rec = build.build(args(arm="ask", out=str(out), bank=str(bank), live=True), ask=ask,
                          wait=lambda path, timeout, poll: ("Yes.", 12.0))
        self.assertEqual((rec["questions"], rec["from_bank"], rec["interruptions"], rec["not_in_bank_share"]), (1, 0, 1, None))
        self.assertEqual([json.loads(x) for x in bank.read_text().splitlines()], [{"question": "Decimals?", "answer": "Yes."}])
        self.assertEqual(len(fake.cmds), 2)
        with self.assertRaises(SystemExit):                 # a live build starts from an empty bank
            build.build(args(arm="ask", out=str(_tmp / "runs" / "ask-1b"), bank=str(bank), live=True))

    def test_ask_no_answer(self):
        def asks(work):
            (work / "QUESTION.md").write_text("Decimals?")
        fake = run_session.claude = Fake([asks])
        out = _tmp / "runs" / "ask-3"
        (_tmp / "empty-bank.jsonl").write_text("")
        rec = build.build(args(arm="ask", out=str(out), bank=str(_tmp / "empty-bank.jsonl"), attention_limit_min=1),
                          wait=lambda path, timeout, poll: (self.assertEqual(timeout, 60), (None, 60.0))[1])
        self.assertIn("time limit", rec["stopped"])
        self.assertEqual((rec["questions"], rec["answered"], rec["interruptions"], len(fake.cmds)), (1, 0, 1, 1))

    def test_mark(self):
        built = _tmp / "work" / "HI1" / "job-x"
        (built / ".git").mkdir(parents=True)
        for name in ("REQUEST.md", "ANSWERS.md", "add.py", "README.md"):
            (built / name).write_text(name)
        checks = _tmp / "checks.md"
        checks.write_text("1. Adds two numbers.\n2. Refuses a word.\n")

        def first(tmp):
            self.assertEqual(sorted(p.name for p in (tmp / "build").iterdir()), ["README.md", "add.py"])
            self.assertEqual((tmp / "CHECKS.md").read_text(), checks.read_text())
            self.assertFalse(str(tmp).startswith(str(c.ROOT)))
            (tmp / "MARKS.json").write_text(json.dumps([{"check": 1, "pass": True, "evidence": "2+3 gave 5"}]))
            return result("partly", 0.5, "mark-1")

        def second(tmp):
            (tmp / "MARKS.json").write_text(json.dumps([{"check": 1, "pass": True, "evidence": "2+3 gave 5"},
                                                         {"check": 2, "pass": False, "evidence": "it printed 0"}]))
            return result("done", 0.1, "mark-1")
        fake = run_session.claude = Fake([first, second])
        out = _tmp / "runs" / "bare-1" / "marks-2.json"
        rec = mark.mark(argparse.Namespace(build=str(built), checks=str(checks), out=str(out), marker_id=2, budget=2.0))
        self.assertEqual(fake.cmds[0][2], mark.PROMPT)
        self.assertNotIn("bare", " ".join(fake.cmds[0]) + " ".join(fake.cwds))      # the marker is not told the arm
        self.assertIn("[2]", fake.cmds[1][2])
        self.assertEqual(fake.cmds[1][fake.cmds[1].index("--resume") + 1], "mark-1")
        self.assertEqual((rec["checks"], rec["marked"], rec["passed"], rec["marker_id"], rec["cost_usd"]), (2, 2, 1, 2, 0.6))
        self.assertEqual(json.loads(out.read_text())["marks"][1], {"check": 2, "pass": False, "evidence": "it printed 0"})
        self.assertEqual(rec["build"], "job-x")
        with self.assertRaises(SystemExit):
            mark.mark(argparse.Namespace(build=str(built), checks=str(checks), out=str(out), marker_id=2, budget=2.0))


if __name__ == "__main__":
    unittest.main(verbosity=1)
