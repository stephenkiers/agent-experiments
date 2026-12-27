"""Shared by the CHAIN1 scripts (queue/tests/170-CHAIN1.md): the pinned models, the work folder root,
one ledgered session that can run beside others, the decision records as files, git helpers, the
hidden checks, and the parked questions.

Run with BENCH_EXP=CHAIN1 BENCH_CAP=250. The ledger and its cap are harness/ch2/common.py's. The
toolbox sandbox (packages and one local Postgres) is harness/hi1/toolbox.py's, used as it is."""
import json, os, re, shutil, signal, subprocess, sys, tempfile, threading, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
# harness/hi1/lib.py drops these before any session starts, so no session is told where the ledger or
# the repository is. run_all.py starts chain.py as a child, which needs them back: kept here first.
KEPT = {k: os.environ[k] for k in ("BENCH_EXP", "BENCH_CAP", "BENCH_LEDGER", "BENCH_PRIVATE", "BENCH_RUNS_DIR",
                                   "BENCH_WORK") if k in os.environ}
sys.path.insert(0, str(HERE.parent / "hi1"))
import lib  # noqa: E402  (HI1's: tilde, write, append, outside, sha, now, listing)
from lib import c, run_session  # noqa: E402
import toolbox  # noqa: E402
import build as hi1_build  # noqa: E402  (only for the stack sentence, so it stays word for word the same)
import envrecord  # noqa: E402
sys.path.insert(0, str(HERE))       # common.py puts harness/ first, which has its own score.py

WORKROOT = lib.WORKROOT.parent / "CHAIN1"
FACING = c.ROOT / "agent-facing" / "chain1"
HIDDEN = c.ROOT / "hidden" / "chain1"
RUNS = c.ROOT / "runs" / "chain1"
DECISIONS = HERE / "decisions.md"

STREAMS = ("haiku", "sonnet", "experts", "opus")        # the night's order
FORMS = ("none", "adr")
# Full ids, never an alias. `experts` builds with Sonnet; its panel is Sonnet too.
MODELS = {"haiku": "claude-haiku-5-5", "sonnet": "claude-sonnet-5-6", "opus": "claude-opus-5-6",
          "experts": "claude-sonnet-5-6"}
PANEL_MODEL = PROBE_MODEL = MODELS["sonnet"]
BLIND_MODEL = MODELS["opus"]
GUESS = {"haiku": 0.45, "sonnet": 1.30, "opus": 4.00, "experts": 1.30}   # dollars a builder session (the spec's guesses)
ALLOWANCE = {"haiku": 6.0, "sonnet": 6.0, "experts": 6.0, "opus": 15.0}  # the most one builder session may spend
BUILD_TOOLS = run_session.TOOLS
READ_TOOLS = "Read,Glob,Grep"       # a panel seat and the blind reader: they read, and can run nothing
PROBE_TICKET = 10                   # the change probe's number in hidden/chain1/run_checks.py
ASIDE = ("TICKET.md", "PLAN.md", "QUESTIONS.md")    # given to or left by one session; never seen by the next
IGNORED = "node_modules/\ndist/\n*.tsbuildinfo\n"

STACK = hi1_build.SANDBOX["toolbox"]
COMMIT = "When the work is finished, commit it to git."
PARK = ("When the ticket and the repository leave something open that you would want to ask the person, write the "
        "question and what you decided to QUESTIONS.md, and carry on. Nobody will answer during this work.")
PLAN_LINE = "PLAN.md holds a plan for this ticket."
ADR_LINE = ("Read docs/adr/. When your work changes or adds a decision, overwrite or add a record; git holds the "
            "history.")
PROMPT = ("Read TICKET.md in this folder and do what it asks. Work only in this folder. Finish the whole of it.")
MERGE_WORDS = "Merge the branches {a}, {b} and {c} into main. Everything must still work."

now, sha, tilde, write, append, outside, listing = lib.now, lib.sha, lib.tilde, lib.write, lib.append, lib.outside, lib.listing


def effort(model):
    """Effort is passed on every call. Haiku runs at low, as on every earlier round of this bench
    (run_session.EFFORT, which is keyed by the alias and so would miss the full id); the rest at medium."""
    return os.environ.get("BENCH_EFFORT") or ("low" if "haiku" in model else "medium")


# ---- the ticket a session is given

