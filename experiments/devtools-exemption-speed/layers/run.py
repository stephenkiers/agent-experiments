#!/usr/bin/env python3
"""Run the layers on both arms, alternating, with the environment and a load sampler recorded.

    python3 run.py launch PLAN [--note TEXT]    start `main` as a launchd job (not exempt) and return
    python3 run.py main PLAN RUNDIR             what the launchd job runs

Arms. `exempt` is a tmux server started from a terminal app that is listed under Privacy &
Security, Developer Tools (`tmux -L xptest`, with a session named `keep`; start it yourself before
the run). `control` is a tmux server that this script starts from launchd (`tmux -L xpoff`), so
nothing it runs is exempt. Both arms get the same command, environment, file-descriptor limit and
working folders; only the exemption differs. Every arm first times 15 new scripts, so a wrong arm
shows up (over 40 ms means scanned).

Before each round (one arm of each), the run waits up to 20 minutes for the 1-minute load average
to drop under 3.0, then goes ahead and flags the round if it did not. Arm order alternates by round.

PLAN is a JSON file: {"steps": [{"layer": "probe"|"suite", "rounds": N, "args": [...]}]}.
Results go to RUNDIR: environment.json, samples.jsonl (sampler), one folder per arm and round,
and summary.json.
"""
import datetime as dt
import json
import os
import plistlib
import shlex
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.expanduser(os.environ.get("XP_WORK", "~/planning-bench-work/xprotect.noindex"))
LABEL = "local.xprotect-layers"
SOCKETS = {"exempt": "xptest", "control": "xpoff"}
QUIET_LOAD, QUIET_WAIT, ARM_TIMEOUT = 3.0, 20 * 60, 60 * 60


def log(msg):
    print(f"{dt.datetime.now():%m-%d %H:%M:%S} {msg}", flush=True)


def tmux(sock, *args):
    return subprocess.run(["tmux", "-L", sock, *args], capture_output=True, text=True, timeout=60)


def launch(plan, note):
    stamp = dt.datetime.now().strftime("%Y-%m-%d-%H%M%S")
    rundir = f"{HERE}/runs/{stamp}"
    os.makedirs(rundir)
    with open(f"{rundir}/note.txt", "w") as f:
        f.write((note or "") + "\n")
    env = {k: os.environ[k] for k in ("HOME", "USER", "PATH") if k in os.environ}
    env.update(LANG="en_US.UTF-8", TERM="xterm-256color")
    plist = f"{WORK}/{LABEL}.plist"
    with open(plist, "wb") as f:
        plistlib.dump({"Label": LABEL, "EnvironmentVariables": env, "RunAtLoad": True,
                       "ProcessType": "Interactive",
                       "ProgramArguments": ["/usr/bin/caffeinate", "-dimsu", shutil.which("python3"),
                                            "-u", f"{HERE}/run.py", "main", os.path.abspath(plan), rundir],
                       "StandardOutPath": f"{rundir}/run.log", "StandardErrorPath": f"{rundir}/run.log"}, f)
    domain = f"gui/{os.getuid()}"
    subprocess.run(["launchctl", "bootout", f"{domain}/{LABEL}"], capture_output=True)
    subprocess.run(["launchctl", "bootstrap", domain, plist], check=True)
    print(rundir)


def wait_quiet(limit=QUIET_WAIT):
    a = time.time()
    while os.getloadavg()[0] >= QUIET_LOAD and time.time() - a < limit:
        time.sleep(15)
    return {"waited_s": round(time.time() - a), "load1": round(os.getloadavg()[0], 2),
            "quiet": os.getloadavg()[0] < QUIET_LOAD}


