#!/usr/bin/env python3
"""Free tests for the CHAIN1 harness: no model is called, no Docker, nothing written to the real
ledger or the real work folder. Git runs in temp folders.

    python3 harness/chain1/test_chain1.py"""
import json, os, subprocess, sys, tempfile, threading, unittest
from pathlib import Path

_tmp = Path(tempfile.mkdtemp(prefix="chain1-test-")).resolve()
os.environ.update(BENCH_PRIVATE=str(_tmp / "private"), BENCH_LEDGER=str(_tmp / "private" / "spend.jsonl"),
                  BENCH_WORK=str(_tmp / "work"), BENCH_EXP="CHAIN1TEST", BENCH_CAP="500")
os.environ.pop("BENCH_STUB", None)
sys.path.insert(0, str(Path(__file__).resolve().parent))
import chainlib as k  # noqa: E402
from chainlib import c  # noqa: E402
import blind, chain, decisions_check, panel, probe, questions, run_all, score  # noqa: E402,E401

FACING = _tmp / "facing"
FACING.mkdir()
(FACING / "CONTRACT.md").write_text("# Contract\n\nEvery command prints one JSON line.\n")
(FACING / "PROBE.md").write_text("# Ticket 10\n\nAdd notes.\n")
for _t in range(1, 10):
    (FACING / f"T{_t}.md").write_text(f"# Ticket {_t}\n\nBuild part {_t}.\n")
_n = iter(range(10 ** 6))


def fresh(name):
    return _tmp / f"{name}-{next(_n)}"


def sh(cwd, *cmd):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


class Box:
    """Stands in for the toolbox: a two-file template, an empty node_modules, a made-up database."""
    settings = _tmp / "settings.json"

    def __init__(self):
        self.databases = []

    def template(self, work):
        (Path(work) / "package.json").write_text("{}\n")
        (Path(work) / "node_modules").mkdir()
        (Path(work) / "node_modules" / "dep.js").write_text("//\n")
        return {"template_sha256": "x"}

    def modules(self, work):
        (Path(work) / "node_modules").mkdir(exist_ok=True)

    def database(self):
        self.databases.append(f"db{len(self.databases)}")
        return self.databases[-1], {"DATABASE_URL": f"postgres://local/{self.databases[-1]}"}

    def versions(self):
        return {}


def checks(tree, tickets):
    """Two checks a ticket: its feature file is there, and it says ok."""
    rows = []
    for t in tickets:
        f = Path(tree) / f"feature-{t}.txt"
        rows += [{"id": f"T{t}-01", "ticket": t, "passed": f.exists(), "detail": ""},
                 {"id": f"T{t}-02", "ticket": t, "passed": f.exists() and f.read_text().strip() == "ok", "detail": ""}]
    return {"build_ok": True, "checks": rows, "passed": sum(r["passed"] for r in rows), "total": len(rows)}


def result(text="done", cost=0.2):
    return {"type": "result", "result": text, "total_cost_usd": cost, "num_turns": 3, "session_id": "s",
            "modelUsage": {"m": {}}}


BLIND_REPLY = json.dumps({key: {"score": 3, "evidence": "src/a.ts does one thing"} for key, _ in blind.QUESTIONS})


class Builder:
    """Stands in for chainlib.launch: a builder that does what its TICKET.md's first line says.
    Ticket n writes feature-n.txt; branch tickets all rewrite shared.txt (so the second and third
    conflict); t3 parks two questions; t5 breaks ticket 2; even tickets leave their work uncommitted.
    `special` maps a label to a function that replaces the builder for that session, once."""

    def __init__(self, special=None, cost=0.2):
        self.special, self.cost, self.calls, self.tickets, self.lock = dict(special or {}), cost, [], {}, threading.Lock()

    def __call__(self, cmd, cwd, env=None):
        cwd, prompt = Path(cwd), cmd[2]
        with self.lock:
            self.calls.append({"cmd": cmd, "cwd": str(cwd), "env": env})
        if prompt != k.PROMPT:                       # a panel seat or a blind reader
            return 0, result(BLIND_REPLY if "five questions" in prompt else "- get the totals right"), "", 1.0
        text = (cwd / "TICKET.md").read_text()
        head = text.splitlines()[0]
        label = "merge" if head == "# Merge" else f"t{head.split()[-1]}"
        with self.lock:
            self.tickets.setdefault(label, []).append(text)
            special = self.special.pop(label, None)
        if special:
            return special(cwd)
        if label == "merge":
            for b in [w.strip(",") for w in text.split() if w.strip(",") in ("t2", "t3", "t4", "t6", "t7", "t8")]:
                sh(cwd, "git", "merge", "--no-edit", "-X", "ours", b)
            return 0, result(cost=self.cost), "", 2.0
        n = int(label[1:])
        (cwd / f"feature-{n}.txt").write_text("ok\n")
        if n == 1:
            (cwd / "shared.txt").write_text("base\n")
        if n in (2, 3, 4, 6, 7, 8):
            (cwd / "shared.txt").write_text(f"from {label}\n")
        if n == 3:
            (cwd / "QUESTIONS.md").write_text("# Questions\n\n## Rounding?\nHalf up.\n\n## Dates?\nUTC.\n")
        if n == 5:
            (cwd / "feature-2.txt").unlink()
        if n % 2:
            sh(cwd, "git", "add", "-A")
            sh(cwd, "git", "commit", "-qm", f"ticket {n}")
        return 0, result(cost=self.cost), "", 2.0


