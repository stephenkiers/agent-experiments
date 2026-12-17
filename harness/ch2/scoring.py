"""Scoring a build: run the hidden checks several times, keep every run, and say which results are stable.

A condition product is scored by two check scripts: its own (`hidden/ch2/domains/<d>/checks.py`) and the
base's (the 46 sign-up checks, reported separately as regressions). Each script is run `runs` times
(BENCH_SCORE_RUNS, default 3) with `jobs` checks at a time (BENCH_SCORE_JOBS, default 2). One retry is kept
for "the server did not start" (a slow start on a busy machine), and the first result is kept beside the
retry. Results that differ between runs are flips; failures that look like the machine, not the build, are
marked infrastructure and never counted as a miss.

Both check formats are read: `{"results": {id: {"ok", "why", "seconds"}}, ...}` (what the scripts print
today) and `{"results": [{"id", "passed", "why", "tag"}]}` (the plan's row format). A row's `tag` is
"shape" or "behaviour"; a check that carries none takes it from product.json `tags`."""
import fcntl, json, os, subprocess, sys, tempfile, time
from pathlib import Path

INFRA = ("the server did not start", "timed out", "timeout", "address already in use",
         "connection refused", "no such file or directory: 'python3'")
RUNS = int(os.environ.get("BENCH_SCORE_RUNS", "3"))
JOBS = int(os.environ.get("BENCH_SCORE_JOBS", "2"))
CHECK_TIMEOUT = 45 * 60


def is_infra(why):
    low = (why or "").lower()
    return any(p in low for p in INFRA)


def normalize(raw, tags=None):
    """{"results": {id: {"ok", "why", "tag"}}} from either check format; {} when nothing readable."""
    tags = tags or {}
    results = {}
    body = raw.get("results") if isinstance(raw, dict) else raw
    if isinstance(body, dict):
        for i, r in body.items():
            results[i] = {"ok": bool(r.get("ok", r.get("passed"))), "why": r.get("why", ""),
                          "seconds": r.get("seconds"), "tag": r.get("tag") or tags.get(i)}
    elif isinstance(body, list):
        for r in body:
            i = r.get("id")
            if i:
                results[i] = {"ok": bool(r.get("passed", r.get("ok"))), "why": r.get("why", ""),
                              "seconds": r.get("seconds"), "tag": r.get("tag") or tags.get(i)}
    out = {"results": results}
    if isinstance(raw, dict):
        for k in ("boxed", "error"):
            if k in raw:
                out[k] = raw[k]
    return out


def run_checks(script, build, extra=(), jobs=JOBS, tags=None):
    """One run of one check script, normalized. A script that prints nothing readable gives an error row."""
    if os.environ.get("BENCH_STUB"):
        import stub_models
        return normalize(stub_models.fake_checks(script, build, extra), tags)
    cmd = [sys.executable, str(script), str(build), "--jobs", str(jobs), *extra]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=CHECK_TIMEOUT)
    except subprocess.TimeoutExpired:
        return {"results": {}, "error": "the checks timed out"}
    try:
        return normalize(json.loads(out.stdout), tags)
    except ValueError:
        return {"results": {}, "error": (out.stdout + out.stderr)[-2000:]}


def one_run(script, build, jobs, tags):
    """One full run plus the one retry for a server that did not start. Returns (final, first, retried ids)."""
    first = run_checks(script, build, (), jobs, tags)
    slow = [i for i, r in first["results"].items() if not r["ok"] and r["why"].startswith("the server did not start")]
    final = {"results": dict(first["results"]), **{k: v for k, v in first.items() if k != "results"}}
    if slow:
        again = run_checks(script, build, ("--only", ",".join(slow)), 2, tags)
        final["results"].update(again["results"])
    return final, first, slow


def aggregate(runs):
    """runs: [{"results": {id: {"ok", "why", "tag"}}}] (final results of each run). Per id: the outcomes,
    whether it matched (a majority of its non-infrastructure runs passed), whether it flipped, and whether
    some run failed for a reason that is the machine's."""
    ids = []
    for r in runs:
        ids += [i for i in r["results"] if i not in ids]
    table = {}
    for i in ids:
        rows = [r["results"][i] for r in runs if i in r["results"]]
        outcomes = ["pass" if x["ok"] else ("infra" if is_infra(x["why"]) else "fail") for x in rows]
        real = [o for o in outcomes if o != "infra"]
        matched = bool(real) and real.count("pass") * 2 > len(real)
        table[i] = {"outcomes": outcomes, "matched": matched, "flip": len(set(real)) > 1,
                    "infra_runs": outcomes.count("infra"), "all_infra": bool(outcomes) and not real,
                    "tag": next((x["tag"] for x in rows if x.get("tag")), None),
                    "why": next((x["why"] for x in rows if not x["ok"]), "")}
    return table


def score_build(build, scripts, runs=None, jobs=None, tags=None, steplog=None, lock_dir=None):
    """scripts: {"domain": path or None, "base": path or None}. One machine-wide lock: scoring starts servers
    and a second scoring at once would only slow both. Returns a dict with, per script, `ids` (aggregate),
    `matched`, `flips`, `infra`, `first` (first-run results), `retries`, and the runs' own wall times and loads."""
    runs, jobs = runs or RUNS, jobs or JOBS
    from common import load_average
    lock_dir = Path(lock_dir) if lock_dir else None
    if lock_dir:
        lock_dir.mkdir(parents=True, exist_ok=True)
    out = {"runs": runs, "jobs": jobs, "scripts": {}, "run_log": []}
    handle = open(lock_dir / ".score-lock", "w") if lock_dir else tempfile.TemporaryFile()
    with handle:
        if lock_dir:
            fcntl.flock(handle, fcntl.LOCK_EX)
        for name, script in scripts.items():
            if not script:
                continue
            finals, firsts, retried = [], [], []
            for n in range(1, runs + 1):
                before, t0 = load_average(), time.time()
                os.environ["BENCH_SCORE_RUN_INDEX"] = str(n)
                final, first, slow = one_run(script, build, jobs, tags)
                finals.append(final)
                firsts.append(first)
                retried.append(slow)
                row = {"script": name, "run": n, "wall_seconds": round(time.time() - t0, 1),
                       "load_before": before, "load_after": load_average(), "retried": slow,
                       "error": final.get("error"), "passed": sum(1 for r in final["results"].values() if r["ok"]),
                       "of": len(final["results"])}
                out["run_log"].append(row)
                if steplog:
                    steplog.write({"step": f"score-{name}-{n}", **row})
            table = aggregate(finals)
            out["scripts"][name] = {
                "ids": table, "matched": sorted(i for i, r in table.items() if r["matched"]),
                "flips": sorted(i for i, r in table.items() if r["flip"]),
                "infra": sorted(i for i, r in table.items() if r["infra_runs"]),
                "first": {i: bool(r["ok"]) for i, r in (firsts[0]["results"].items() if firsts else [])},
                "retries": retried, "errors": [f.get("error") for f in finals if f.get("error")],
                "boxed": next((f.get("boxed") for f in finals if "boxed" in f), None)}
    return out
