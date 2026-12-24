#!/usr/bin/env python3
"""SL1: Spotlight indexing of the work folder, indexed against `.noindex`, scanning left on.

    python3 sl1.py launch PLAN [--note TEXT]
    python3 sl1.py main PLAN RUNDIR

A variant of run.py. Both arms run in the same `xpoff` tmux server (started from launchd, so
scanning is ON, no exemption). Only the folder the suite writes into differs, and it is passed per
arm. Arm check: both must come out over 40 ms. Between arms the run waits for load under 3.0
(up to `quiet_wait_s`) and at least `min_gap_s`, so one arm's Spotlight backlog is not timed in the
next. After each arm it counts the files Spotlight holds for the folder (right away, and again
after the gap) and records the CPU of mds, mds_stores, mdworker and fseventsd during the arm.
"""
import datetime as dt
import json
import os
import plistlib
import shlex
import shutil
import subprocess
import sys
import threading
import time

import run as R

HERE = R.HERE
BASE = os.path.expanduser("~/planning-bench-work/spotlight")
FOLDERS = {"indexed": f"{BASE}/indexed", "noindex": f"{BASE}/work.noindex"}
LABEL = "local.sl1-layers"
WATCH = ("mds", "mds_stores", "mdworker", "mdworker_shared", "fseventsd")


def ctime(t):
    v = 0.0
    for part in t.replace("-", ":").split(":"):
        v = v * 60 + float(part)
    return v


class Watch(threading.Thread):
    """Poll ps every 2 s; per pid keep the highest cumulative CPU seen. Short-lived mdworkers that
    start and exit between polls are missed (a limit, recorded in the results)."""
    def __init__(self):
        super().__init__(daemon=True)
        self.stop = False
        self.pids = {}

    def run(self):
        while not self.stop:
            out = subprocess.run(["ps", "-Ao", "pid=,time=,comm="], capture_output=True, text=True).stdout
            for line in out.splitlines():
                p = line.split(None, 2)
                if len(p) == 3:
                    n = p[2].rsplit("/", 1)[-1]
                    if n in WATCH or n.startswith("mdworker"):
                        k = (p[0], n)
                        v = ctime(p[1])
                        first = self.pids.get(k, (v, v))[0]
                        self.pids[k] = (first, v)
            time.sleep(2)

    def totals(self):
        t = {}
        for (pid, n), (a, b) in self.pids.items():
            n = "mdworker" if n.startswith("mdworker") else n
            t[n] = round(t.get(n, 0.0) + (b - a), 1)
        return t


def indexed_files(folder):
    r = subprocess.run(["mdfind", "-onlyin", folder, "kMDItemFSContentChangeDate >= $time.today"],
                       capture_output=True, text=True, timeout=300)
    return len([x for x in r.stdout.splitlines() if x])


def run_arm(arm, work, out):
    """Same as run.run_arm but in the xpoff server, with the work folder given."""
    os.makedirs(out, exist_ok=True)
    cmd = (f"python3 {shlex.quote(HERE + '/suite.py')} arm {shlex.quote(HERE + '/tokio.json')} "
           f"{shlex.quote(work)} {shlex.quote(out + '/result.json')}")
    check = (f"python3 {shlex.quote(HERE + '/probe.py')} check {shlex.quote(work + '/check')} "
             f"{shlex.quote(out + '/check.json')}")
    inner = (f"ulimit -n 10240; cd {shlex.quote(work)}; {check}; {cmd} > {shlex.quote(out + '/arm.log')} 2>&1; "
             f"echo $? > {shlex.quote(out + '/exit')}")
    sh = (f"env -i HOME={shlex.quote(os.environ['HOME'])} PATH={shlex.quote(os.environ['PATH'])} LANG=en_US.UTF-8 "
          f"TERM=xterm-256color TMPDIR=/private/tmp bash -c {shlex.quote(inner)}")
    R.tmux("xpoff", "kill-session", "-t", "=job")
    r = R.tmux("xpoff", "new-session", "-d", "-s", "job", sh)
    if r.returncode:
        raise SystemExit(f"tmux xpoff: {r.stderr}")
    a = time.time()
    while not os.path.exists(out + "/exit"):
        if time.time() - a > R.ARM_TIMEOUT:
            R.tmux("xpoff", "kill-session", "-t", "=job")
            return {"timeout": True}
        time.sleep(2)
    R.tmux("xpoff", "kill-session", "-t", "=job")
    ms = json.load(open(out + "/check.json"))["check_script_median_ms"]
    return {"exit": int(open(out + "/exit").read().strip() or -1), "check_script_median_ms": ms,
            "arm_valid": ms > 40}