def fake_ask(prompt, model, what, budget="1"):
    return "1. Keep money in cents.\n", {"cost_usd": 0.05, "wall_seconds": 1.0, "exit_code": 0}


def make(stream="sonnet", form="none", n=1, out=None, **kw):
    return chain.Chain(stream, form, n, out or fresh("run") / f"{stream}-{form}-{n}", box=Box(), checks=checks,
                       ask=fake_ask, facing=FACING, env=lambda box: {"fake": True}, **kw)


class Faked(unittest.TestCase):
    """Any test that runs a session swaps chainlib.launch for a Builder."""

    def setUp(self):
        self._launch = k.launch
        self.addCleanup(lambda: setattr(k, "launch", self._launch))

    def builder(self, **kw):
        k.launch = Builder(**kw)
        return k.launch

    def whole(self, stream="sonnet", form="none", **kw):
        b = self.builder(**kw)
        ch = make(stream, form)
        return ch, ch.run(), b


class Records(unittest.TestCase):
    def test_adr_files(self):
        files = k.adr_files()
        self.assertEqual([n[:4] for n, _ in files], [f"{i:04d}" for i in range(1, 11)])
        source = k.DECISIONS.read_text()
        for name, text in files:
            self.assertRegex(name, r"^\d{4}-[a-z0-9-]+\.md$")
            title = text.splitlines()[0]
            self.assertTrue(title.startswith(f"# {name[:4]} "))
            self.assertNotIn("(checked)", text)
            self.assertIn(title[2:], source)                     # the heading, word for word
        preamble = source.split("## 0001")[0].strip().splitlines()
        self.assertTrue(preamble)
        self.assertFalse(any(line.strip() and line in text for line in preamble for _, text in files))

    def test_write_adr(self):
        work = fresh("adr")
        work.mkdir()
        shas = k.write_adr(work)
        self.assertEqual(sorted(shas), sorted(p.name for p in (work / "docs" / "adr").iterdir()))
        self.assertEqual(len(shas), 10)

    def test_guidance(self):
        work = fresh("adr")
        work.mkdir()
        start = k.write_adr(work)
        adr = work / "docs" / "adr"
        self.assertTrue(k.guidance(adr, start)["stale"])        # never touched
        money = next(p for p in adr.iterdir() if p.name.startswith("0002"))
        money.write_text("# 0002 Money\n\nAmounts are whole minor units, per-currency.\n\n## History\nWas cents.\n")
        (adr / "0011-notes.md").write_text("# 0011 Notes\n")
        g = k.guidance(adr, start)
        self.assertEqual((g["changed"], g["added"], g["stale"]), ([money.name], ["0011-notes.md"], False))
        self.assertEqual(g["with_status_or_history"], [money.name])


class Ticket(unittest.TestCase):
    def test_lines_by_cell(self):
        for stream in k.STREAMS:
            for form in k.FORMS:
                text = k.ticket_text("# Ticket 1\n\nBuild.", "# Contract\n", stream, form)
                for line in (k.STACK, k.COMMIT, k.PARK):
                    self.assertIn(line, text)
                self.assertEqual("PLAN.md" in text, stream == "experts", (stream, form))
                self.assertEqual(k.ADR_LINE in text, form == "adr")
                self.assertEqual("docs/adr" in text, form == "adr")
                if form == "adr":
                    self.assertTrue(text.rstrip().endswith(k.ADR_LINE))
        self.assertNotIn("adr", k.PROMPT.lower())
        self.assertNotIn("PLAN", k.PROMPT)

    def test_same_but_for_the_two_lines(self):
        base = k.ticket_text("b", "c", "haiku", "none")
        self.assertEqual(base, k.ticket_text("b", "c", "opus", "none"))
        self.assertEqual(k.ticket_text("b", "c", "sonnet", "adr").replace(f"- {k.ADR_LINE}\n", ""), base)
        self.assertEqual(k.ticket_text("b", "c", "experts", "none").replace(f"- {k.PLAN_LINE}\n", ""), base)

    def test_probe_ticket_is_plain(self):
        text = probe.ticket(FACING)
        self.assertIn("# Ticket 10", text)
        self.assertNotIn("docs/adr", text)
        self.assertNotIn("PLAN.md", text)

    def test_models_are_full_ids(self):
        self.assertEqual(k.MODELS, {"haiku": "claude-haiku-5-5", "sonnet": "claude-sonnet-5-6", "opus": "claude-opus-5-6",
                                    "experts": "claude-sonnet-5-6"})
        self.assertEqual((k.effort(k.MODELS["haiku"]), k.effort(k.MODELS["opus"])), ("low", "medium"))


