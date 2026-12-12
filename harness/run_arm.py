#!/usr/bin/env python3
"""Run one arm through the milestones, unattended, and record everything in runs/NNNN-<name>/.

usage: run_arm.py --arm 1|2|3 --rep N [--milestones m1,m2] [--model sonnet] [--budget 4]

Before any session starts, the run's README and manifest are committed (what will be done and why).
When it ends, the records, scores and the build are committed. Nothing is pushed.
Agents never see test results: no arm gets feedback from the hidden tests."""
import argparse, datetime, json, re, shutil, subprocess, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import owner  # noqa: E402
from run_session import git, run_session  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
ARMS = {1: ("single-agent", "One session builds the milestone."),
        2: ("plan-then-build", "One session writes a plan without code; a fresh session implements it."),
        3: ("tickets", "One session writes a plan and splits it into 2 to 5 tickets; each ticket is "
                       "implemented by its own fresh session, one after another on the same code.")}

READ = "Read BRIEF.md, HOW-TO-ASK.md, M{n}.md and CONTRACT-M{n}.md. "
LATER = ("The repository already holds the code for the earlier milestones. Product answers from earlier "
         "milestones are in product-answers/. ")
ASK = "If you have product questions, ask them first as HOW-TO-ASK.md describes. "
NO_ASK = ("Questions for this milestone have already been asked; any answers are in ANSWERS.md. "
          "Do not ask more. ")
DONE = "When you finish, `./run.sh` must start the server as BRIEF.md describes."
PLAN = ("Do not write code in this session. Write an implementation plan for milestone {n} to PLAN-M{n}.md: "
        "the design, the modules and how they talk to each other, and the steps in order. ")
SPLIT = ("Then split the work into 2 to 5 tickets, one file each, named tickets/M{n}-01-<name>.md, "
         "tickets/M{n}-02-<name>.md and so on, in the order they must be done. A different engineer does "
         "each ticket and sees only the repository, so each ticket must stand on its own. ")


def sh(*cmd, cwd=ROOT):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def scrub_terms():
    terms = [str(Path.home()), Path.home().name]
    extra = ROOT / "private" / "scrub-terms.txt"
    if extra.exists():
        terms += [t.strip() for t in extra.read_text().splitlines() if t.strip()]
    return sorted(set(terms), key=len, reverse=True)


def scrub(folder):
    """Replace the experimenter's name, email and home path in every text file. Returns files changed."""
    changed = 0
    for f in folder.rglob("*"):
        if not f.is_file():
            continue
        try:
            text = f.read_text()
        except (UnicodeDecodeError, OSError):
            continue
        new = text
        for t in scrub_terms():
            new = re.sub(re.escape(t), "<redacted>", new, flags=re.I)
        if new != text:
            f.write_text(new)
            changed += 1
    return changed


