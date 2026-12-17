#!/usr/bin/env python3
"""Run one arm through the milestones, unattended, and record everything in runs/NNNN-<name>/.

usage: run_arm.py --arm 1|2|3 --rep N [--milestones m1,m2,m3] [--rounds 10] [--model sonnet]
                  [--budget 4] [--cap USD] [--purpose exploratory|calibration]

After the milestones, --rounds N applies change rounds R01..RN: one plain session per change, the same
in every arm, with no questions allowed. --cap stops the run before a stage once the agent cost so far
has reached it. Several runs may go at once: run numbers and commits are taken under a file lock.

Before any session starts, the run's README and manifest are committed (what will be done and why).
When it ends, the records, scores and the build are committed. Nothing is pushed.
Agents never see test results: no arm gets feedback from the hidden tests."""
import argparse, contextlib, datetime, fcntl, json, re, shutil, subprocess, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import envrecord  # noqa: E402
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


ROUND = ("Read BRIEF.md and CHANGE-R{nn}.md, then make the change it describes. The repository holds the "
         "working app. Its contract is CONTRACT-M1.md, CONTRACT-M2.md and CONTRACT-M3.md plus the earlier "
         "CHANGE-R*.md files; product answers already given are in product-answers/. Everything that "
         "worked before must keep working. Do not ask questions: where the change request is silent, "
         "decide yourself. ")
WHY = {"exploratory": """Exploratory run made before the protocol is frozen. It measures what a run costs and how long it
takes, and checks that the launcher works unattended. It does not count toward the final analysis.""",
       "calibration": """Calibration run. It is not part of any comparison between arms and does not count toward the final
analysis. Its purpose is to find out whether, and where, the plainest way of working breaks down as
change rounds pile up, so the real experiment can be sized: how many rounds it needs, and whether this
model breaks at all on this app."""}
EXPECT = {"exploratory": """Earlier Sonnet runs passed every milestone 1 and 2 test, so little separation is expected there.""",
          "calibration": """**Break, defined before the run:** the first stage at which a hidden test that passed at the previous
scoring fails, and stays failed at the next two scorings. A regression in the last two stages cannot be
confirmed and is reported as unconfirmed. `harness/breaks.py` applies this rule to `summary.json`.

Earlier Sonnet runs passed all 59 milestone 1 and 2 tests in every arm. If this run does not break in
ten rounds either, that is itself the finding: the rounds are too easy or too few for this model, and
the next lever is harder rounds, more rounds, or a weaker model."""}