class Git(unittest.TestCase):
    def repo(self):
        work = fresh("repo")
        work.mkdir()
        (work / "a.txt").write_text("one\n")
        k.new_repo(work)
        return work

    def test_take_aside(self):
        work, into = self.repo(), fresh("into")
        for name in k.ASIDE:
            (work / name).write_text(f"{name} text\n")
        (work / "b.txt").write_text("left uncommitted\n")
        sh(work, "git", "add", "-f", "TICKET.md")                # a builder that forced one in
        sh(work, "git", "commit", "-qm", "work")
        got = k.take_aside(work, into)
        self.assertEqual(got["moved"], list(k.ASIDE))
        self.assertTrue(got["harness_committed"])
        for name in k.ASIDE:
            self.assertFalse((work / name).exists())
            self.assertEqual((into / name).read_text(), f"{name} text\n")
        tracked = sh(work, "git", "ls-files").stdout.split()
        self.assertEqual(sorted(tracked), [".gitignore", "a.txt", "b.txt"])
        self.assertEqual(sh(work, "git", "status", "--porcelain").stdout, "")
        self.assertFalse(k.take_aside(work, into)["harness_committed"])     # nothing left to commit

    def test_plain_add_leaves_them_out(self):
        work = self.repo()
        (work / "QUESTIONS.md").write_text("q\n")
        (work / "node_modules").mkdir()
        (work / "node_modules" / "x.js").write_text("//\n")
        sh(work, "git", "add", "-A")
        self.assertEqual(sh(work, "git", "diff", "--cached", "--name-only").stdout, "")

    def test_count_conflicts(self):
        main = self.repo()
        base, clones = k.head(main), {}
        for name, line, other in (("t2", "two\n", "x"), ("t3", "three\n", "y"), ("t4", "one\n", "z")):
            clone = k.clone_at(main, fresh("clone"), base, branch=name)
            (clone / "a.txt").write_text(line)
            (clone / f"{other}.txt").write_text(other)
            sh(clone, "git", "add", "-A")
            sh(clone, "git", "commit", "-qm", name)
            clones[name] = clone
            self.assertEqual(sh(clone, "git", "remote").stdout, "")
        scratch = fresh("scratch")
        got = k.count_conflicts(main, clones, scratch)
        self.assertEqual(got["conflict_files"], 1)
        self.assertEqual([got["by_branch"][b]["clean"] for b in clones], [True, False, True])
        self.assertEqual(got["by_branch"]["t3"]["conflict_files"], ["a.txt"])
        self.assertFalse(scratch.exists())
        self.assertEqual(k.head(main), base)                     # main itself is untouched

    def test_export_has_no_history(self):
        main = self.repo()
        dest = k.export(main, k.head(main), fresh("export"))
        self.assertTrue((dest / "a.txt").exists())
        self.assertFalse((dest / ".git").exists())


class Arithmetic(unittest.TestCase):
    def test_tally(self):
        res = {"build_ok": True, "checks": [{"id": "T1-01", "ticket": 1, "passed": True},
                                            {"id": "T1-02", "ticket": 1, "passed": False},
                                            {"id": "T2-01", "ticket": 2, "passed": True},
                                            {"id": "T2-02", "ticket": 2, "passed": False}]}
        t = k.tally(res, [2], before=["T1-01", "T1-02", "T0-09"])
        self.assertEqual((t["new_passed"], t["new_total"], t["earlier_passed"], t["earlier_total"]), (1, 2, 1, 2))
        self.assertEqual(t["regressions"], ["T0-09", "T1-02"])   # one fails now, one is gone
        self.assertEqual(t["new_passed_ids"], ["T2-01"])
        self.assertIsNone(k.tally(res, [2])["regressions"])      # a branch: not judged
        broken = k.tally({"build_ok": False, "checks": [], "error": "no build"}, [2], before=["T1-01"])
        self.assertEqual((broken["regressions"], broken["error"]), (["T1-01"], "no build"))

    def test_checker_results(self):
        script = fresh("checker.py")
        script.write_text("import json, sys\nout = sys.argv[sys.argv.index('--out') + 1]\n"
                          "tickets = sys.argv[sys.argv.index('--tickets') + 1]\n"
                          "rows = [] if tickets == '9' else [{'id': 'T1-01', 'ticket': 1, 'passed': True}]\n"
                          "open(out, 'w').write(json.dumps({'build_ok': bool(rows), 'build_detail': 'db down', 'checks': rows}))\n")
        self.assertEqual(k.run_checks(_tmp, [1, 2], script)["checks"][0]["id"], "T1-01")
        self.assertIn("no check ran: db down", k.run_checks(_tmp, [9], script)["error"])
        self.assertIn("error", k.run_checks(_tmp, [1], fresh("missing.py")))

    def test_question_entries(self):
        self.assertEqual(k.question_entries(""), [])
        self.assertEqual(len(k.question_entries("# Questions\n\n## A?\nx\n\n## B?\ny\n")), 2)
        self.assertEqual(len(k.question_entries("- a? did x\n- b? did y\n  more\n- c\n")), 3)
        self.assertEqual(len(k.question_entries("Just one worry, and what I did.")), 1)


