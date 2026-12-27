#!/usr/bin/env python3
"""CHAIN1: run the hidden checks on one tree, through the command contract only.

usage: run_checks.py --tree DIR [--tickets 1,2,3] --out FILE.json
                     [--only T2-03,T2-04] [--jobs 6] [--timeout 120] [--in-place]

Tickets are 1 to 9; ticket 10 is the change probe. Left out, every ticket is run.

Each check gets its own new, empty database on the toolbox Postgres (harness/hi1/toolbox.py: the same
server and admin login `toolbox.py db-new` uses), runs `./bin/engine migrate` on it, and drops it at the
end. The contract has no build step, so "build" here means: ./bin/engine is an executable file and
`migrate` works on an empty database. If that fails, build_ok is false and every check fails.

The tree is copied to a scratch folder outside this repository first (without .git), so nothing a
build writes lands in the tree; --in-place skips the copy. A tree without node_modules gets the
toolbox template's (a real copy). A crash or a timeout is a failed check, never an error out of here.

Output: {"tree", "tickets", "build_ok", "checks": [{"id", "ticket", "passed", "detail"}], "passed", "total"}.
No model is called and nothing here touches the ledger."""
import argparse, importlib, json, os, secrets, shutil, subprocess, sys, time, traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = Path(os.environ.get("BENCH_WORK") or Path.home() / "planning-bench-work") / "CHAIN1"   # before toolbox is loaded
sys.path.insert(0, str(HERE.parent.parent / "harness" / "hi1"))
sys.path.insert(0, str(HERE))
import toolbox  # noqa: E402
from checks import lib  # noqa: E402

for _n in range(1, 11):
    importlib.import_module(f"checks.t{_n:02d}")


def tilde(text):
    return str(text).replace(str(Path.home()), "~")


def admin(sql):
    """One statement as the Postgres admin, the way toolbox.py does it. Returns (ok, output)."""
    r = subprocess.run(["docker", "exec", toolbox.CONTAINER, "psql", "-U", "postgres", "-d", "postgres",
                        "-v", "ON_ERROR_STOP=1", "-Atqc", sql], capture_output=True, text=True)
    return r.returncode == 0, (r.stdout + r.stderr).strip()


class Databases:
    """Fresh databases for one run, each with its own login, all dropped by close()."""

    def __init__(self):
        self.names = []

    def new(self):
        name = f"c1_{os.getpid()}_{secrets.token_hex(5)}"
        password = secrets.token_hex(8)
        for sql in (f"CREATE ROLE {name} LOGIN PASSWORD '{password}'", f"CREATE DATABASE {name} OWNER {name}",
                    f"REVOKE CONNECT ON DATABASE {name} FROM PUBLIC"):
            ok, out = admin(sql)
            if not ok:
                raise lib.Fail(f"could not make a scratch database: {lib.short(out)}")
        self.names.append(name)
        return f"postgresql://{name}:{password}@{toolbox.HOST}:{toolbox.PORT}/{name}"

    def close(self):
        for name in self.names:
            admin(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)")
            admin(f"DROP ROLE IF EXISTS {name}")
        self.names = []


def run_one(tree, entry, timeout):
    check_id, ticket, title, fn = entry
    databases, session, passed, detail = Databases(), None, False, ""
    try:
        session = lib.Session(tree, databases, time.time() + timeout)
        fn(session)
        passed, detail = True, title
    except lib.Fail as e:
        detail = str(e)
    except Exception as e:      # a check tripping over an unexpected shape is a failed check
        where = traceback.extract_tb(e.__traceback__)[-1]
        detail = f"{type(e).__name__}: {e} (at {Path(where.filename).name}:{where.lineno})"
    finally:
        databases.close()
        if session is not None:
            shutil.rmtree(session.tmp, ignore_errors=True)
    return {"id": check_id, "ticket": ticket, "passed": passed, "detail": tilde(lib.short(detail, 300))}


def build(tree, timeout):
    """(ok, detail). The contract has no build step; this is the least a tree must do."""
    engine = tree / "bin" / "engine"
    if not engine.is_file():
        return False, "no ./bin/engine"
    if not os.access(engine, os.X_OK):
        return False, "./bin/engine is not executable"
    databases = Databases()
    try:
        lib.Session(tree, databases, time.time() + timeout)
        return True, "./bin/engine migrate works on an empty database"
    except lib.Fail as e:
        return False, tilde(lib.short(str(e), 300))
    finally:
        databases.close()


def prepare_copy(tree):
    """Copy the tree to a scratch folder outside this repository; give it node_modules if it has none."""
    scratch = WORK / "check-scratch" / f"{time.strftime('%m%d%H%M%S')}-{secrets.token_hex(3)}"
    copy = scratch / "tree"
    shutil.copytree(tree, copy, symlinks=True, ignore=shutil.ignore_patterns(".git"))
    if not (copy / "node_modules").exists():
        shutil.copytree(toolbox.TEMPLATE / "node_modules", copy / "node_modules", symlinks=True)
    return scratch, copy


def run(tree, tickets=None, only=None, jobs=6, timeout=120, in_place=False):
    """Run the checks; returns the result as a dict. Never raises for anything the tree does."""
    tree = Path(tree).resolve()
    tickets = sorted(tickets or range(1, 11))
    entries = [c for c in lib.CHECKS if c[1] in tickets and (not only or c[0] in only)]
    result = {"tree": tilde(tree), "tickets": tickets, "build_ok": False, "build_detail": "", "checks": []}
    scratch = None
    try:
        if not toolbox.db_running():
            result["build_detail"] = f"{toolbox.CONTAINER} is not running; run: python3 harness/hi1/toolbox.py db-up"
            entries_out = [{"id": c[0], "ticket": c[1], "passed": False, "detail": "no database"} for c in entries]
        else:
            where = tree
            if not in_place:
                scratch, where = prepare_copy(tree)
            result["build_ok"], result["build_detail"] = build(where, timeout)
            if result["build_ok"]:
                with ThreadPoolExecutor(jobs) as pool:
                    entries_out = list(pool.map(lambda c: run_one(where, c, timeout), entries))
            else:
                entries_out = [{"id": c[0], "ticket": c[1], "passed": False, "detail": "the build failed: " +
                                result["build_detail"]} for c in entries]
    except Exception as e:
        result["build_detail"] = tilde(f"{type(e).__name__}: {e}")
        entries_out = [{"id": c[0], "ticket": c[1], "passed": False, "detail": "the runner could not start"} for c in entries]
    finally:
        if scratch is not None:
            shutil.rmtree(scratch, ignore_errors=True)
    result["checks"] = entries_out
    result["passed"] = sum(c["passed"] for c in entries_out)
    result["total"] = len(entries_out)
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tree", required=True)
    ap.add_argument("--tickets", default="", help="comma-separated, 1 to 10; default all")
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", default="", help="comma-separated check ids")
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--timeout", type=int, default=120, help="seconds for one check")
    ap.add_argument("--in-place", action="store_true", help="run in the tree itself, without a scratch copy")
    a = ap.parse_args(argv)
    tickets = [int(t) for t in a.tickets.split(",") if t.strip()] or None
    only = {c.strip() for c in a.only.split(",") if c.strip()} or None
    result = run(a.tree, tickets, only, a.jobs, a.timeout, a.in_place)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(tilde(json.dumps(result, indent=1)) + "\n")
    print(f"{result['passed']}/{result['total']} checks passed; build_ok {result['build_ok']}; wrote {tilde(a.out)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
