#!/usr/bin/env python3
"""The test queue: one test runs at a time on this machine, taken in order from queue/tests/.

usage: queue.py list                      every test, in run order, with its state
       queue.py show ID                   print one test's spec (and where its private notes are)
       queue.py check                     every spec has the fields and sections a runner needs
       queue.py next                      the test a claim would take now, without taking it
       queue.py claim [--runner NAME]     take the next ready test; refuses while one is running
       queue.py finish ID --result done|failed|stopped [--spend DOLLARS] [--note TEXT]
       queue.py release ID                put a claimed test back (its runner died)

A test is one file, queue/tests/<order>-<id>.md, written by whoever proposes it and committed like
any other file, so every agent can read every test. The file says what the test is; it never
changes while the test runs. What happened to it (running, done, failed) is kept outside the tree,
in the repository's shared git folder, so every worktree on the machine sees the same state and two
runners cannot take the same test. A claim made before the last restart of the machine, or more
than 24 hours ago, is treated as dead and can be taken again.

See queue/README.md for the spec format and queue/RUNNER.md for what a runner does."""
import argparse, fcntl, json, os, re, subprocess, sys, time
from contextlib import contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
TESTS = HERE / "tests"
FIELDS = ("id", "title", "status", "cap_usd", "private", "models", "added_by")
SECTIONS = ("Question", "Arms", "Baseline", "Measures", "Repeats and money", "Predictions",
            "Stop rules", "Evidence", "Runner notes")
STALE = 24 * 3600


def git_common():
    out = subprocess.run(["git", "-C", str(HERE), "rev-parse", "--path-format=absolute", "--git-common-dir"],
                         capture_output=True, text=True, check=True).stdout.strip()
    return Path(out)


def state_dir():
    d = Path(os.environ.get("BENCH_QUEUE_STATE") or git_common() / "bench-queue")
    d.mkdir(parents=True, exist_ok=True)
    return d


def private_dir():
    """Notes a public spec must not carry (which private repository, its paths) live here."""
    return Path(os.environ.get("BENCH_PRIVATE_DIR") or git_common().parent / "private" / "queue")


def boot_time():
    try:
        out = subprocess.run(["sysctl", "-n", "kern.boottime"], capture_output=True, text=True).stdout
        m = re.search(r"sec = (\d+)", out)
        if m:
            return int(m.group(1))
    except OSError:
        pass
    try:
        for line in Path("/proc/stat").read_text().splitlines():
            if line.startswith("btime "):
                return int(line.split()[1])
    except OSError:
        pass
    return 0


@contextmanager
def locked():
    d = state_dir()
    with open(d / "lock", "w") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        path = d / "state.json"
        state = json.loads(path.read_text()) if path.exists() else {}
        yield state
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(state, indent=1, sort_keys=True))
        tmp.replace(path)


def parse(path):
    text = path.read_text()
    m = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
    if not m:
        return {"file": path, "order": path.name, "body": text, "errors": ["no front matter"]}
    spec = {"file": path, "order": path.name, "body": m.group(2), "errors": []}
    for line in m.group(1).splitlines():
        if ":" in line and not line.startswith("#"):
            k, v = line.split(":", 1)
            spec[k.strip()] = v.strip()
    for f in FIELDS:
        if not spec.get(f):
            spec["errors"].append(f"missing field: {f}")
    for s in SECTIONS:
        if not re.search(rf"^## {re.escape(s)}\b", spec["body"], re.M):
            spec["errors"].append(f"missing section: ## {s}")
    if spec.get("status") not in ("ready", "held", "draft"):
        spec["errors"].append("status must be ready, held or draft")
    if spec.get("status") == "held" and not spec.get("held_for"):
        spec["errors"].append("a held test says what it is held_for")
    try:
        float(spec.get("cap_usd", ""))
    except ValueError:
        spec["errors"].append("cap_usd must be a number")
    if spec.get("id") and not path.name.endswith(f"-{spec['id']}.md"):
        spec["errors"].append("file name must end with -<id>.md")
    return spec