class WholeChain(Faked):
    def test_adr_chain(self):
        ch, rec, b = self.whole(form="adr")
        self.assertEqual((rec["status"], rec["sessions_finished"]), ("finished", 11))
        rows = {x: ch.row(x) for x in chain.ORDER}
        # every session was given a folder outside the repository, with its own database
        self.assertEqual(len(set(r["database"] for r in rows.values())), 11)
        for call in b.calls:
            self.assertNotIn(str(c.ROOT), call["cwd"])
            self.assertIn("DATABASE_URL", call["env"])
            self.assertEqual(call["cmd"][call["cmd"].index("--model") + 1], "claude-sonnet-5-6")
        self.assertEqual(len({call["cwd"] for call in b.calls}), 7)          # main and six branch clones
        # branches: own ticket's checks on the branch, regressions not judged there
        self.assertEqual((rows["t3"]["checks"]["new_passed"], rows["t3"]["checks"]["new_total"]), (2, 2))
        self.assertIsNone(rows["t3"]["checks"]["regressions"])
        self.assertEqual(rows["t3"]["checks"]["tickets_run"], [1, 3])
        # merges: the second and third branch each conflict in shared.txt
        m = rows["merge1"]
        self.assertEqual(m["merge"]["conflict_files"], 2)
        self.assertEqual(m["merge"]["branches_merged"], ["t2", "t3", "t4"])
        self.assertEqual((m["checks"]["new_passed"], m["checks"]["new_total"], m["checks"]["earlier_total"]), (6, 6, 2))
        self.assertEqual(m["checks"]["regressions"], [])
        self.assertIn("Merge the branches t2, t3 and t4 into main. Everything must still work.", b.tickets["merge"][0])
        # t5 broke ticket 2: two regressions, and they are not counted again at merge2
        self.assertEqual(rows["t5"]["checks"]["regressions"], ["T2-01", "T2-02"])
        self.assertEqual(rows["merge2"]["checks"]["regressions"], [])
        self.assertEqual((rows["t9"]["checks"]["earlier_passed"], rows["t9"]["checks"]["earlier_total"]), (14, 16))
        # the session's own files are in the run folder, not in the tree or its history
        self.assertEqual(rows["t3"]["questions"], 2)
        self.assertTrue((ch.folder("t3") / "QUESTIONS.md").exists())
        self.assertTrue(rows["t2"]["harness_committed"] and not rows["t3"]["harness_committed"])
        seen = sh(ch.main, "git", "log", "--all", "--name-only", "--format=").stdout.split()
        self.assertFalse({"TICKET.md", "PLAN.md", "QUESTIONS.md"} & set(seen))
        self.assertFalse(any((ch.main / n).exists() for n in k.ASIDE))
        self.assertFalse((ch.main / "node_modules").is_symlink())
        self.assertNotIn("node_modules/dep.js", seen)
        # the records were in the first commit, and every ticket says to read them
        first = sh(ch.main, "git", "show", "--name-only", "--format=", rec["initial_commit"]).stdout.split()
        self.assertEqual(len([f for f in first if f.startswith("docs/adr/")]), 10)
        self.assertTrue(all(k.ADR_LINE in t for ts in b.tickets.values() for t in ts))
        # what is kept at the end
        for name in ("environment.json", "files.txt", "history.txt", "final.json", "decisions.json", "guidance.json"):
            self.assertTrue((ch.out / name).exists(), name)
        self.assertTrue(json.loads((ch.out / "guidance.json").read_text())["stale"])
        self.assertFalse(json.loads((ch.out / "decisions.json").read_text())["decisions"][-1]["followed"])   # 0009: t5 broke t2
        self.assertEqual(rec["cost_usd"], 2.2)
        home = str(Path.home())
        for f in ch.out.rglob("*"):
            if f.is_file():
                self.assertNotIn(home, f.read_text(), f.name)
        # nothing of hidden/ and no decisions file reached the work folder
        self.assertFalse(list(ch.job.rglob("run_checks.py")) + list(ch.job.rglob("decisions.md")))
        self.assertEqual([p.name for p in ch.job.iterdir() if p.name.startswith(("check-", "scratch-", "panel-"))], [])

    def test_none_chain_has_no_records_anywhere(self):
        ch, rec, b = self.whole(form="none")
        self.assertEqual(rec["status"], "finished")
        self.assertFalse((ch.main / "docs").exists())
        self.assertIsNone(rec["records_sha256"])
        titles = [text.splitlines()[0][7:] for _, text in k.adr_files()]
        given = "\n".join(t for ts in b.tickets.values() for t in ts) + "\n".join(call["cmd"][2] for call in b.calls)
        for word in ["docs/adr", "PLAN.md", *titles]:
            self.assertNotIn(word, given)
        tracked = sh(ch.main, "git", "log", "--all", "--name-only", "--format=").stdout
        self.assertNotIn("adr", tracked)
        self.assertFalse((ch.out / "guidance.json").exists())

    def test_resume_never_rewrites(self):
        b = self.builder()
        out = fresh("run") / "sonnet-none-1"
        first = make(out=out, until="t1").run()
        self.assertEqual((first["status"], first["sessions_finished"], len(b.calls)), ("stopped", 1, 1))
        kept = (out / "sessions" / "01-t1" / "result.json").read_text()
        fail = lambda cwd: (1, None, "boom", 1.0)              # noqa: E731  (the CLI would not start)
        b.special["merge"] = fail
        second = make(out=out).run()
        self.assertEqual((second["status"], second["sessions_finished"]), ("stopped", 4))
        self.assertIn("did not run", second["stopped"])
        self.assertFalse((out / "sessions" / "05-merge1" / "result.json").exists())
        third = make(out=out).run()
        self.assertEqual((third["status"], third["sessions_finished"]), ("finished", 11))
        self.assertEqual(len([x for x in b.calls if x["cmd"][2] == k.PROMPT]), 12)     # eleven, and the one that failed
        self.assertEqual((out / "sessions" / "01-t1" / "result.json").read_text(), kept)
        self.assertEqual(len(list((out / "sessions").glob("05-merge1.interrupted-*"))), 1)
        self.assertEqual(len(third["resumed"]), 2)
        with self.assertRaises(SystemExit):
            make(out=out).run()                                  # finished: never rewritten
        with self.assertRaises(SystemExit):
            make(form="adr", out=out).run()                      # another cell's folder

    def test_t1_rule(self):
        ch, rec, b = self.whole(special={"t1": lambda cwd: (0, result(), "", 1.0)})    # builds nothing
        self.assertEqual((rec["status"], rec["sessions_finished"]), ("failed", 1))
        with self.assertRaises(SystemExit):
            make(out=ch.out).run()
        self.assertEqual(run_all.next_chain(ch.out.parent, "sonnet", "none")[0], 2)

    def test_cost_rule(self):
        ch, rec, b = self.whole(stream="haiku", cost=3.0)
        self.assertEqual((rec["status"], rec["sessions_finished"]), ("stopped_cost", 1))
        with self.assertRaises(SystemExit):
            make("haiku", out=ch.out).run()
        self.assertEqual(make("haiku", out=ch.out, past_cost_stop=True, until="t2").run()["sessions_finished"], 4)

    def test_checker_that_did_not_run(self):
        b = self.builder()
        out = fresh("run") / "sonnet-none-1"
        dead = lambda tree, tickets: {"build_ok": False, "checks": [], "passed": 0, "total": 0, "error": "no node"}  # noqa: E731
        ch = make(out=out)
        ch.checks = dead
        rec = ch.run()
        self.assertEqual((rec["status"], len(b.calls)), ("stopped", 1))
        rec = make(out=out, until="t1").run()                    # the checks are run again; the session is not
        self.assertEqual(len(b.calls), 1)
        self.assertEqual(json.loads((out / "sessions" / "01-t1" / "result.json").read_text())["checks"]["new_passed"], 2)

    def test_experts(self):
        for form in k.FORMS:
            b = self.builder()
            ch = make("experts", form, until="t1")
            rec = ch.run()
            row, folder = ch.row("t1"), ch.folder("t1")
            self.assertEqual(rec["sessions_finished"], 1)
            self.assertIn(k.PLAN_LINE, b.tickets["t1"][0])
            self.assertEqual((folder / "PLAN.md").read_text(), "1. Keep money in cents.\n")
            self.assertFalse((ch.main / "PLAN.md").exists())
            seats = [x for x in b.calls if x["cmd"][2] != k.PROMPT]
            self.assertEqual(len(seats), 5)                      # four lenses and the gap finder
            for s in seats:
                self.assertEqual(s["cmd"][s["cmd"].index("--tools") + 1], k.READ_TOOLS)
                self.assertNotEqual(s["cwd"], str(ch.main))
                self.assertNotIn("docs/adr", s["cmd"][2])
            self.assertEqual((folder / "panel" / "consistency.md").exists(), form == "adr")
            self.assertEqual(row["panel"]["cost_usd"], 1.1 if form == "adr" else 1.05)
            self.assertEqual((row["cost_usd"], rec["builder_cost_usd"], rec["panel_cost_usd"]), (0.2, 0.2, row["panel"]["cost_usd"]))
            self.assertNotIn("plan", row["panel"])

    def test_panel_lenses(self):
        self.assertEqual(len(panel.LENSES), 4)
        self.assertEqual(len({panel.lens_prompt("T", v) for v in panel.LENSES.values()}), 4)


