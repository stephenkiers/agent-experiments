"""Shared by the HI1 scripts (queue/tests/160-HI1.md): the pinned model, the work folder root, one
ledgered session, and the check that a folder given to a session is outside this repository.

Run with BENCH_EXP=HI1 BENCH_CAP=80. The ledger and its cap are harness/ch2/common.py's."""
import contextlib, datetime, hashlib, json, os, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "ch2"))
sys.path.insert(0, str(HERE.parent))
import common as c  # noqa: E402
import run_session  # noqa: E402

WORKROOT = Path(os.environ.get("BENCH_WORK") or Path.home() / "planning-bench-work") / "HI1"
# A session must not be told where the ledger or the repository is: common has read these, so drop them
# (the same step as harness/big1p.py). A session inherits the launching shell's BENCH_* variables.
for _k in ("BENCH_EXP", "BENCH_CAP", "BENCH_LEDGER", "BENCH_PRIVATE", "BENCH_RUNS_DIR", "BENCH_WORK"):
    os.environ.pop(_k, None)

MODEL = "claude-sonnet-5-6"        # builder, marker and bank matcher: the full id, never an alias
run_session.TIMEOUT = 60 * 60       # one session; as in b1 and stage2
MIN_SESSION = 0.25                  # a session is not started with less than this left of its build's budget
SANDBOXES = ("closed", "toolbox")   # closed: the bench's usual sandbox. toolbox: see toolbox.py


def now():
    return datetime.datetime.now().isoformat(timespec="seconds")


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def tilde(text):
    """Home paths are kept out of every record (this repository is public)."""
    return text.replace(str(Path.home()), "~")


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(tilde(value if isinstance(value, str) else json.dumps(value, indent=1)))
    return path


def append(path, row):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as f:
        f.write(tilde(json.dumps(row)) + "\n")


def outside(path):
    """Stop unless `path` is a place a session may work in: not inside this repository, and under no
    folder that is a git checkout or holds a CLAUDE.md (a session could read either)."""
    path = Path(path).resolve()
    if path == c.ROOT or c.ROOT in path.parents:
        sys.exit(f"{path} is inside this repository; a session may not work there")
    for parent in path.parents:
        if (parent / ".git").exists() or (parent / "CLAUDE.md").exists():
            sys.exit(f"{path} is under {parent}, which holds .git or CLAUDE.md; choose another BENCH_WORK")
    return path


@contextlib.contextmanager
def session_setup(settings=None, env=None):
    """For the length of one session: a settings file other than harness/sandbox-settings.json, and extra
    environment variables. run_session.py names its settings file itself and starts the session with this
    process's environment, so the file is swapped in the command just before it runs (the session record
    and its environment block then name the file that was used) and the variables are set and taken back."""
    inner, before = run_session.claude, {k: os.environ.get(k) for k in env or {}}

    def swapped(cmd, cwd, **kw):
        cmd[cmd.index("--settings") + 1] = str(settings)
        return inner(cmd, cwd, **kw)
    if settings:
        run_session.claude = swapped
    os.environ.update(env or {})
    try:
        yield
    finally:
        run_session.claude = inner
        for k, v in before.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)


def session(work, record, label, prompt, allowance, what, resume=None, settings=None, env=None):
    """One session with tools in `work`: hold its whole allowance, run it, settle what it cost.
    Returns the row kept in the build or marking record. `settings` and `env` are the toolbox sandbox's:
    its settings file and the database's connection string."""
    held = c.reserve(what, allowance)
    Path(record).parent.mkdir(parents=True, exist_ok=True)
    try:
        with session_setup(settings, env):
            rec = run_session.run_session(work, record, prompt, MODEL, resume, f"{allowance:.2f}", label)
    except BaseException:
        held.settle(None)
        raise
    r = rec["result"] or {}
    cost = held.settle(r.get("total_cost_usd"))
    return {"label": label, "exit_code": rec["exit_code"], "wall_seconds": rec["wall_seconds"], "cost_usd": cost,
            "missing_cost": held.missing, "allowance_usd": allowance, "turns": r.get("num_turns"),
            "session_id": r.get("session_id"), "subtype": r.get("subtype"),
            "hit_budget": r.get("subtype") == "error_max_budget_usd", "timed_out": rec["exit_code"] == -9,
            "models": sorted(r.get("modelUsage") or {}), "build_change": rec["build_change"],
            "text": r.get("result") or ""}


def listing(folder, skip=()):
    """Every file under `folder` (not .git, nor any folder named in `skip`): `bytes  path` lines."""
    folder = Path(folder)
    rows = []
    for p in sorted(folder.rglob("*")):
        rel = p.relative_to(folder)
        if p.is_file() and not {".git", "__pycache__", *skip} & set(rel.parts):
            rows.append(f"{p.stat().st_size:>9}  {rel}")
    return "\n".join(rows) + "\n"