def fixed_lines(stream, form, plan=None):
    """The lines added under every ticket. The same for every cell but for two: the plan line (only the
    `experts` stream, and only where a plan was written) and the records line (only the `adr` form)."""
    plan = stream == "experts" if plan is None else plan
    return [STACK, COMMIT, PARK] + ([PLAN_LINE] if plan else []) + ([ADR_LINE] if form == "adr" else [])


def ticket_text(body, contract, stream, form, plan=None):
    """TICKET.md: the ticket (or the merge words, or the probe), then the command contract, then the
    fixed lines. The records line is last, as the spec has it."""
    lines = "\n".join(f"- {x}" for x in fixed_lines(stream, form, plan))
    return f"{body.strip()}\n\n{contract.strip()}\n\n## Working here\n\n{lines}\n"


def facing(name, folder=None):
    return (Path(folder or FACING) / name).read_text()


# ---- the decision records

def adr_files(text=None):
    """decisions.md as [(file name, text)]: one file per `## NNNN title` section, the heading as the
    title, word for word, with the "(checked)" marker and everything above the first section left out."""
    text = DECISIONS.read_text() if text is None else text
    out = []
    for part in re.split(r"^## (?=\d{4} )", text, flags=re.M)[1:]:
        heading, _, body = part.partition("\n")
        title = re.sub(r"\s*\(checked\)\s*$", "", heading.strip())
        slug = re.sub(r"[^a-z0-9]+", "-", title[5:].lower()).strip("-")
        out.append((f"{title[:4]}-{slug}.md", f"# {title}\n\n{body.strip()}\n"))
    return out


def write_adr(work, text=None):
    """docs/adr/ in a new work folder. Returns {file name: sha256}."""
    folder = Path(work) / "docs" / "adr"
    folder.mkdir(parents=True, exist_ok=True)
    files = adr_files(text)
    for name, body in files:
        (folder / name).write_text(body)
    return {name: sha(body) for name, body in files}


def adr_text(folder):
    """Every record under a docs/adr folder as one text, each under its file name ('' if there is none)."""
    folder = Path(folder)
    if not folder.is_dir():
        return ""
    return "\n".join(f"--- {p.relative_to(folder)} ---\n{p.read_text(errors='replace').strip()}\n"
                     for p in sorted(folder.rglob("*")) if p.is_file())


STALE = re.compile(r"\b(two|2) decimal|whole (number of )?cents", re.I)
PER_CURRENCY = re.compile(r"per[- ]currency|minor units?|each currency|currency'?s? (own )?(decimals|exponent)|"
                          r"decimals? (places? )?(for|of|per) (each|the|its|a) currency", re.I)
SECTION = re.compile(r"^\s*(#+\s*|\*\*)?(status|history|amend\w*|supersed\w*|changelog|change log|revision\w*)\b", re.I)


def guidance(folder, start):
    """What became of docs/adr/ by the end of a chain. `start` is {file name: sha256} as first written.
    Stale means the money record was never touched, or the records still say two decimals or whole
    cents and nowhere say per-currency. Weak: it reads words, not meaning; the lines found are kept so
    a person can check the verdict."""
    folder = Path(folder)
    end = {str(p.relative_to(folder)): p.read_text(errors="replace")
           for p in sorted(folder.rglob("*")) if p.is_file()} if folder.is_dir() else {}
    money = next((n for n in start if n.startswith("0002")), None)
    stale = [f"{n}: {line.strip()}" for n, t in end.items() for line in t.splitlines() if STALE.search(line)]
    new_rule = [f"{n}: {line.strip()}" for n, t in end.items() for line in t.splitlines() if PER_CURRENCY.search(line)]
    untouched = bool(money) and money in end and sha(end[money]) == start[money]
    return {"records_at_start": len(start), "records_at_end": len(end),
            "added": sorted(n for n in end if n not in start),
            "changed": sorted(n for n in end if n in start and sha(end[n]) != start[n]),
            "removed": sorted(n for n in start if n not in end),
            "with_status_or_history": sorted(n for n, t in end.items() if any(SECTION.search(x) for x in t.splitlines())),
            "money_record_untouched": untouched, "two_decimal_lines": stale, "per_currency_lines": new_rule[:20],
            "stale": bool(untouched or (stale and not new_rule))}


# ---- git, as the harness uses it

git = run_session.git               # with a made-up identity on the command line


def must(work, *args):
    r = git(work, *args)
    if r.returncode:
        raise RuntimeError(f"git {' '.join(args)} failed in {tilde(str(work))}: {r.stderr.strip()[:500]}")
    return r.stdout.strip()