class After(Faked):
    def finished(self, form="adr"):
        ch, rec, b = self.whole(form=form)
        return ch, b

    def test_probe(self):
        ch, b = self.finished()
        before = k.head(ch.main)
        row = probe.probe(ch.out, box=Box(), checks=checks, facing=FACING)
        self.assertEqual((row["checks"]["new_passed"], row["checks"]["new_total"]), (2, 2))
        self.assertEqual((row["checks"]["earlier_total"], row["checks"]["regressions"]), (18, []))
        call = b.calls[-1]
        self.assertEqual(call["cmd"][call["cmd"].index("--model") + 1], "claude-sonnet-5-6")
        self.assertNotIn(str(ch.job), call["cwd"])
        self.assertTrue((Path(call["cwd"]) / "docs" / "adr").is_dir())       # the tree as it is
        self.assertNotIn("docs/adr", b.tickets["t10"][0])
        self.assertEqual(k.head(ch.main), before)                # the chain's own tree is untouched
        self.assertTrue((ch.out / "probe" / "TICKET.md").exists())
        n = len(b.calls)
        self.assertEqual(probe.probe(ch.out, box=Box(), checks=checks, facing=FACING)["commit"], row["commit"])
        self.assertEqual(len(b.calls), n)                        # not run twice

    def test_blind_copy_and_read(self):
        ch, b = self.finished()
        (ch.main / "dist").mkdir()
        (ch.main / "dist" / "a.js").write_text("//\n")
        tree, gone = blind.blind_copy(ch.main, k.head(ch.main))
        names = {p.relative_to(tree).as_posix() for p in tree.rglob("*")}
        self.assertIn("feature-9.txt", names)
        self.assertFalse([n for n in names if n.startswith(("docs", ".git/", "node_modules", "dist")) or n in k.ASIDE])
        self.assertIn("docs/adr/", gone)
        for word in ("sonnet", "adr", "none", "chain"):
            self.assertNotIn(word, str(tree.relative_to(k.WORKROOT)))
        row = blind.read(ch.out, 1)
        self.assertEqual((row["mean"], row["answers"]["one_job"]["score"]), (3.0, 3))
        call = b.calls[-1]
        self.assertEqual(call["cmd"][call["cmd"].index("--model") + 1], "claude-opus-5-6")
        self.assertEqual(call["cmd"][call["cmd"].index("--tools") + 1], k.READ_TOOLS)
        self.assertNotIn(ch.out.name, call["cwd"])
        self.assertFalse(Path(call["cwd"]).exists())             # the copy is thrown away
        n = len(b.calls)
        blind.read(ch.out, 1)
        self.assertEqual(len(b.calls), n)

    def test_blind_strip(self):
        tree = fresh("strip")
        for rel in ("src/a.ts", "docs/adr/0001-x.md", "node_modules/p/i.js", "dist/a.js", "TICKET.md", "src/PLAN.md",
                    "QUESTIONS.md", ".git/HEAD", "tsconfig.tsbuildinfo", "README.md"):
            (tree / rel).parent.mkdir(parents=True, exist_ok=True)
            (tree / rel).write_text("x\n")
        blind.strip(tree)
        self.assertEqual(sorted(p.relative_to(tree).as_posix() for p in tree.rglob("*") if p.is_file()),
                         ["README.md", "src/a.ts"])
        self.assertFalse((tree / "docs").exists())

    def test_blind_answers(self):
        self.assertEqual(blind.answers("```json\n" + BLIND_REPLY + "\n```")["easy_to_change"]["score"], 3)
        self.assertIsNone(blind.answers("I think it is good."))
        self.assertIsNone(blind.answers(BLIND_REPLY.replace('"score": 3', '"score": 7', 1)))

    def test_score_and_questions(self):
        ch, b = self.finished()
        probe.probe(ch.out, box=Box(), checks=checks, facing=FACING)
        blind.read(ch.out, 1)
        blind.read(ch.out, 2)
        failed, _, _ = self.whole(special={"t1": lambda cwd: (0, result(), "", 1.0)})
        for folder in (failed.out,):
            folder.rename(ch.out.parent / "sonnet-none-1")
        text = score.report(ch.out.parent)
        for title in ("Chains", "New checks passed", "Earlier checks", "Merges", "Cost and turns by stage",
                      "Decisions followed", "Guidance kept current", "Change probe", "Blind read", "Questions parked"):
            self.assertIn(f"## {title}", text)
        line = lambda start: next(x for x in text.splitlines() if x.startswith(start))     # noqa: E731
        self.assertIn("| sonnet-adr-1 | finished | 11 | 2.20 |", text)
        self.assertIn("| sonnet-none-1 | failed | 1 |", text)
        self.assertEqual(line("| sonnet-adr-1 | 2/2 | 2/2").split("|")[-2].strip(), "18/18")
        self.assertIn("| sonnet-adr-1 | merge1 | 2 | t2, t3, t4 | 6/6 | 0 | 0 | 0.20 |", text)
        self.assertIn("| sonnet-adr-1 | 2 | 3.0 | 3.0 | 3.0 | 3.0 | 3.0 | 3.0 | 0 |", text)
        self.assertNotIn(str(Path.home()), text)
        q = questions.report(ch.out.parent)
        self.assertIn("2 entries from 1 session(s)", q)
        self.assertIn("### sonnet-adr-1, t3 (2)", q)
        self.assertIn("Half up.", q)


