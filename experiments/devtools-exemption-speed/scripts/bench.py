#!/usr/bin/env python3
"""Does the macOS Developer Tools exemption speed up `just check`?

  bench.py run [--pairs N] [--start HH:MM] [--stop HH:MM]
  bench.py arm exempt|control OUTDIR      (used by `run`)
  bench.py summary RUNDIR

`run` must be a process that is NOT exempt (launch.py starts it through launchd). It runs the control arm
itself and starts the exempt arm in a new window of the exempt server
(`tmux -L xptest`). Each arm probes first, so a wrong shell is detected.

WARNING: each arm runs `git clean -qfdX` on this worktree (deletes all ignored
files). It refuses to run anywhere but the `bench-worktree` worktree.
"""
import argparse, datetime as dt, json, os, re, shlex, shutil, signal, statistics
import subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(os.path.dirname(HERE), "worktrees", "bench-worktree")
EXEMPT_SOCKET = "xptest"
ARM_TIMEOUT = 40 * 60
STAGES = (("install", "bun install --frozen-lockfile"),
          ("setup", "bash scripts/setup.sh"),
          ("check", "just check"))


def log(msg):
    print(f"{dt.datetime.now():%m-%d %H:%M:%S} {msg}", flush=True)


def probe():
    """Median ms to run a newly written script."""
    d = tempfile.mkdtemp(dir="/private/tmp")
    times = []
    for i in range(15):
        p = f"{d}/{i}"
        with open(p, "w") as f:
            f.write(f"#!/bin/sh\n# {time.time_ns()}\n")
        os.chmod(p, 0o755)
        a = time.perf_counter()
        subprocess.run([p])
        times.append((time.perf_counter() - a) * 1000)
    shutil.rmtree(d)
    return round(statistics.median(times), 1)


def valid(arm, ms):
    return ms < 40 if arm == "exempt" else ms > 40


def scan_cpu():
    """CPU seconds used so far by the macOS scanning daemons (whole machine)."""
    total = 0.0
    out = subprocess.run(["ps", "-Ao", "time=,comm="], capture_output=True, text=True).stdout
    for line in out.splitlines():
        t, c = line.strip().split(None, 1)
        if c.rsplit("/", 1)[-1] in ("XprotectService", "syspolicyd", "trustd"):
            v = 0.0
            for part in t.split(":"):
                v = v * 60 + float(part)
            total += v
    return total


def run_arm(arm, out):
    if os.path.basename(ROOT) != "bench-worktree":
        sys.exit(f"refusing to git clean {ROOT}")
    os.makedirs(out, exist_ok=True)
    subprocess.run(["git", "clean", "-qfdX"], cwd=ROOT, check=True)
    row = dict(arm=arm, started=f"{dt.datetime.now():%F %T}", probe_ms=probe(),
               load0=round(os.getloadavg()[0], 1), stages={})
    row["valid"] = valid(arm, row["probe_ms"])

    def save():
        with open(f"{out}/result.json", "w") as f:
            json.dump(row, f)

    save()
    for name, cmd in STAGES:
        c0, t0, a = scan_cpu(), os.times(), time.time()
        with open(f"{out}/{name}.log", "w") as f:
            rc = subprocess.run(cmd.split(), cwd=ROOT, stdout=f, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL).returncode
        t1 = os.times()
        row["stages"][name] = dict(
            rc=rc, wall=round(time.time() - a, 1),
            cpu=round(t1.children_user + t1.children_system - t0.children_user - t0.children_system),
            scan_cpu=round(scan_cpu() - c0, 1))
        row["load1"] = round(os.getloadavg()[0], 1)
        save()
        log(f"{arm} {name} {row['stages'][name]}")
        if rc:
            break


def launch(arm, out):
    """Run one arm, in the exempt tmux server when arm == 'exempt'. Returns the result row."""
    os.makedirs(out, exist_ok=True)
    cmd = [sys.executable, os.path.abspath(__file__), "arm", arm, out]
    if arm == "exempt":
        env = {k: os.environ[k] for k in ("HOME", "USER", "PATH", "TERM", "LANG", "SSH_AUTH_SOCK")
               if k in os.environ}
        inner = " ".join(["env", "-i", *(shlex.quote(f"{k}={v}") for k, v in env.items()),
                          *map(shlex.quote, cmd)])
        sh = (f"ulimit -n 1048576 && {inner} > {shlex.quote(out + '/arm.log')} 2>&1; "
              f"touch {shlex.quote(out + '/done')}")
        subprocess.run(["tmux", "-L", EXEMPT_SOCKET, "new-session", "-d", "-s", "bench",
                        "bash -c " + shlex.quote(sh)], timeout=60, check=True)
        deadline = time.time() + ARM_TIMEOUT
        while not os.path.exists(out + "/done"):
            if subprocess.run(["tmux", "-L", EXEMPT_SOCKET, "has-session", "-t", "=bench"],
                              capture_output=True).returncode and not os.path.exists(out + "/done"):
                log("exempt session disappeared")
                break
            if time.time() > deadline:
                subprocess.run(["tmux", "-L", EXEMPT_SOCKET, "kill-session", "-t", "bench"], timeout=60)
                log("exempt arm timed out")
                break
            time.sleep(10)
    else:
        with open(f"{out}/arm.log", "w") as f:
            p = subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT, start_new_session=True)
            try:
                p.wait(ARM_TIMEOUT)
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGTERM)
                log("control arm timed out")
    try:
        with open(f"{out}/result.json") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def good(row):
    return bool(row and row["valid"] and row["stages"].get("check", {}).get("rc") == 0)