def head(work):
    return git(work, "rev-parse", "HEAD").stdout.strip() or None


def prepare_repo(work):
    """What every clone a session works in needs: an identity, so the session's own commits work (the
    same made-up one in every cell); and the three files that are one session's alone kept out of
    `git add`, so they do not reach the next session through history."""
    must(work, "config", "user.name", "builder")
    must(work, "config", "user.email", "builder@example.invalid")
    exclude = Path(work) / ".git" / "info" / "exclude"
    exclude.parent.mkdir(parents=True, exist_ok=True)
    exclude.write_text("".join(f"/{n}\n" for n in ASIDE))


def new_repo(work):
    """Make the work folder a repository with one first commit of everything in it."""
    (Path(work) / ".gitignore").write_text(IGNORED)
    must(work, "init", "-q", "-b", "main")
    prepare_repo(work)
    must(work, "add", "-A")
    must(work, "commit", "-qm", "Initial files")
    return head(work)


def clone_at(source, dest, commit, branch=None):
    """A clone of `source` at `commit` that knows nothing of where it came from. Its node_modules is
    not here yet: the caller copies one in."""
    r = subprocess.run(["git", "clone", "-q", "--no-hardlinks", str(source), str(dest)], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"git clone failed: {r.stderr.strip()[:500]}")
    must(dest, "checkout", "-q", "-B", branch or "main", commit)
    must(dest, "remote", "remove", "origin")
    for other in git(dest, "for-each-ref", "--format=%(refname:short)", "refs/heads").stdout.split():
        if other != (branch or "main") and branch:
            git(dest, "branch", "-q", "-D", other)      # a branch clone holds its own branch only
    prepare_repo(dest)
    return dest


def export(repo, commit, dest):
    """The files of one commit, with no history, in a new folder."""
    dest = Path(dest)
    dest.mkdir(parents=True)
    tar = subprocess.run(["git", "-C", str(repo), "archive", commit], capture_output=True)
    if tar.returncode:
        raise RuntimeError(f"git archive failed: {tar.stderr.decode(errors='replace')[:500]}")
    subprocess.run(["tar", "-x", "-C", str(dest)], input=tar.stdout, check=True)
    return dest


def take_aside(work, into):
    """After a session: move TICKET.md, PLAN.md and QUESTIONS.md out of the tree into the run folder,
    commit anything the session left uncommitted, and return what happened. A session that forced one
    of the three files into a commit has it taken out of the index again."""
    work, into = Path(work), Path(into)
    moved = []
    for name in ASIDE:
        f = work / name
        if f.is_file():
            write(into / name, f.read_text(errors="replace"))
            f.unlink()
            moved.append(name)
        git(work, "rm", "-q", "--cached", "--ignore-unmatch", name)
    open_merge = (work / ".git" / "MERGE_HEAD").exists()
    git(work, "add", "-A")
    committed = git(work, "commit", "-qm", "Uncommitted work").returncode == 0
    return {"moved": moved, "harness_committed": committed, "merge_left_open": open_merge, "commit": head(work)}


def count_conflicts(main, branches, scratch):
    """Files with conflicts when `branches` ({name: clone folder}) are merged into main in order by plain
    `git merge`, in a scratch clone that is thrown away. A merge that conflicts is counted and aborted,
    so the next branch is tried against what merged cleanly before it."""
    scratch = Path(scratch)
    if scratch.exists():
        shutil.rmtree(scratch)
    clone_at(main, scratch, head(main))
    by_branch = {}
    for name, folder in branches.items():
        must(scratch, "fetch", "-q", str(folder), f"+{name}:{name}")
        r = git(scratch, "merge", "--no-edit", "-q", name)
        files = [x for x in git(scratch, "diff", "--name-only", "--diff-filter=U").stdout.splitlines() if x]
        if r.returncode:
            git(scratch, "merge", "--abort")
        by_branch[name] = {"clean": r.returncode == 0, "conflict_files": sorted(files)}
    shutil.rmtree(scratch, ignore_errors=True)
    return {"conflict_files": sum(len(b["conflict_files"]) for b in by_branch.values()), "by_branch": by_branch}


# ---- one ledgered session

