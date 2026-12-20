#!/usr/bin/env python3
"""Layers 2 and 3: time a real test suite in the shell being measured.

    python3 suite.py setup CONFIG.json           (once, outside the timed arms: clone, pin, fetch)
    python3 suite.py arm CONFIG.json WORK OUT.json

A config names a repository at a fixed commit, files to drop into it (toolchain pin, lockfile),
an untimed `setup` (fetch dependencies), an untimed `before` run in every arm (clean), and timed
`phases`. `{work}` in `env` is replaced with the arm's own work folder, so each arm builds from
nothing into its own target directory. See tokio.json for the public suite and
private-suite.example.json for bringing your own.

Per phase: wall seconds, CPU seconds of all child processes, the scanner daemons' CPU seconds, and
the exit code. Output goes to OUT's folder as <phase>.log.
"""
import argparse
import json
import os
import resource
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))


def load(path):
    with open(path) as f:
        cfg = json.load(f)
    cfg["dir"] = os.path.expanduser(cfg["dir"])
    return cfg


def scanner_cpu():
    out = subprocess.run(["ps", "-Ao", "time=,comm="], capture_output=True, text=True).stdout
    total = 0.0
    for line in out.splitlines():
        t, c = line.strip().split(None, 1)
        if c.rsplit("/", 1)[-1] in ("XprotectService", "syspolicyd", "trustd"):
            v = 0.0
            for part in t.replace("-", ":").split(":"):
                v = v * 60 + float(part)
            total += v
    return total


def setup(cfg, cfg_path):
    d = cfg["dir"]
    if not os.path.isdir(d):
        subprocess.run(["git", "clone", "-q", cfg["repo"], d], check=True)
    subprocess.run(["git", "-C", d, "fetch", "-q", "--depth", "1", "origin", cfg["commit"]], check=True)
    subprocess.run(["git", "-C", d, "checkout", "-q", "--detach", cfg["commit"]], check=True)
    base = os.path.dirname(os.path.abspath(cfg_path))
    for dst, src in cfg.get("files", {}).items():
        shutil.copy2(os.path.join(base, src), os.path.join(d, dst))
    if cfg.get("setup"):
        subprocess.run(["bash", "-c", cfg["setup"]], cwd=d, check=True)
    print("ready:", subprocess.run(["git", "-C", d, "rev-parse", "HEAD"], capture_output=True,
                                   text=True).stdout.strip())


def arm(cfg, work, out):
    os.makedirs(work, exist_ok=True)
    logdir = os.path.dirname(os.path.abspath(out))
    os.makedirs(logdir, exist_ok=True)
    env = dict(os.environ)
    for k, v in cfg.get("env", {}).items():
        env[k] = v.replace("{work}", work)
    head = subprocess.run(["git", "-C", cfg["dir"], "rev-parse", "HEAD"], capture_output=True,
                          text=True).stdout.strip()
    res = {"suite": cfg["name"], "commit": head, "pinned": head == cfg["commit"],
           "started": time.strftime("%F %T"), "load0": round(os.getloadavg()[0], 2), "phases": []}
    if cfg.get("before"):
        subprocess.run(["bash", "-c", cfg["before"]], cwd=cfg["dir"], env=env,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for ph in cfg["phases"]:
        r0 = resource.getrusage(resource.RUSAGE_CHILDREN)
        s0, a = scanner_cpu(), time.perf_counter()
        with open(f"{logdir}/{ph['name']}.log", "w") as log:
            code = subprocess.run(["bash", "-c", ph["cmd"]], cwd=cfg["dir"], env=env,
                                  stdout=log, stderr=subprocess.STDOUT).returncode
        wall = time.perf_counter() - a
        r1 = resource.getrusage(resource.RUSAGE_CHILDREN)
        row = {"phase": ph["name"], "wall_s": round(wall, 1),
               "cpu_s": round(r1.ru_utime - r0.ru_utime + r1.ru_stime - r0.ru_stime, 1),
               "scanner_cpu_s": round(scanner_cpu() - s0, 1), "exit": code}
        res["phases"].append(row)
        print(json.dumps(row), flush=True)
    res["finished"] = time.strftime("%F %T")
    res["total_wall_s"] = round(sum(p["wall_s"] for p in res["phases"]), 1)
    res["all_passed"] = all(p["exit"] == 0 for p in res["phases"])
    with open(out, "w") as f:
        json.dump(res, f, indent=1)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("setup")
    s.add_argument("config")
    a = sub.add_parser("arm")
    a.add_argument("config")
    a.add_argument("work")
    a.add_argument("out")
    x = ap.parse_args()
    cfg = load(x.config)
    if x.cmd == "setup":
        setup(cfg, x.config)
    else:
        arm(cfg, x.work, x.out)


if __name__ == "__main__":
    sys.exit(main())