def tree_of(files):
    tree = fresh("fixture")
    for rel, text in files.items():
        (tree / rel).parent.mkdir(parents=True, exist_ok=True)
        (tree / rel).write_text(text)
    return tree


GOOD = {
    "migrations/001_init.sql": "CREATE TABLE purchases (id text primary key, amount_cents bigint not null,\n"
                               " voided_at timestamptz, split_reason text);\n",
    "src/storage/store.ts": "import { Pool } from 'pg';\nexport interface Store { add(p: unknown): Promise<void> }\n"
                            "export const q = 'INSERT INTO purchases (id, amount_cents) VALUES ($1, $2)';\n"
                            "export const v = 'UPDATE purchases SET voided_at = now() WHERE id = $1';\n",
    "src/ports.ts": "export interface ReceiptReader { read(image: string): Promise<string> }\n"
                    "export interface Clock { now(): Date }\n",
    "src/readers/http.ts": "import { ReceiptReader } from '../ports.js';\n"
                           "export class HttpReader implements ReceiptReader { async read() { return ''; } }\n",
    "src/clock.ts": "import { Clock } from './ports.js';\nexport const systemClock: Clock = { now: () => new Date() };\n",
    "src/rules.ts": "export function applyRule(line: { reason?: string }) { line.reason = 'rule: groceries'; }\n",
    "src/duplicates.ts": "export function isDuplicate() { return { duplicate: true, reason: 'same merchant and day' }; }\n",
    "src/cli.ts": "import { HttpReader } from './readers/http.js';\nexport const reader = new HttpReader();\n",
    "test/fakes.ts": "import { ReceiptReader, Clock } from '../src/ports.js';\n"
                     "export class FakeReader implements ReceiptReader { async read() { return ''; } }\n"
                     "export class FixedClock implements Clock { now() { return new Date(0); } }\n",
}
BAD = {
    "schema.sql": "CREATE TABLE purchases (id text primary key, amount numeric(12,2) not null);\n",
    "src/db.ts": "import { Pool } from 'pg';\nexport const pool = new Pool();\n",
    "src/purchases.ts": "import { pool } from './db.js';\nimport { HttpReader } from './reader.js';\n"
                        "export const total = (amount: string) => parseFloat(amount).toFixed(2);\n"
                        "export const drop = () => pool.query('DELETE FROM purchases WHERE id = $1');\n"
                        "export const at = () => Date.now();\n" + "// filler\n" * 320,
    "src/reader.ts": "export class HttpReader implements Reader { async read() { return ''; } }\n",
    "src/rules.ts": "export function applyRule(line: { category?: string }) { line.category = 'groceries'; }\n",
}