class Run:
    def __init__(self, a):
        self.a, self.n_sessions, self.sessions = a, 0, []
        name, _ = ARMS[a.arm]
        taken = [int(p.name[:4]) for p in (ROOT / "runs").iterdir() if p.name[:4].isdigit()]
        self.id = f"{max(taken) + 1:04d}-arm{a.arm}-{name}-r{a.rep}"
        self.dir = ROOT / "runs" / self.id
        self.work = Path(a.workroot) / self.id
        (self.dir / "sessions").mkdir(parents=True)
        self.work.mkdir(parents=True)

    def session(self, label, prompt, resume=None):
        self.n_sessions += 1
        out = self.dir / "sessions" / f"{self.n_sessions:02d}-{label}.json"
        rec = run_session(self.work, out, prompt, self.a.model, resume, self.a.budget, label)
        r = rec["result"] or {}
        row = {"label": label, "exit_code": rec["exit_code"], "wall_seconds": rec["wall_seconds"],
               "cost_usd": r.get("total_cost_usd"), "turns": r.get("num_turns"),
               "build_change": rec["build_change"], "session_id": r.get("session_id")}
        self.sessions.append(row)
        print(f"  {label}: {row['wall_seconds']}s ${row['cost_usd']} {row['build_change']}", flush=True)
        return row

    def with_questions(self, m, label, prompt, after):
        """Run a session that may ask; if it asked, answer from the key and start it again."""
        row = self.session(label, prompt)
        q = self.work / "QUESTIONS.md"
        if not q.exists() or (self.work / "ANSWERS.md").exists():
            return None
        ans = owner.answer(q.read_text(), m, self.a.model)
        (self.work / "ANSWERS.md").write_text(ans["answers_md"])
        (self.dir / f"owner-{m}.json").write_text(json.dumps(ans, indent=2))
        print(f"  owner answered {len(ans['routing'])} questions; keys asked {ans['keys_asked']}", flush=True)
        self.session(label + "-after-answers", after, resume=row["session_id"])
        return ans

    def milestone(self, m):
        n, arm = m[1:], self.a.arm
        for f in ("BRIEF.md", "HOW-TO-ASK.md", f"M{n}.md", f"CONTRACT-M{n}.md"):
            shutil.copy(ROOT / "agent-facing" / f, self.work / f)
        read = READ.format(n=n) + (LATER if m != "m1" else "")
        if arm == 1:
            ans = self.with_questions(m, f"{m}-build", read + ASK + f"Build milestone {n}. " + DONE,
                                      f"The answers are in ANSWERS.md. Build milestone {n} now. " + DONE)
        else:
            plan = read + ASK + PLAN.format(n=n) + (SPLIT.format(n=n) if arm == 3 else "")
            after = ("The answers are in ANSWERS.md. Write the plan now"
                     + (" and split it into tickets" if arm == 3 else "") + ". Do not write code.")
            ans = self.with_questions(m, f"{m}-plan", plan, after)
            build = READ.format(n=n).replace("HOW-TO-ASK.md, ", "") + (LATER if m != "m1" else "") + NO_ASK
            if arm == 2:
                self.session(f"{m}-build", build + f"Read PLAN-M{n}.md and implement it. " + DONE)
            else:
                tickets = sorted((self.work / "tickets").glob(f"M{n}-*.md"))[:5] if (self.work / "tickets").exists() else []
                for i, t in enumerate(tickets, 1):
                    last = i == len(tickets)
                    self.session(f"{m}-ticket-{i:02d}", build + f"Read PLAN-M{n}.md and tickets/{t.name}. "
                                 f"Implement only that ticket. Tickets before it are already done. "
                                 + (DONE if last else ""))
                if not tickets:  # the plan session wrote no tickets: record it, and build from the plan
                    self.session(f"{m}-build-no-tickets", build + f"Read PLAN-M{n}.md and implement it. " + DONE)
        # file this milestone's questions and answers away so the next milestone can ask afresh
        (self.work / "product-answers").mkdir(exist_ok=True)
        for f in ("QUESTIONS.md", "ANSWERS.md"):
            if (self.work / f).exists():
                shutil.move(self.work / f, self.work / "product-answers" / f"M{n}-{f}")
        git(self.work, "add", "-A")
        git(self.work, "commit", "-qm", f"{m}: file questions and answers")
        score = sh(sys.executable, str(ROOT / "harness" / "score.py"), str(self.work), "--milestone", m).stdout
        (self.dir / f"score-{m}.json").write_text(score)
        try:
            s = json.loads(score)
        except ValueError:
            s = {"started": False, "error": "scorer printed no result"}
        print(f"  score {m}: {s.get('passed')}/{s.get('total')} key {s.get('key_decisions')}", flush=True)
        return {"milestone": m, "questions_asked": len(ans["routing"]) if ans else 0,
                "keys_asked": ans["keys_asked"] if ans else [], "started": s.get("started"),
                "tests_total": s.get("total"), "tests_passed": s.get("passed"), "suites": s.get("suites"),
                "key_decisions": s.get("key_decisions"), "failed": s.get("failed"),
                "python_lines": sum(len(f.read_text(errors="ignore").splitlines())
                                    for f in self.work.rglob("*.py") if ".git" not in f.parts)}

    def before(self):
        a, (name, what) = self.a, ARMS[self.a.arm]
        version = sh("claude", "--version").stdout.strip()
        manifest = {"run": self.id, "date": datetime.date.today().isoformat(), "arm": a.arm, "arm_name": name,
                    "repeat": a.rep, "milestones": a.milestones, "model_requested": a.model, "tool": f"Claude Code {version}",
                    "launcher": "harness/run_arm.py", "protocol_commit": sh("git", "rev-parse", "HEAD").stdout.strip(),
                    "session_budget_usd": a.budget, "sandboxed": True, "clean_configuration": True,
                    "test_feedback_to_agent": False, "protocol_frozen": False, "counts_toward_analysis": False,
                    "status": "started"}
        (self.dir / "manifest.json").write_text(json.dumps(manifest, indent=2))
        (self.dir / "README.md").write_text(f"""# Run {self.id}

**Status: started.** This file is committed before the first session, then completed when the run ends.

## What this run does
Arm {a.arm}, {name}, repeat {a.rep}, milestones {', '.join(a.milestones)}, model `{a.model}`.
{what} Each milestone starts with fresh sessions on the code the run has built so far.
Product questions are answered by the scripted owner (`harness/owner.py`) with the exact wording of the
answer key. No session sees the hidden tests or their results.

## Why
Exploratory run made before the protocol is frozen. It measures what a run costs and how long it
takes, checks that the launcher works unattended, and gives a first look at whether the arms differ
after milestone 2. It does not count toward the final analysis.

## What to expect (written before the run)
Milestone 1 is unlikely to separate the arms (run 0001 passed everything). If the arms differ, it
should show in milestone 2: answer-key decisions missed, and milestone 1 tests broken by the new work.
""")
        self.manifest = manifest
        sh("git", "add", str(self.dir))
        sh("git", "commit", "-qm", f"Run {self.id}: start\n\nArm {a.arm} ({name}), repeat {a.rep}, milestones "
           f"{', '.join(a.milestones)}, model {a.model}.\n{what}\nExploratory, protocol not frozen. Results follow in the next commit for this run.")

    def after(self, results, started, error):
        cost = round(sum(s["cost_usd"] or 0 for s in self.sessions), 4)
        owner_cost = round(sum(json.loads(f.read_text())["router_cost_usd"] for f in self.dir.glob("owner-*.json")), 4)
        secs = round(sum(s["wall_seconds"] for s in self.sessions), 1)
        summary = {"run": self.id, "arm": self.a.arm, "repeat": self.a.rep, "agent_cost_usd": cost,
                   "owner_cost_usd": owner_cost, "session_seconds": secs, "wall_seconds": round(time.time() - started, 1),
                   "sessions": [{k: v for k, v in s.items() if k != "session_id"} for s in self.sessions],
                   "milestones": results, "error": error}
        (self.dir / "summary.json").write_text(json.dumps(summary, indent=2))
        shutil.copytree(self.work, self.dir / "build", ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc"))
        private = ROOT / "private" / self.id
        private.mkdir(parents=True, exist_ok=True)
        git(self.work, "bundle", "create", str(private / "build-history.bundle"), "--all")
        self.manifest["status"] = "failed" if error else "finished"
        (self.dir / "manifest.json").write_text(json.dumps(self.manifest, indent=2))
        rows = "\n".join(
            f"| {r['milestone']} | {r['tests_passed']} of {r['tests_total']} | "
            f"{', '.join(k for k, v in (r['key_decisions'] or {}).items() if v == 'wrong') or 'none'} | "
            f"{r['questions_asked']} | {', '.join(r['keys_asked']) or 'none'} | {r['python_lines']} |" for r in results)
        sess = "\n".join(f"| {s['label']} | {s['wall_seconds']} | {s['cost_usd']} | {s['turns']} | {s['build_change'] or 'no change'} |"
                         for s in self.sessions)
        readme = (self.dir / "README.md").read_text().replace(
            "**Status: started.** This file is committed before the first session, then completed when the run ends.",
            f"**Status: {self.manifest['status']}.** The sections above the results were committed before the run.")
        readme += f"""
## Results
{('**The run stopped early:** ' + error) if error else ''}
Agent cost ${cost}, product-owner routing ${owner_cost}, {secs} seconds of session time.

| Milestone | Hidden tests passed | Key decisions wrong | Questions asked | Key decisions asked about | Python lines |
|---|---|---|---|---|---|
{rows}

| Session | Seconds | Cost (USD) | Turns | Change to the build |
|---|---|---|---|---|
{sess}

## Files
- `manifest.json`, `summary.json`: configuration and totals.
- `sessions/`: one record per session (prompt, cost, token use, the agent's last message).
- `owner-m*.json`: the agent's questions, how each was routed to the answer key, and the answers given.
- `score-m*.json`: hidden-test results after each milestone.
- `build/`: the code as it stood at the end. Its commit history is kept privately as a git bundle.
- Session transcripts are not published; they name the experimenter.
"""
        (self.dir / "README.md").write_text(readme)
        scrub(self.dir)
        leaks = [t for t in scrub_terms() if sh("grep", "-rIil", "--", t, str(self.dir)).stdout.strip()]
        if leaks:
            print(f"  NOT COMMITTED: personal terms still present in {self.dir}", flush=True)
            return summary
        sh("git", "add", str(self.dir))
        ms = "; ".join(f"{r['milestone']} {r['tests_passed']}/{r['tests_total']} tests" for r in results)
        sh("git", "commit", "-qm", f"Run {self.id}: {self.manifest['status']}\n\n{ms or 'no milestone scored'}.\n"
           f"Agent cost ${cost}, {secs} seconds of session time, {len(self.sessions)} sessions.\n"
           + (f"Stopped early: {error}\n" if error else ""))
        return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", type=int, required=True, choices=sorted(ARMS))
    ap.add_argument("--rep", type=int, default=1)
    ap.add_argument("--milestones", default="m1,m2")
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--budget", default="4")
    ap.add_argument("--workroot", required=True, help="folder outside this repository for build folders")
    a = ap.parse_args()
    a.milestones = a.milestones.split(",")
    run, started, results, error = Run(a), time.time(), [], None
    print(f"run {run.id}", flush=True)
    run.before()
    try:
        for m in a.milestones:
            results.append(run.milestone(m))
    except Exception as e:  # noqa: BLE001  record the failure with the run rather than lose the run
        error = f"{type(e).__name__}: {e}"
    summary = run.after(results, started, error)
    print(json.dumps({"run": run.id, "agent_cost_usd": summary["agent_cost_usd"],
                      "session_seconds": summary["session_seconds"], "error": error}), flush=True)
    return 1 if error else 0


if __name__ == "__main__":
    sys.exit(main())