@contextlib.contextmanager
def locked():
    """One run at a time may pick a run number or commit to this repository."""
    (ROOT / "private").mkdir(exist_ok=True)
    with open(ROOT / "private" / ".lock", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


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
        with locked():
            taken = [int(p.name[:4]) for p in (ROOT / "runs").iterdir() if p.name[:4].isdigit()]
            self.id = f"{max(taken) + 1:04d}-arm{a.arm}-{name}-r{a.rep}"
            self.dir = ROOT / "runs" / self.id
            (self.dir / "sessions").mkdir(parents=True)
        self.work = Path(a.workroot) / self.id
        self.work.mkdir(parents=True)

    def session(self, label, prompt, resume=None):
        self.n_sessions += 1
        out = self.dir / "sessions" / f"{self.n_sessions:02d}-{label}.json"
        budget = float(self.a.budget)
        if self.a.cap:  # never let one session take the run past its cap
            budget = max(0.05, min(budget, self.a.cap - self.spent()))
        rec = run_session(self.work, out, prompt, self.a.model, resume, f"{budget:.2f}", label)
        r = rec["result"] or {}
        row = {"label": label, "exit_code": rec["exit_code"], "wall_seconds": rec["wall_seconds"],
               "cost_usd": r.get("total_cost_usd"), "turns": r.get("num_turns"),
               "build_change": rec["build_change"], "session_id": r.get("session_id")}
        self.sessions.append(row)
        print(f"  {label}: {row['wall_seconds']}s ${row['cost_usd']} {row['build_change']}", flush=True)
        return row

    def spent(self):
        return sum(s["cost_usd"] or 0 for s in self.sessions)

    def stage(self, m):
        """Run one milestone or change round and add what it cost to its result row."""
        first = len(self.sessions)
        row = self.round(m) if m.startswith("r") else self.milestone(m)
        mine = self.sessions[first:]
        row.update(cost_usd=round(sum(s["cost_usd"] or 0 for s in mine), 4),
                   session_seconds=round(sum(s["wall_seconds"] for s in mine), 1),
                   turns=sum(s["turns"] or 0 for s in mine), sessions=len(mine))
        return row

    def round(self, r):
        nn = r[1:]
        shutil.copy(ROOT / "agent-facing" / "rounds" / f"R{nn}.md", self.work / f"CHANGE-R{nn}.md")
        self.session(f"{r}-change", ROUND.format(nn=nn) + DONE)
        return self.score(r, None)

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
        return self.score(m, ans)

    def score(self, m, ans):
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
        cap = (f"\nThe run stops before a stage once the agent cost so far has reached ${a.cap:.2f}."
               if a.cap else "")
        version = sh("claude", "--version").stdout.strip()
        manifest = {"run": self.id, "date": datetime.date.today().isoformat(), "arm": a.arm, "arm_name": name,
                    "repeat": a.rep, "purpose": a.purpose, "milestones": a.milestones, "change_rounds": a.rounds,
                    "run_cap_usd": a.cap, "model_requested": a.model, "tool": f"Claude Code {version}", "environment": envrecord.host(),
                    "launcher": "harness/run_arm.py", "protocol_commit": sh("git", "rev-parse", "HEAD").stdout.strip(),
                    "session_budget_usd": a.budget, "sandboxed": True, "clean_configuration": True,
                    "test_feedback_to_agent": False, "protocol_frozen": False, "counts_toward_analysis": False,
                    "status": "started"}
        (self.dir / "manifest.json").write_text(json.dumps(manifest, indent=2))
        (self.dir / "README.md").write_text(f"""# Run {self.id}

**Status: started.** This file is committed before the first session, then completed when the run ends.

## What this run does
Arm {a.arm}, {name}, repeat {a.rep}, milestones {', '.join(a.milestones)}, then {a.rounds} change rounds, model `{a.model}`.
{what} Each milestone starts with fresh sessions on the code the run has built so far.
Each change round is one fresh session given one change request (`agent-facing/rounds/`), with no
questions allowed. After every stage the build is scored against all hidden tests so far.{cap}
Product questions are answered by the scripted owner (`harness/owner.py`) with the exact wording of the
answer key. No session sees the hidden tests or their results.

## Why
{WHY[a.purpose]}

## What to expect (written before the run)
{EXPECT[a.purpose]}
""")
        self.manifest = manifest
        with locked():
            sh("git", "add", str(self.dir))
            sh("git", "commit", "-qm", f"Run {self.id}: start\n\nArm {a.arm} ({name}), repeat {a.rep}, milestones "
               f"{', '.join(a.milestones)}, {a.rounds} change rounds, model {a.model}.\n{what}\n"
               f"{a.purpose.capitalize()} run, protocol not frozen, not counted in the analysis. "
               "Results follow in the next commit for this run.")

    def after(self, results, started, error):
        cost = round(sum(s["cost_usd"] or 0 for s in self.sessions), 4)
        owner_cost = round(sum(json.loads(f.read_text())["router_cost_usd"] for f in self.dir.glob("owner-*.json")), 4)
        secs = round(sum(s["wall_seconds"] for s in self.sessions), 1)
        summary = {"run": self.id, "arm": self.a.arm, "repeat": self.a.rep, "purpose": self.a.purpose,
                   "model": self.a.model, "agent_cost_usd": cost,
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
            f"{sum(v['failed'] for k, v in (r['suites'] or {}).items() if k != r['milestone'])} | "
            f"{', '.join(k for k, v in (r['key_decisions'] or {}).items() if v == 'wrong') or 'none'} | "
            f"{r['questions_asked']} | {', '.join(r['keys_asked']) or 'none'} | {r['python_lines']} | {r.get('cost_usd')} |"
            for r in results)
        sess = "\n".join(f"| {s['label']} | {s['wall_seconds']} | {s['cost_usd']} | {s['turns']} | {s['build_change'] or 'no change'} |"
                         for s in self.sessions)
        readme = (self.dir / "README.md").read_text().replace(
            "**Status: started.** This file is committed before the first session, then completed when the run ends.",
            f"**Status: {self.manifest['status']}.** The sections above the results were committed before the run.")
        readme += f"""
## Results
{('**The run stopped early:** ' + error) if error else ''}
Agent cost ${cost}, product-owner routing ${owner_cost}, {secs} seconds of session time.

| Stage | Hidden tests passed | Earlier-stage tests failing | Key decisions wrong | Questions asked | Key decisions asked about | Python lines | Cost (USD) |
|---|---|---|---|---|---|---|---|
{rows}

| Session | Seconds | Cost (USD) | Turns | Change to the build |
|---|---|---|---|---|
{sess}

## Files
- `manifest.json`, `summary.json`: configuration and totals.
- `sessions/`: one record per session (prompt, cost, token use, the agent's last message).
- `owner-m*.json`: the agent's questions, how each was routed to the answer key, and the answers given.
- `score-*.json`: hidden-test results after each milestone and change round (all tests so far).
- `build/`: the code as it stood at the end. Its commit history is kept privately as a git bundle.
- Session transcripts are not published; they name the experimenter.
"""
        (self.dir / "README.md").write_text(readme)
        scrub(self.dir)
        leaks = [t for t in scrub_terms() if sh("grep", "-rIil", "--", t, str(self.dir)).stdout.strip()]
        if leaks:
            print(f"  NOT COMMITTED: personal terms still present in {self.dir}", flush=True)
            return summary
        ms = "; ".join(f"{r['milestone']} {r['tests_passed']}/{r['tests_total']} tests" for r in results)
        with locked():
            sh("git", "add", str(self.dir))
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
    ap.add_argument("--rounds", type=int, default=0, help="change rounds to apply after the milestones")
    ap.add_argument("--cap", type=float, default=0, help="stop before a stage once agent cost reaches this")
    ap.add_argument("--purpose", default="exploratory", choices=sorted(WHY))
    ap.add_argument("--workroot", required=True, help="folder outside this repository for build folders")
    a = ap.parse_args()
    a.milestones = a.milestones.split(",")
    stages = a.milestones + [f"r{i:02d}" for i in range(1, a.rounds + 1)]
    run, started, results, error = Run(a), time.time(), [], None
    print(f"run {run.id}", flush=True)
    run.before()
    try:
        for m in stages:
            if a.cap and run.spent() >= a.cap:
                error = f"cost cap ${a.cap:.2f} reached before {m}"
                break
            results.append(run.stage(m))
    except Exception as e:  # noqa: BLE001  record the failure with the run rather than lose the run
        error = f"{type(e).__name__}: {e}"
    summary = run.after(results, started, error)
    print(json.dumps({"run": run.id, "agent_cost_usd": summary["agent_cost_usd"],
                      "session_seconds": summary["session_seconds"], "error": error}), flush=True)
    return 1 if error else 0


if __name__ == "__main__":
    sys.exit(main())
