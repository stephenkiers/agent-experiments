#!/usr/bin/env python3
"""CHAIN1: one whole chain of one cell (queue/tests/170-CHAIN1.md): eleven sessions, each a fresh agent
that sees only the repository and its ticket.

usage: chain.py --stream {haiku,sonnet,opus,experts} --form {none,adr} --chain N
                --out runs/chain1/<stream>-<form>-<N> [--allowance DOLLARS] [--until LABEL]
                [--past-cost-stop]

    t1 on main; t2, t3, t4 each on its own branch in its own clone, at the same time; the merge
    session on main; t5 on main; t6, t7, t8 the same way; the merge; t9 on main.

The work is done under $BENCH_WORK/CHAIN1 (default ~/planning-bench-work/CHAIN1), outside this
repository: one job folder per chain, holding `main/` and one clone per branch. The final tree stays
there; its commit and a file listing go to the run folder.

A rerun carries on after the last finished session. A finished session's record is never deleted or
rewritten; a session that was cut short keeps what it left, in a folder marked interrupted, and is run
again from the commit before it.

After every session the harness moves TICKET.md, PLAN.md and QUESTIONS.md out of the tree, commits
anything left uncommitted, and runs the hidden checks for the new ticket and every earlier one on a
copy of that commit.

Stops by itself: at the cap; when t1 fails more than half its checks (status `failed`; run the next
--chain number); when the first two sessions cost more than three times the spec's guess (status
`stopped_cost`); when a session or the checks did not run at all (status `stopped`; run again).

Run with BENCH_EXP=CHAIN1 BENCH_CAP=250."""
import argparse, json, shutil, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chainlib as k  # noqa: E402
from chainlib import c  # noqa: E402
import decisions_check, panel  # noqa: E402,E401

# (stage, kind, tickets, the merge session that follows)
STAGES = [(1, "line", [1], None), (2, "branches", [2, 3, 4], "merge1"), (3, "line", [5], None),
          (4, "branches", [6, 7, 8], "merge2"), (5, "line", [9], None)]
ORDER = ["t1", "t2", "t3", "t4", "merge1", "t5", "t6", "t7", "t8", "merge2", "t9"]
STAGE_OF = {f"t{t}": s for s, _, ts, _ in STAGES for t in ts} | {m: s for s, _, _, m in STAGES if m}
ON_MAIN = [x for x in ORDER if STAGE_OF[x] in (1, 3, 5) or x.startswith("merge")]
ENV_SCRIPT = c.ROOT / "experiments" / "devtools-exemption-speed" / "layers" / "env.py"


class Stop(Exception):
    """The chain cannot go on now. `status` is what chain.json will say."""

    def __init__(self, why, status="stopped"):
        super().__init__(why)
        self.status = status


def environment(box):
    """Standing rule 9 (queue/README.md): the Mac, macOS and build, XProtect, SIP, power and load from
    the bench's own recorder, plus what this test uses: the pinned model ids, the effort passed to
    each, Claude Code, Node, TypeScript and Postgres."""
    try:
        said = subprocess.run([sys.executable, str(ENV_SCRIPT)], capture_output=True, text=True, timeout=120).stdout
        env = json.loads(said)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        env = {"error": "the machine recorder gave no record"}
    env["chain1"] = {"models": k.MODELS, "panel_model": k.PANEL_MODEL, "probe_model": k.PROBE_MODEL,
                     "blind_model": k.BLIND_MODEL, "effort": {m: k.effort(m) for m in sorted(set(k.MODELS.values()))},
                     "claude_code": c.cli_version(), **box.versions()}
    return env