def run_arm(arm, cmd, out):
    """Run cmd in the arm's tmux server; return when it finishes."""
    os.makedirs(out, exist_ok=True)
    sock = SOCKETS[arm]
    path = os.environ["PATH"]
    tmpdir = "/private/tmp"
    check = (f"python3 {shlex.quote(HERE + '/probe.py')} check {shlex.quote(WORK + '/check-' + arm)} "
             f"{shlex.quote(out + '/check.json')}")
    inner = (f"ulimit -n 10240; cd {shlex.quote(WORK)}; {check}; {cmd} > {shlex.quote(out + '/arm.log')} 2>&1; "
             f"echo $? > {shlex.quote(out + '/exit')}")
    sh = (f"env -i HOME={shlex.quote(os.environ['HOME'])} PATH={shlex.quote(path)} LANG=en_US.UTF-8 "
          f"TERM=xterm-256color TMPDIR={tmpdir} bash -c {shlex.quote(inner)}")
    tmux(sock, "kill-session", "-t", "=job")
    r = tmux(sock, "new-session", "-d", "-s", "job", sh)
    if r.returncode:
        raise SystemExit(f"tmux {sock}: {r.stderr}")
    a = time.time()
    while not os.path.exists(out + "/exit"):
        if time.time() - a > ARM_TIMEOUT:
            tmux(sock, "kill-session", "-t", "=job")
            return {"timeout": True}
        time.sleep(2)
    tmux(sock, "kill-session", "-t", "=job")
    with open(out + "/check.json") as f:
        chk = json.load(f)
    ms = chk["check_script_median_ms"]
    return {"exit": int(open(out + "/exit").read().strip() or -1), "check_script_median_ms": ms,
            "arm_valid": (ms < 40) if arm == "exempt" else (ms > 40)}


def main(plan_path, rundir):
    with open(plan_path) as f:
        plan = json.load(f)
    shutil.copy2(plan_path, f"{rundir}/plan.json")
    with open(f"{rundir}/environment.json", "w") as f:
        subprocess.run([sys.executable, f"{HERE}/env.py"], stdout=f, check=True)
    sampler = subprocess.Popen([sys.executable, f"{HERE}/sampler.py", "run", f"{rundir}/samples.jsonl"])
    started_xpoff = False
    summary = {"plan": plan, "arms": []}
    try:
        if tmux("xptest", "has-session", "-t", "=keep").returncode:
            raise SystemExit("no exempt server: tmux -L xptest has no 'keep' session")
        if not tmux("xpoff", "has-session", "-t", "=keep").returncode:
            raise SystemExit("an xpoff server is already running; it may be exempt. Stop it first.")
        if tmux("xpoff", "new-session", "-d", "-s", "keep").returncode:
            raise SystemExit("could not start the control tmux server")
        started_xpoff = True
        for si, step in enumerate(plan["steps"]):
            for r in range(step["rounds"]):
                order = ("control", "exempt") if r % 2 == 0 else ("exempt", "control")
                for i, arm in enumerate(order):
                    quiet = wait_quiet(plan.get("quiet_wait_s", QUIET_WAIT) if i == 0 else 120)
                    out = f"{rundir}/{si}-{step['name']}/r{r + 1}-{arm}"
                    if step["layer"] == "probe":
                        cmd = (f"python3 {shlex.quote(HERE + '/probe.py')} arm {shlex.quote(WORK + '/templates')} "
                               f"{shlex.quote(WORK + '/w-' + arm)} {shlex.quote(out + '/result.json')} "
                               + " ".join(step.get("args", [])))
                    else:
                        cmd = (f"python3 {shlex.quote(HERE + '/suite.py')} arm {shlex.quote(HERE + '/' + step['config'])} "
                               f"{shlex.quote(WORK + '/w-' + arm)} {shlex.quote(out + '/result.json')}")
                    log(f"{step['name']} round {r + 1} {arm}: {quiet}")
                    t0 = dt.datetime.now().astimezone().isoformat(timespec="seconds")
                    row = run_arm(arm, cmd, out)
                    t1 = dt.datetime.now().astimezone().isoformat(timespec="seconds")
                    row.update(step=step["name"], round=r + 1, arm=arm, before=quiet, start=t0, end=t1)
                    log(json.dumps(row))
                    summary["arms"].append(row)
                    with open(f"{rundir}/summary.json", "w") as f:
                        json.dump(summary, f, indent=1)
    finally:
        sampler.terminate()
        if started_xpoff:
            tmux("xpoff", "kill-server")
        summary["finished"] = dt.datetime.now().astimezone().isoformat(timespec="seconds")
        with open(f"{rundir}/summary.json", "w") as f:
            json.dump(summary, f, indent=1)
        log("done")


if __name__ == "__main__":
    if sys.argv[1] == "launch":
        launch(sys.argv[2], " ".join(sys.argv[4:]) if len(sys.argv) > 3 and sys.argv[3] == "--note" else "")
    elif sys.argv[1] == "main":
        main(sys.argv[2], sys.argv[3])
    else:
        sys.exit(__doc__)