def main(plan_path, rundir):
    plan = json.load(open(plan_path))
    shutil.copy2(plan_path, f"{rundir}/plan.json")
    with open(f"{rundir}/environment.json", "w") as f:
        subprocess.run([sys.executable, f"{HERE}/env.py"], stdout=f, check=True)
    sampler = subprocess.Popen([sys.executable, f"{HERE}/sampler.py", "run", f"{rundir}/samples.jsonl"])
    started = False
    summary = {"plan": plan, "arms": []}
    stop = None
    try:
        if not R.tmux("xpoff", "has-session", "-t", "=keep").returncode:
            raise SystemExit("an xpoff server is already running; stop it first")
        if R.tmux("xpoff", "new-session", "-d", "-s", "keep").returncode:
            raise SystemExit("could not start xpoff")
        started = True
        bad_waits = 0
        for r in range(plan["rounds"]):
            order = ("indexed", "noindex") if r % 2 == 0 else ("noindex", "indexed")
            for arm in order:
                w = R.wait_quiet(plan.get("quiet_wait_s", 900))
                bad_waits = 0 if w["quiet"] else bad_waits + 1
                if bad_waits >= 2:
                    stop = "1-minute load not under 3 for two waits in a row; stop rule"
                    raise SystemExit(stop)
                work, out = FOLDERS[arm], f"{rundir}/r{r + 1}-{arm}"
                R.log(f"round {r + 1} {arm}: {w}")
                watch = Watch()
                watch.start()
                t0 = dt.datetime.now().astimezone().isoformat(timespec="seconds")
                row = run_arm(arm, work, out)
                t1 = dt.datetime.now().astimezone().isoformat(timespec="seconds")
                watch.stop = True
                row.update(round=r + 1, arm=arm, work=work.replace(os.path.expanduser("~"), "~"), before=w,
                           start=t0, end=t1, spotlight_cpu_s=watch.totals(),
                           files_indexed_right_after=indexed_files(work))
                R.log(json.dumps(row))
                summary["arms"].append(row)
                json.dump(summary, open(f"{rundir}/summary.json", "w"), indent=1)
                if row.get("timeout") or row["exit"] != 0:
                    stop = f"arm {arm} round {r + 1} failed (exit/timeout); stop rule"
                    raise SystemExit(stop)
                # gap: let Spotlight's backlog drain before the next arm
                time.sleep(plan.get("min_gap_s", 300))
                row["files_indexed_after_gap"] = indexed_files(work)
                row["gap_s"] = plan.get("min_gap_s", 300)
                json.dump(summary, open(f"{rundir}/summary.json", "w"), indent=1)
                if arm == "indexed" and r == 0 and row["files_indexed_after_gap"] == 0 \
                        and row["files_indexed_right_after"] == 0:
                    stop = "indexed folder shows 0 indexed files after its first arm; stop rule"
                    raise SystemExit(stop)
    finally:
        sampler.terminate()
        if started:
            R.tmux("xpoff", "kill-server")
        summary["finished"] = dt.datetime.now().astimezone().isoformat(timespec="seconds")
        summary["stopped_by_rule"] = stop
        json.dump(summary, open(f"{rundir}/summary.json", "w"), indent=1)
        R.log("done")


def launch(plan, note):
    stamp = dt.datetime.now().strftime("%Y-%m-%d-%H%M%S")
    rundir = f"{HERE}/runs/{stamp}-sl1"
    os.makedirs(rundir)
    open(f"{rundir}/note.txt", "w").write((note or "") + "\n")
    env = {k: os.environ[k] for k in ("HOME", "USER", "PATH") if k in os.environ}
    env.update(LANG="en_US.UTF-8", TERM="xterm-256color")
    plist = f"{R.WORK}/{LABEL}.plist"
    with open(plist, "wb") as f:
        plistlib.dump({"Label": LABEL, "EnvironmentVariables": env, "RunAtLoad": True,
                       "ProcessType": "Interactive",
                       "ProgramArguments": ["/usr/bin/caffeinate", "-dimsu", shutil.which("python3"), "-u",
                                            f"{HERE}/sl1.py", "main", os.path.abspath(plan), rundir],
                       "StandardOutPath": f"{rundir}/run.log", "StandardErrorPath": f"{rundir}/run.log"}, f)
    domain = f"gui/{os.getuid()}"
    subprocess.run(["launchctl", "bootout", f"{domain}/{LABEL}"], capture_output=True)
    subprocess.run(["launchctl", "bootstrap", domain, plist], check=True)
    print(rundir)


if __name__ == "__main__":
    if sys.argv[1] == "launch":
        launch(sys.argv[2], " ".join(sys.argv[4:]) if len(sys.argv) > 3 and sys.argv[3] == "--note" else "")
    elif sys.argv[1] == "main":
        main(sys.argv[2], sys.argv[3])
    else:
        sys.exit(__doc__)