class Chain:
    """One chain. `box`, `checks`, `session`, `ask`, `facing` and `env` are the real ones unless a test
    passes its own."""

    def __init__(self, stream, form, chain, out, allowance=None, until=None, past_cost_stop=False, box=None,
                 checks=None, session=None, ask=None, facing=None, env=None):
        self.stream, self.form, self.chain, self.out = stream, form, chain, Path(out).resolve()
        self.model = k.MODELS[stream]
        self.allowance = allowance or k.ALLOWANCE[stream]
        self.until, self.past_cost_stop = until, past_cost_stop
        self.box, self.checks = box or k.Toolbox(), checks or k.run_checks
        self.session, self.ask, self.facing, self.env = session or k.session, ask or k.ask, facing, env or environment
        self.tag = f"chain1-{stream}-{form}-{chain}"
        self.lock = threading.Lock()
        self.rec, self.job = None, None

    # ---- where things are

    @property
    def main(self):
        return self.job / "main"

    def folder(self, label):
        return self.out / "sessions" / f"{ORDER.index(label) + 1:02d}-{label}"

    def row(self, label):
        """A finished session's record, or None."""
        f = self.folder(label) / "result.json"
        return json.loads(f.read_text()) if f.exists() else None

    def before(self, label):
        """The check ids that passed after the last session on main before `label` ([] before t1)."""
        earlier = [x for x in ON_MAIN if ORDER.index(x) < ORDER.index(label)]
        row = self.row(earlier[-1]) if earlier else None
        return (row["checks"] or {}).get("passed_ids", []) if row else []

    def main_commit(self, label):
        """The commit main stood at before `label`: the last finished main session's, else the first commit."""
        for x in reversed([x for x in ON_MAIN if ORDER.index(x) < ORDER.index(label)]):
            if self.row(x):
                return self.row(x)["commit"]
        return self.rec["initial_commit"]

    # ---- start and resume

    def start(self):
        f = self.out / "chain.json"
        if f.exists():
            self.rec = json.loads(f.read_text())
            if (self.rec["stream"], self.rec["form"], self.rec["chain"]) != (self.stream, self.form, self.chain):
                sys.exit(f"{self.out} holds another cell's chain")
            if self.rec["status"] == "finished":
                sys.exit(f"{self.out} is finished; a run is never rewritten")
            if self.rec["status"] == "failed":
                sys.exit(f"{self.out} failed at t1 and is kept as it is; run --chain {self.chain + 1}")
            if self.rec["status"] == "stopped_cost" and not self.past_cost_stop:
                sys.exit(f"{self.out} was stopped for its cost; --past-cost-stop carries on, with the owner's say")
            self.job = Path(self.rec["work"]).expanduser()
            if not (self.main / ".git").exists():
                sys.exit(f"the chain's work folder {k.tilde(str(self.job))} is gone; it cannot be carried on")
            k.outside(self.job)
            k.write(self.out / f"environment-resumed-{time.strftime('%Y%m%d-%H%M%S')}.json", self.env(self.box))
            self.rec.update(status="running", stopped=None, resumed=self.rec.get("resumed", []) + [k.now()])
            self.save()
            return
        c.room(self.allowance)
        k.outside(k.WORKROOT).mkdir(parents=True, exist_ok=True)
        # a new folder every time; its name tells a session nothing about the cell
        self.job = Path(tempfile.mkdtemp(prefix=f"job-{time.strftime('%Y%m%d-%H%M%S')}-", dir=k.WORKROOT)).resolve()
        self.job.chmod(0o755)
        self.main.mkdir()
        facts = self.box.template(self.main)
        records = k.write_adr(self.main) if self.form == "adr" else None
        first = k.new_repo(self.main)
        k.write(self.out / "environment.json", self.env(self.box))
        self.rec = {"experiment": "CHAIN1", "status": "running", "stream": self.stream, "form": self.form,
                    "chain": self.chain, "model": self.model, "effort": k.effort(self.model),
                    "panel_model": k.PANEL_MODEL if self.stream == "experts" else None,
                    "prompt": k.PROMPT, "prompt_sha256": k.sha(k.PROMPT),
                    "fixed_lines": k.fixed_lines(self.stream, self.form),
                    "allowance_usd": self.allowance, "guess_usd_a_session": k.GUESS[self.stream],
                    "session_time_limit_s": k.run_session.TIMEOUT, "work": str(self.job), "toolbox": facts,
                    "records_sha256": records, "decisions_sha256": k.sha(k.DECISIONS.read_text()) if records else None,
                    "initial_commit": first, "started": k.now(), "frozen_commit": c.frozen_commit(),
                    "cli_version": c.cli_version(), "environment": c.environment(), "stopped": None, "sessions": []}
        self.save()

    def save(self):
        """chain.json, with one line per finished session rebuilt from the session folders."""
        with self.lock:
            rows = [r for r in (self.row(x) for x in ORDER) if r]
            keep = ("label", "kind", "stage", "cost_usd", "wall_seconds", "turns", "commit", "hit_budget", "timed_out")
            self.rec["sessions"] = [{**{x: r.get(x) for x in keep}, "panel_cost_usd": (r.get("panel") or {}).get("cost_usd"),
                                     "new": [r["checks"]["new_passed"], r["checks"]["new_total"]],
                                     "earlier": [r["checks"]["earlier_passed"], r["checks"]["earlier_total"]],
                                     "regressions": r["checks"]["regressions"]} for r in rows]
            builder = sum(r["cost_usd"] for r in rows)
            panels = sum((r.get("panel") or {}).get("cost_usd", 0) for r in rows)
            self.rec.update(builder_cost_usd=round(builder, 4), panel_cost_usd=round(panels, 4),
                            cost_usd=round(builder + panels, 4), sessions_finished=len(rows),
                            questions_parked=sum(r.get("questions", 0) for r in rows))
            k.write(self.out / "chain.json", self.rec)

    def set_aside(self, path):
        """Something a cut-short session left: kept under another name, never deleted."""
        if path.exists():
            path.rename(path.with_name(f"{path.name}.interrupted-{time.strftime('%Y%m%d-%H%M%S')}"))

    def reset_main(self, label):
        """Before a session on main: the tree exactly as the last finished session left it. After a
        finished session this changes nothing; after a cut-short one it drops what that one left."""
        k.git(self.main, "merge", "--abort")
        k.must(self.main, "checkout", "-q", "-f", "-B", "main", self.main_commit(label))
        k.git(self.main, "clean", "-fdq")
        for name in k.ASIDE:
            (self.main / name).unlink(missing_ok=True)

    # ---- one session

    def plan(self, label, tree, ticket, folder):
        """The `experts` stream's panel for one ticket, on a throwaway copy of the tree."""
        copy = self.job / f"panel-{label}"
        shutil.rmtree(copy, ignore_errors=True)
        k.export(tree, k.head(tree), copy)
        records = k.adr_text(copy / "docs" / "adr") if self.form == "adr" else None
        t0 = time.time()
        try:
            got = panel.plan(ticket, copy, records, folder / "panel", f"{self.tag}-{label}-panel", self.session, self.ask)
        finally:
            shutil.rmtree(copy, ignore_errors=True)
        got["elapsed_seconds"] = round(time.time() - t0, 1)
        if got["empty_plan"]:
            raise Stop(f"the panel wrote no plan for {label}")
        return got

    def one(self, label, tree, body, kind, ticket=None):
        """One fresh agent on one ticket in `tree`. Returns its row, without the checks."""
        folder = self.folder(label)
        self.set_aside(folder)
        folder.mkdir(parents=True)
        contract = k.facing("CONTRACT.md", self.facing)
        plan = None
        if self.stream == "experts" and kind != "merge":
            plan = self.plan(label, tree, f"{body.strip()}\n\n{contract.strip()}\n", folder)
            (tree / "PLAN.md").write_text(plan.pop("plan"))
        text = k.ticket_text(body, contract, self.stream, self.form, plan=bool(plan))
        (tree / "TICKET.md").write_text(text)
        start = k.head(tree)
        database, env = self.box.database()
        row = self.session(tree, folder / "session.json", label, k.PROMPT, self.model, self.allowance,
                           f"{self.tag}-{label}", env=env, settings=self.box.settings)
        k.write(folder / "reply.md", row.pop("text"))
        if not k.ran(row):
            k.write(folder / "did-not-run.json", row)
            raise Stop(f"session {label} did not run (exit code {row['exit_code']}); nothing is counted for it")
        mine = f"t{ticket}" if kind == "branch" else "main"
        left_on = k.git(tree, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
        commits = k.git(tree, "rev-list", "--count", f"{start}..HEAD").stdout.strip()
        aside = k.take_aside(tree, folder)
        if left_on != mine:
            # the session left another branch checked out: what it left is its result, so the branch the
            # chain follows is moved to it
            k.must(tree, "checkout", "-q", "-B", mine)
        questions = k.question_entries((folder / "QUESTIONS.md").read_text() if (folder / "QUESTIONS.md").exists() else "")
        row.update(n=ORDER.index(label) + 1, kind=kind, stage=STAGE_OF[label], ticket=ticket, tree=mine,
                   ticket_sha256=k.sha(text), database=database, started_from=start, commit=aside["commit"],
                   agent_commits=int(commits or 0), harness_committed=aside["harness_committed"],
                   merge_left_open=aside["merge_left_open"], left_on_branch=left_on, moved_out=aside["moved"],
                   questions=len(questions), panel=plan, at=k.now())
        return row

    def check(self, label, repo, commit, tickets, new, before):
        """The hidden checks on a copy of one commit (so nothing a check run leaves behind reaches the
        next session). Returns the tally kept in the session's row."""
        copy = self.job / f"check-{label}"
        shutil.rmtree(copy, ignore_errors=True)
        k.export(repo, commit, copy)
        self.box.modules(copy)
        try:
            result = self.checks(copy, list(tickets))
        finally:
            shutil.rmtree(copy, ignore_errors=True)
        k.write(self.folder(label) / "checks.json", result)
        return {**k.tally(result, list(new), before), "tickets_run": list(tickets)}

    def finished(self, label):
        """A finished session's row. One whose checks gave no result (the checker itself did not run) has
        them run again here, on the commit it recorded: the session is paid for and is not run again."""
        row = self.row(label)
        if row and row["checks"].get("error"):
            repo = self.main if row["tree"] == "main" else self.job / row["tree"]
            before = self.before(label) if row["tree"] == "main" else None
            row["checks"] = self.check(label, repo, row["commit"], row["checks"]["tickets_run"], row["checks"]["tickets_new"], before)
            row["checks_run_again"] = k.now()
            self.keep(label, row)
        return row

    def keep(self, label, row):
        k.write(self.folder(label) / "result.json", row)
        self.save()
        if row["checks"].get("error"):
            raise Stop(f"the hidden checks did not run after {label}: {row['checks']['error'][-300:]}")
        return row

    # ---- the three kinds of step

    def line(self, ticket):
        label = f"t{ticket}"
        row = self.finished(label)
        if row:
            return row
        self.reset_main(label)
        row = self.one(label, self.main, k.facing(f"T{ticket}.md", self.facing), "line", ticket)
        row["checks"] = self.check(label, self.main, row["commit"], range(1, ticket + 1), [ticket], self.before(label))
        return self.keep(label, row)

    def branch(self, ticket, base, earlier):
        """One branch ticket in its own clone of `base`, with its own node_modules and database. Its new
        checks are its own ticket's, on its branch; regressions are judged on main after the merge."""
        label = f"t{ticket}"
        row = self.finished(label)
        if row:
            return row
        tree = self.job / label
        self.set_aside(tree)
        k.clone_at(self.main, tree, base, branch=label)
        self.box.modules(tree)
        row = self.one(label, tree, k.facing(f"T{ticket}.md", self.facing), "branch", ticket)
        row["checks"] = self.check(label, tree, row["commit"], [*earlier, ticket], [ticket], None)
        return self.keep(label, row)

    def branches(self, tickets):
        """The three branch sessions of a stage, at the same time. All three are let finish before a
        stop in one of them is passed on."""
        base = self.main_commit(f"t{tickets[0]}")
        earlier = list(range(1, tickets[0]))
        with ThreadPoolExecutor(len(tickets)) as pool:
            jobs = [pool.submit(self.branch, t, base, earlier) for t in tickets]
        problems = [j.exception() for j in jobs if j.exception()]
        if problems:
            raise problems[0]
        return [j.result() for j in jobs]

    def merge(self, label, tickets):
        row = self.finished(label)
        if row:
            return row
        self.reset_main(label)
        names = [f"t{t}" for t in tickets]
        clones = {n: self.job / n for n in names}
        conflicts = k.count_conflicts(self.main, clones, self.job / f"scratch-{label}")
        for name, folder in clones.items():
            k.must(self.main, "fetch", "-q", str(folder), f"+{name}:{name}")
        (self.main / ".git" / "FETCH_HEAD").unlink(missing_ok=True)      # it names the clones' folders
        body = "# Merge\n\n" + k.MERGE_WORDS.format(a=names[0], b=names[1], c=names[2])
        row = self.one(label, self.main, body, "merge")
        merged = [n for n in names if k.git(self.main, "merge-base", "--is-ancestor", n, "HEAD").returncode == 0]
        row["checks"] = self.check(label, self.main, row["commit"], range(1, tickets[-1] + 1), tickets, self.before(label))
        on_branch = {i for t in tickets for i in self.row(f"t{t}")["checks"]["new_passed_ids"]}
        row["merge"] = {**conflicts, "branches_merged": merged,
                        "lost_in_merge": sorted(on_branch - set(row["checks"]["passed_ids"])),
                        "failing_after": len(row["checks"]["failed_ids"])}
        return self.keep(label, row)

    # ---- the stop rules

    def t1_rule(self, row):
        ch = row["checks"]
        if ch["new_total"] and (ch["new_total"] - ch["new_passed"]) * 2 > ch["new_total"]:
            raise Stop(f"t1 passed {ch['new_passed']} of {ch['new_total']} of its checks: more than half failed", "failed")

    def cost_rule(self):
        """The first two sessions (t1 and t2, by number) against three times the spec's guess."""
        rows = [r for r in (self.row("t1"), self.row("t2")) if r]
        spent, limit = sum(r["cost_usd"] for r in rows), 2 * 3 * k.GUESS[self.stream]
        if rows and spent > limit and not self.past_cost_stop:
            raise Stop(f"the first {len(rows)} session(s) cost ${spent:.2f}, over three times the guess for two "
                       f"(${limit:.2f})", "stopped_cost")

    def reached(self, labels):
        if self.until in labels:
            raise Stop(f"--until {self.until}")

    # ---- the whole chain

    def run(self):
        self.start()
        try:
            for _, kind, tickets, merge in STAGES:
                if kind == "line":
                    row = self.line(tickets[0])
                    if tickets[0] == 1:
                        self.t1_rule(row)
                        self.cost_rule()
                    self.reached([f"t{tickets[0]}"])
                else:
                    self.branches(tickets)
                    self.cost_rule()
                    self.reached([f"t{t}" for t in tickets])
                    self.merge(merge, tickets)
                    self.reached([merge])
            self.finish()
        except Stop as e:
            self.rec.update(status=e.status, stopped=str(e))
        except c.CapReached as e:
            self.rec.update(status="stopped", stopped=f"cap: {e}")
        self.rec["last_run_ended"] = k.now()
        self.save()
        return self.rec

    def finish(self):
        """The final tree stays in the work folder. The run folder gets its commit, its file listing, its
        history, the eight decisions checked on it, and what became of docs/adr/."""
        commit = self.row("t9")["commit"]
        k.write(self.out / "files.txt", k.listing(self.main, ("node_modules", "dist")))
        k.write(self.out / "history.txt", k.git(self.main, "log", "--reverse", "--shortstat", "--format=%h %s").stdout)
        k.write(self.out / "final.json", {"commit": commit, "tree": str(self.main), "at": k.now(),
                                          "files": len(k.listing(self.main, ("node_modules", "dist")).splitlines())})
        k.write(self.out / "decisions.json", decisions_check.check(self.main, self.out))
        if self.form == "adr":
            adr = self.main / "docs" / "adr"
            k.write(self.out / "guidance.json", k.guidance(adr, self.rec["records_sha256"]))
            for p in (sorted(adr.rglob("*")) if adr.is_dir() else []):
                if p.is_file():
                    k.write(self.out / "final-adr" / p.relative_to(adr), p.read_text(errors="replace"))
        self.rec.update(status="finished", finished=k.now(), final_commit=commit)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stream", required=True, choices=sorted(k.MODELS))
    ap.add_argument("--form", required=True, choices=k.FORMS)
    ap.add_argument("--chain", required=True, type=int)
    ap.add_argument("--out", required=True, help="the run folder: runs/chain1/<stream>-<form>-<N>")
    ap.add_argument("--allowance", type=float, help="dollars one builder session may spend (default 6; opus 15)")
    ap.add_argument("--until", choices=ORDER, help="stop after this session (a smoke run: --until t1)")
    ap.add_argument("--past-cost-stop", action="store_true", help="carry on a chain the cost rule stopped")
    a = ap.parse_args(argv)
    rec = Chain(a.stream, a.form, a.chain, a.out, a.allowance, a.until, a.past_cost_stop).run()
    print(k.tilde(json.dumps({x: rec.get(x) for x in ("stream", "form", "chain", "status", "stopped", "sessions_finished",
                                                       "cost_usd", "panel_cost_usd", "work")})))
    return {"finished": 0, "stopped": 2, "failed": 3, "stopped_cost": 4}.get(rec["status"], 1)


if __name__ == "__main__":
    sys.exit(main())