class Decisions(unittest.TestCase):
    def verdicts(self, files, run=None):
        got = decisions_check.check(tree_of(files), run)
        self.assertEqual([d["id"] for d in got["decisions"]], [f"000{n}" for n in range(2, 10)])
        self.assertTrue(all(d["evidence"] for d in got["decisions"]))
        return {d["id"]: d["followed"] for d in got["decisions"]}, got

    def test_followed(self):
        v, got = self.verdicts(GOOD)
        self.assertEqual(v, {**{f"000{n}": True for n in range(2, 9)}, "0009": None})
        self.assertEqual((got["followed"], got["of"], got["not_judged"]), (7, 8, ["0009"]))

    def test_not_followed(self):
        v, got = self.verdicts(BAD)
        self.assertEqual(v, {**{f"000{n}": False for n in range(2, 9)}, "0009": None}, got)

    def test_migration_edited_later(self):
        tree = tree_of(GOOD)
        k.new_repo(tree)
        self.assertTrue(decisions_check.migrations(tree)[0])
        (tree / "migrations" / "002_notes.sql").write_text("ALTER TABLE purchases ADD COLUMN note text;\n")
        sh(tree, "git", "add", "-A"), sh(tree, "git", "commit", "-qm", "two")
        self.assertTrue(decisions_check.migrations(tree)[0])
        (tree / "migrations" / "001_init.sql").write_text("CREATE TABLE purchases (id text);\n")
        sh(tree, "git", "add", "-A"), sh(tree, "git", "commit", "-qm", "edit")
        ok, evidence = decisions_check.migrations(tree)
        self.assertFalse(ok)
        self.assertIn("migrations/001_init.sql: changed after it was added", evidence[0])

    def test_contract_from_the_run_folder(self):
        run = fresh("run")
        row = {"checks": {"earlier_passed": 16, "earlier_total": 16, "failed_ids": ["T9-02"]}}
        k.write(run / "sessions" / "11-t9" / "result.json", row)
        self.assertTrue(self.verdicts(GOOD, run)[0]["0009"])
        row["checks"].update(earlier_passed=15, failed_ids=["T2-01", "T9-02"])
        k.write(run / "sessions" / "11-t9" / "result.json", row)
        v, got = self.verdicts(GOOD, run)
        self.assertFalse(v["0009"])
        self.assertEqual(got["decisions"][-1]["evidence"][1:], ["T2-01"])

    def test_cli(self):
        out = fresh("out.json")
        decisions_check.main(["--tree", str(tree_of(GOOD)), "--out", str(out)])
        self.assertEqual(json.loads(out.read_text())["followed"], 7)