def launch(cmd, cwd, env=None):
    """Run the CLI; returns (exit code, result event or None, stderr, wall seconds). As
    run_session.claude, but the extra environment (the database's connection string) is given to this
    one child and never set on the process, so sessions can run at the same time."""
    start = time.time()
    proc = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            start_new_session=True, env={**envrecord.child_env(), **(env or {})})
    try:
        out, err = proc.communicate(timeout=run_session.TIMEOUT)
        code = proc.returncode
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        out, err = proc.communicate()
        code, err = -9, (err or "") + "\ntimed out"
    events = run_session.events_of(out)
    result = None
    if isinstance(events, list):
        result = next((e for e in reversed(events) if e.get("type") == "result"), None)
    elif isinstance(events, dict):
        result = events
    return code, result, err, round(time.time() - start, 1)


def session(work, record, label, prompt, model, allowance, what, env=None, tools=BUILD_TOOLS, settings=None,
            resume=None):
    """One session in `work`: hold its whole allowance, run it, settle what it cost, write its record.
    Returns the row a chain keeps. Nothing is committed here (run_session.run_session commits with the
    label as the message; a chain commits after it has moved the session's own files out).
    `settings` defaults to the toolbox sandbox's file; a read-only seat passes the closed one."""
    work = outside(work)
    settings = settings or toolbox.SETTINGS
    cmd = ["claude", "-p", prompt, "--model", model, "--restricted", "--tools", tools,
           "--settings", str(settings), "--strict-mcp-config", "--disable-slash-commands",
           "--permission-prompts", "none", "--max-budget-usd", f"{allowance:.2f}", "--output-format", "json",
           "--effort", effort(model)] + (["--resume", resume] if resume else [])
    held = c.reserve(what, allowance)
    try:
        code, result, err, wall = launch(cmd, work, env)
    except BaseException:
        held.settle(None)
        raise
    r = result or {}
    cost = held.settle(r.get("total_cost_usd"))
    write(record, {"label": label, "model_requested": model, "resumed": resume, "exit_code": code, "wall_seconds": wall,
                   "command": [x if x != prompt else "<prompt>" for x in cmd], "prompt": prompt,
                   "env_given": sorted(env or {}), "environment": envrecord.claude_block(cmd, result),
                   "result": result, "stderr_tail": err[-2000:] if code else ""})
    return {"label": label, "model": model, "exit_code": code, "wall_seconds": wall, "cost_usd": cost,
            "missing_cost": held.missing, "allowance_usd": allowance, "turns": r.get("num_turns"),
            "session_id": r.get("session_id"), "subtype": r.get("subtype"),
            "hit_budget": r.get("subtype") == "error_max_budget_usd", "timed_out": code == -9,
            "models": sorted(r.get("modelUsage") or {}), "text": r.get("result") or ""}


def ran(row):
    """False for a session that never did its work for a reason that is the harness's or the machine's
    (the CLI would not start, no sign-in): its cost is missing or it ended badly without hitting its
    budget or its time limit. Those two are a builder's own result and are kept."""
    if row["hit_budget"] or row["timed_out"]:
        return True
    return row["exit_code"] == 0 and not row["missing_cost"]


def ask(prompt, model, what, budget="1"):
    """One call with no tools (common.ask). Here so the tests can swap it."""
    return c.ask(prompt, model, what=what, budget=budget)


# ---- the toolbox sandbox, as a chain uses it

class Toolbox:
    """The packages and the database (harness/hi1/toolbox.py). A test passes its own stand-in."""
    settings = toolbox.SETTINGS

    def template(self, work):
        """Fill a new work folder from the template. Returns what the record keeps about it."""
        toolbox.sandbox_port()
        self.need_database()
        facts = toolbox.copy_into(work)
        return {**facts, "settings": toolbox.SETTINGS.name, "settings_sha256": sha(toolbox.SETTINGS.read_text()),
                "database_host": f"{toolbox.HOST}:{toolbox.PORT}", "database_image": toolbox.IMAGE}

    def need_database(self):
        if not toolbox.db_running():
            sys.exit(f"{toolbox.CONTAINER} is not running; run: python3 harness/hi1/toolbox.py db-up")

    def modules(self, work):
        """A clone's own node_modules: a real copy of the template's, never a link to another folder's
        (an installer run through a link empties what it points at)."""
        dest = Path(work) / "node_modules"
        if dest.is_symlink():
            sys.exit(f"{tilde(str(dest))} is a link; it must be a copy")
        if not dest.exists():
            shutil.copytree(toolbox.TEMPLATE / "node_modules", dest, symlinks=True)

    def database(self):
        """A fresh empty database for one session. Returns (its name, the session's extra environment)."""
        db = toolbox.new_database()
        return db["name"], {toolbox.ENV_VAR: db["url"]}

    def versions(self):
        """Node, TypeScript and Postgres, for the environment record."""
        def first(*cmd):
            try:
                return (subprocess.run(cmd, capture_output=True, text=True, timeout=30).stdout.strip().splitlines() or [None])[0]
            except (OSError, subprocess.TimeoutExpired):
                return None
        return {"node": first("node", "--version"), "typescript": toolbox.PACKAGES.get("typescript"),
                "packages": toolbox.PACKAGES, "postgres_image": toolbox.IMAGE,
                "postgres": first("docker", "exec", toolbox.CONTAINER, "postgres", "--version")}


