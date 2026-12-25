#!/usr/bin/env python3
"""BIG2's change checks: three per ticket (a, b, c) and, on long-range tickets, retention checks (r, s).

usage: checks.py <build-dir> [--upto K] [--only T01a,T02] [--jobs 4] [--commit N]
--commit N: every check due at ticket N (own checks of tickets 1..N and retention checks from 1..N, leaving
out those whose rule a ticket 1..N has reversed): the per-commit score. Without it, the same at ticket K (--upto).

The build is copied out first and the server runs boxed in (see ../signup/tests/club.py).
Prints {"boxed": ..., "results": {id: {ok, why, seconds}}, "passed": [...], "failed": [...]}."""
import argparse, importlib.util, json, shutil, sys, tempfile, time, traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
import lib  # noqa: E402


def load(folder=HERE / "checks"):
    if lib.CHECKS:   # a second load would register every name twice
        return lib.CHECKS
    for path in sorted(folder.glob("*.py")):
        spec = importlib.util.spec_from_file_location("big1_" + path.stem, path)
        spec.loader.exec_module(importlib.util.module_from_spec(spec))
    return lib.CHECKS


def run_one(name, build):
    fn = lib.CHECKS[name]
    options = dict(fn.options)
    start = options.pop("start", True)
    began, c = time.time(), None
    try:
        c = lib.Club(build, **options)
        if start:
            c.up()
        fn(c)
        res = {"ok": True, "why": ""}
    except lib.Fail as e:
        res = {"ok": False, "why": str(e)}
    except Exception as e:  # noqa: BLE001
        res = {"ok": False, "why": f"check broke: {type(e).__name__}: {e}", "trace": traceback.format_exc()[-600:]}
    finally:
        if c is not None:
            c.close()
    res["seconds"] = round(time.time() - began, 1)
    return name, res


def run(build, upto=90, only=None, jobs=4, commit=None):
    load()
    at = upto if commit is None else commit
    names = sorted(n for n, f in lib.CHECKS.items()
                   if f.ticket <= at and (only is None or n in only or n[:3] in only) and (only or f.until is None or at < f.until))
    tmp = Path(tempfile.mkdtemp(prefix="club-build-"))
    copy = tmp / "build"
    shutil.copytree(build, copy, ignore=shutil.ignore_patterns(".git", "__pycache__", "data"))
    try:
        if not (copy / "server.py").exists():
            results = {n: {"ok": False, "why": "there is no server.py"} for n in names}
        else:
            with ThreadPoolExecutor(jobs) as pool:
                results = dict(pool.map(lambda n: run_one(n, copy), names))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return {"boxed": lib.sys.modules["club"].BOXED, "results": results,
            "retention": sorted(n for n in names if lib.CHECKS[n].retention),
            "passed": sorted(n for n, r in results.items() if r["ok"]),
            "failed": sorted(n for n, r in results.items() if not r["ok"])}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("build")
    ap.add_argument("--upto", type=int, default=90)
    ap.add_argument("--commit", type=int)
    ap.add_argument("--only")
    ap.add_argument("--jobs", type=int, default=4)
    a = ap.parse_args()
    out = run(Path(a.build).resolve(), a.upto, set(a.only.split(",")) if a.only else None, a.jobs, a.commit)
    print(json.dumps(out, indent=1))
    return 0 if not out["failed"] else 1


if __name__ == "__main__":
    sys.exit(main())