def step_times(path):
    try:
        with open(path, errors="replace") as f:
            return {m[1]: int(m[2]) for m in re.finditer(r"^--- ([\w-]+): (\d+)s", f.read(), re.M)}
    except OSError:
        return {}


def summary(rundir):
    pairs = {}
    for name in sorted(os.listdir(rundir)):
        m = re.match(r"pair(\d+)-(exempt|control)$", name)
        if not m:
            continue
        try:
            with open(f"{rundir}/{name}/result.json") as f:
                row = json.load(f)
        except (OSError, ValueError):
            continue
        row["steps"] = step_times(f"{rundir}/{name}/check.log")
        pairs.setdefault(int(m[1]), {})[m[2]] = row
    full = [p for p in pairs.values() if good(p.get("control")) and good(p.get("exempt"))]
    lines = ["# XProtect overnight benchmark", "",
             f"Complete valid pairs: {len(full)} of {len(pairs)} started. Seconds; medians over valid pairs.", ""]
    if full:
        metrics = [("check total", lambda r: r["stages"]["check"]["wall"]),
                   ("setup", lambda r: r["stages"]["setup"]["wall"])]
        for k in sorted(full[0]["control"]["steps"]):
            if all(k in p[a]["steps"] for p in full for a in ("control", "exempt")) \
                    and max(p["control"]["steps"][k] for p in full) >= 10:
                metrics.append((k, lambda r, k=k: r["steps"][k]))
        metrics.append(("scan CPU in check", lambda r: r["stages"]["check"]["scan_cpu"]))
        lines += ["| Metric | Off | On | Median per-pair change | Pairs faster with it on |", "|---|---|---|---|---|"]
        for label, get in metrics:
            off = [get(p["control"]) for p in full]
            on = [get(p["exempt"]) for p in full]
            change = statistics.median([(b - a) / a * 100 if a else 0 for a, b in zip(off, on)])
            lines.append(f"| {label} | {statistics.median(off):.0f} | {statistics.median(on):.0f} | "
                         f"{change:+.1f}% | {sum(b < a for a, b in zip(off, on))}/{len(full)} |")
    lines += ["", "| Arm | Probe ms | Valid | Load start/end | Check | rc |", "|---|---|---|---|---|---|"]
    for i, p in sorted(pairs.items()):
        for a, r in p.items():
            c = r["stages"].get("check", {})
            lines.append(f"| {i} {a} | {r['probe_ms']} | {r['valid']} | {r['load0']}/{r.get('load1')} | "
                         f"{c.get('wall')} | {c.get('rc')} |")
    with open(f"{rundir}/summary.md", "w") as f:
        f.write("\n".join(lines) + "\n")


def at(hhmm):
    """Next occurrence of HH:MM."""
    now = dt.datetime.now()
    t = now.replace(hour=int(hhmm[:2]), minute=int(hhmm[3:]), second=0, microsecond=0)
    return t if t > now else t + dt.timedelta(days=1)


def run(args):
    start = at(args.start) if args.start else dt.datetime.now()
    stop = None
    if args.stop:
        stop = at(args.stop)
        if stop <= start:
            stop += dt.timedelta(days=1)
    rundir = f"{HERE}/results/{start:%Y-%m-%d-%H%M}"
    os.makedirs(rundir, exist_ok=True)
    log(f"waiting until {start}; stop starting pairs at {stop}; results in {rundir}")
    while dt.datetime.now() < start:
        time.sleep(30)
    bad = 0
    for i in range(1, args.pairs + 1):
        if stop and dt.datetime.now() >= stop:
            log("stop time reached")
            break
        deadline = time.time() + args.quiet_wait
        while os.getloadavg()[0] > 6 and time.time() < deadline:
            time.sleep(30)
        order = ("exempt", "control") if i % 2 else ("control", "exempt")
        for arm in order:
            log(f"pair {i} {arm}, load {os.getloadavg()[0]:.1f}")
            try:
                row = launch(arm, f"{rundir}/pair{i:02d}-{arm}")
            except (OSError, subprocess.SubprocessError) as e:
                log(f"could not launch: {e}")
                row = None
            summary(rundir)
            bad = 0 if good(row) else bad + 1
            if bad >= 6:
                log("six bad arms in a row; giving up")
                return
    log("finished")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--pairs", type=int, default=10)
    r.add_argument("--start")
    r.add_argument("--stop")
    r.add_argument("--quiet-wait", type=int, default=900)
    a = sub.add_parser("arm")
    a.add_argument("arm", choices=["exempt", "control"])
    a.add_argument("out")
    s = sub.add_parser("summary")
    s.add_argument("rundir")
    args = ap.parse_args()
    if args.cmd == "run":
        run(args)
    elif args.cmd == "arm":
        run_arm(args.arm, os.path.abspath(args.out))
    else:
        summary(os.path.abspath(args.rundir))


if __name__ == "__main__":
    main()