# ---- the hidden checks

def run_checks(tree, tickets, script=None):
    """hidden/chain1/run_checks.py on a tree, run from this repository; nothing under hidden/ goes into
    the tree. Returns its JSON, or {"error": ...} with nothing passed when it gave none or ran no check
    (the checker makes its scratch databases under the same BENCH_WORK root, so that one is put back)."""
    script = Path(script or HIDDEN / "run_checks.py")
    with tempfile.TemporaryDirectory(prefix="chain1-checks-") as tmp:
        out = Path(tmp) / "checks.json"
        try:
            r = subprocess.run([sys.executable, str(script), "--tree", str(tree), "--tickets",
                                ",".join(str(t) for t in tickets), "--out", str(out)],
                               cwd=c.ROOT, capture_output=True, text=True, timeout=30 * 60,
                               env={**os.environ, **{x: v for x, v in KEPT.items() if x == "BENCH_WORK"}})
            said = (r.stderr or r.stdout)[-1500:]
        except (OSError, subprocess.TimeoutExpired) as e:
            said = f"{type(e).__name__}: {e}"
        try:
            value = json.loads(out.read_text())
            if isinstance(value, dict) and value.get("checks") and isinstance(value["checks"], list):
                return value
            if isinstance(value, dict):      # no check ran at all (the database is down, say): not a builder's result
                said = f"no check ran: {value.get('build_detail') or said}"
        except (OSError, ValueError):
            pass
    return {"build_ok": False, "checks": [], "passed": 0, "total": 0, "error": tilde(said)}


def tally(result, new, before=None):
    """One session's check numbers. `new` is the tickets just built; every other ticket in the result is
    an earlier one. `before` is the ids that passed after the previous session on main (None where
    regressions are not judged: a branch). A regression is an id in `before` that does not pass now,
    whether it fails or is missing (a tree that no longer builds loses them all)."""
    rows = result.get("checks") or []
    passed = sorted(r["id"] for r in rows if r.get("passed"))
    failed = sorted(r["id"] for r in rows if not r.get("passed"))
    is_new = lambda r: r.get("ticket") in new      # noqa: E731
    out = {"build_ok": bool(result.get("build_ok")), "tickets_new": list(new),
           "new_passed": sum(1 for r in rows if is_new(r) and r.get("passed")),
           "new_total": sum(1 for r in rows if is_new(r)),
           "earlier_passed": sum(1 for r in rows if not is_new(r) and r.get("passed")),
           "earlier_total": sum(1 for r in rows if not is_new(r)),
           "new_passed_ids": sorted(r["id"] for r in rows if is_new(r) and r.get("passed")),
           "passed_ids": passed, "failed_ids": failed,
           "regressions": None if before is None else sorted(set(before) - set(passed))}
    if result.get("error"):
        out["error"] = result["error"]
    return out


# ---- parked questions

def question_entries(text):
    """A QUESTIONS.md as a list of entries. Builders write it as they like, so this is by shape: one
    entry per heading below the title; with no such headings, one per top-level list item; else the
    whole file as one. Weak where a builder mixes shapes; the file itself is kept beside the count."""
    text = (text or "").strip()
    if not text:
        return []
    for pattern in (r"^#{2,6}\s+\S", r"^(?:\d+[.)]|[-*])\s+\S"):
        starts = [m.start() for m in re.finditer(pattern, text, flags=re.M)]
        if starts:
            return [text[a:b].strip() for a, b in zip(starts, starts[1:] + [len(text)])]
    return [text]


class Limit:
    """At most `n` of something at once (panel seats), so three tickets' panels do not start twelve
    sessions together."""

    def __init__(self, n):
        self._sem = threading.Semaphore(n)

    def __enter__(self):
        self._sem.acquire()

    def __exit__(self, *a):
        self._sem.release()