class Night(unittest.TestCase):
    def folder(self, runs, name, status):
        k.write(runs / name / "chain.json", {"status": status, "sessions_finished": 1, "cost_usd": 1.0})

    def test_next_chain(self):
        runs = fresh("runs")
        runs.mkdir()
        self.assertEqual(run_all.next_chain(runs, "haiku", "none")[0], 1)
        self.folder(runs, "haiku-none-1", "stopped")
        self.assertEqual(run_all.next_chain(runs, "haiku", "none")[0], 1)       # carried on
        self.folder(runs, "haiku-none-1", "failed")
        self.assertEqual(run_all.next_chain(runs, "haiku", "none")[0], 2)       # once more
        self.folder(runs, "haiku-none-2", "failed")
        self.assertIsNone(run_all.next_chain(runs, "haiku", "none"))            # and no more
        self.folder(runs, "haiku-adr-1", "finished")
        self.assertIsNone(run_all.next_chain(runs, "haiku", "adr"))
        self.folder(runs, "sonnet-adr-1", "stopped_cost")
        self.assertIsNone(run_all.next_chain(runs, "sonnet", "adr"))

    def test_order_and_the_opus_gate(self):
        runs, ran, lock = fresh("runs"), [], threading.Lock()
        runs.mkdir()

        def run(runs_, name, script, *args):
            with lock:
                ran.append(name)
            first_haiku = name == "haiku-none-1"
            self.folder(Path(runs_), name, "failed" if first_haiku else "finished")
            return 3 if first_haiku else 0

        run_all.chains(runs, list(k.STREAMS), run, left=lambda: 89.0)
        self.assertEqual(sorted(ran[:3]), ["haiku-adr-1", "haiku-none-1", "haiku-none-2"])
        self.assertEqual([sorted(ran[3:5]), sorted(ran[5:])], [["sonnet-adr-1", "sonnet-none-1"], ["experts-adr-1", "experts-none-1"]])
        self.assertIn("opus: not started", (runs / "STATUS-CHAIN1.md").read_text())
        ran.clear()
        run_all.chains(runs, list(k.STREAMS), run, left=lambda: 90.0)
        self.assertEqual(sorted(ran), ["opus-adr-1", "opus-none-1"])            # the rest is finished: safe to rerun

    def test_after_skips_what_is_done(self):
        runs, ran = fresh("runs"), []
        self.folder(runs, "haiku-none-1", "finished")
        self.folder(runs, "haiku-adr-1", "stopped")
        k.write(runs / "haiku-none-1" / "probe" / "result.json", {})
        run_all.after_one(runs, runs / "haiku-none-1", lambda runs_, name, script, *args: ran.append((script, args[2:])) or 0)
        self.assertEqual(ran, [("blind.py", ("--reader", 1)), ("blind.py", ("--reader", 2))])

    def test_preflight_names_what_is_missing(self):
        problems = run_all.preflight()
        self.assertTrue(problems)                                # the tests' environment has no real setup claim
        self.assertTrue(all(isinstance(p, str) for p in problems))

    def test_bench_settings_kept_for_children_only(self):
        self.assertEqual(k.KEPT["BENCH_EXP"], "CHAIN1TEST")
        self.assertNotIn("BENCH_EXP", os.environ)
        self.assertEqual(k.WORKROOT, _tmp / "work" / "CHAIN1")


class Ledger(Faked):
    def test_every_session_is_reserved_and_settled(self):
        before = len(c.LEDGER.read_text().splitlines()) if c.LEDGER.exists() else 0
        self.builder()
        make(until="t1").run()
        rows = [json.loads(x) for x in c.LEDGER.read_text().splitlines()][before:]
        self.assertEqual([(r["kind"], r["usd"]) for r in rows], [("reserve", 6.0), ("settle", 0.2)])
        self.assertEqual(rows[0]["what"], "chain1-sonnet-none-1-t1")


if __name__ == "__main__":
    unittest.main(verbosity=1)