def specs():
    return [parse(p) for p in sorted(TESTS.glob("*.md"))]


def alive(entry):
    return (entry.get("state") == "running" and entry.get("boot") == boot_time()
            and time.time() - entry.get("started", 0) < STALE)


def situation(spec, state):
    """One word for where a test stands."""
    e = state.get(spec.get("id"), {})
    if e.get("state") == "running":
        return "running" if alive(e) else "dead-claim"
    if e.get("state") in ("done", "failed", "stopped"):
        return e["state"]
    if spec["errors"]:
        return "invalid"
    if spec["status"] != "ready":
        return spec["status"]
    waits = [d for d in spec.get("after", "").replace(",", " ").split() if state.get(d, {}).get("state") != "done"]
    return "waiting" if waits else "ready"


def pick(state):
    all_ = specs()
    for s in all_:
        if situation(s, state) == "running":
            return None, f"{s['id']} is running (claimed by {state[s['id']].get('runner', '?')})"
    for s in all_:
        if situation(s, state) in ("ready", "dead-claim"):
            return s, ""
    return None, "nothing is ready"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("list", "check", "next"):
        sub.add_parser(name)
    sub.add_parser("show").add_argument("id")
    sub.add_parser("claim").add_argument("--runner", default=os.environ.get("USER", "runner"))
    f = sub.add_parser("finish")
    f.add_argument("id")
    f.add_argument("--result", required=True, choices=("done", "failed", "stopped"))
    f.add_argument("--spend", type=float)
    f.add_argument("--note", default="")
    sub.add_parser("release").add_argument("id")
    a = ap.parse_args()

    if a.cmd == "check":
        bad = [(s["file"].name, e) for s in specs() for e in s["errors"]]
        ids = [s.get("id") for s in specs()]
        bad += [("queue", f"id used twice: {i}") for i in sorted({i for i in ids if i and ids.count(i) > 1})]
        for name, e in bad:
            print(f"{name}: {e}")
        print("ok" if not bad else f"{len(bad)} problem(s)")
        return 1 if bad else 0

    if a.cmd == "show":
        for s in specs():
            if s.get("id") == a.id:
                print(s["file"].read_text())
                if s.get("private") == "yes":
                    note = private_dir() / f"{a.id}.md"
                    print(f"\n[private notes: {note}{'' if note.exists() else ' (MISSING)'}]")
                return 0
        print(f"no test with id {a.id}", file=sys.stderr)
        return 1

    with locked() as state:
        if a.cmd == "list":
            for s in specs():
                e = state.get(s.get("id"), {})
                extra = s.get("held_for", "") if situation(s, state) == "held" else e.get("note", "")
                spend = f" ${e['spend']:.2f}" if e.get("spend") is not None else ""
                print(f"{situation(s, state):10} {s.get('id', '?'):14} cap ${s.get('cap_usd', '?'):>4}{spend}  "
                      f"{s.get('title', s['file'].name)}{'  [' + extra + ']' if extra else ''}")
            return 0
        if a.cmd == "next":
            s, why = pick(state)
            print(s["id"] if s else why)
            return 0 if s else 2
        if a.cmd == "claim":
            s, why = pick(state)
            if not s:
                print(why, file=sys.stderr)
                return 2
            state[s["id"]] = {"state": "running", "runner": a.runner, "started": time.time(), "boot": boot_time()}
            print(f"{s['id']}\t{s['file']}")
            return 0
        if a.cmd == "finish":
            e = state.get(a.id)
            if not e or e.get("state") != "running":
                print(f"{a.id} is not running", file=sys.stderr)
                return 1
            e.update(state=a.result, finished=time.time(), note=a.note)
            if a.spend is not None:
                e["spend"] = a.spend
            return 0
        if a.cmd == "release":
            if state.get(a.id, {}).get("state") != "running":
                print(f"{a.id} is not running", file=sys.stderr)
                return 1
            del state[a.id]
            return 0


if __name__ == "__main__":
    sys.exit(main())
