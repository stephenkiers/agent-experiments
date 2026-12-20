#!/usr/bin/env python3
"""Sample machine-wide load while a run goes, so other work on the machine shows up in the result.

    python3 sampler.py run OUT.jsonl [--every 5]     (until killed)
    python3 sampler.py summary OUT.jsonl [--from ISO --to ISO]

Each line: time, load averages, memory pressure (free %), the top five processes by CPU, the
scanner daemons' cumulative CPU seconds, and the gap since the last sample. A gap much longer than
the interval means the machine slept or stalled; the summary flags it. Process names only, no
arguments or paths.
"""
import argparse
import datetime as dt
import json
import os
import re
import statistics
import subprocess
import sys
import time

SCANNERS = ("XprotectService", "syspolicyd", "trustd", "XProtect")


def cpu_seconds(t):
    v = 0.0
    for part in t.replace("-", ":").split(":"):
        v = v * 60 + float(part)
    return v


def sample():
    out = subprocess.run(["ps", "-Ao", "pcpu=,time=,comm="], capture_output=True, text=True).stdout
    procs, scan = [], {}
    for line in out.splitlines():
        parts = line.split(None, 2)
        if len(parts) < 3:
            continue
        pcpu, t, comm = parts
        name = comm.rsplit("/", 1)[-1]
        procs.append((float(pcpu), name))
        if name in SCANNERS:
            scan[name] = round(scan.get(name, 0.0) + cpu_seconds(t), 2)
    procs.sort(reverse=True)
    mp = subprocess.run(["memory_pressure", "-Q"], capture_output=True, text=True).stdout
    m = re.search(r"free percentage:\s*(\d+)%", mp)
    return {"top": [[n, p] for p, n in procs[:5]], "scanner_cpu_s": scan,
            "mem_free_pct": int(m.group(1)) if m else None}


def run(path, every):
    last = time.time()
    with open(path, "a") as f:
        while True:
            now = time.time()
            row = {"t": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                   "gap_s": round(now - last, 1), "load": [round(x, 2) for x in os.getloadavg()]}
            row.update(sample())
            f.write(json.dumps(row) + "\n")
            f.flush()
            last = now
            time.sleep(every)


def summarize(path, start=None, end=None, every=5):
    rows = [json.loads(line) for line in open(path)]
    if start:
        rows = [r for r in rows if r["t"] >= start]
    if end:
        rows = [r for r in rows if r["t"] <= end]
    if not rows:
        return {"samples": 0}
    load1 = [r["load"][0] for r in rows]
    heavy = {}
    for r in rows:
        for name, pcpu in r["top"]:
            if pcpu >= 50:
                heavy[name] = heavy.get(name, 0) + 1
    scan0, scan1 = rows[0]["scanner_cpu_s"], rows[-1]["scanner_cpu_s"]
    return {
        "samples": len(rows), "from": rows[0]["t"], "to": rows[-1]["t"],
        "load1_median": round(statistics.median(load1), 2), "load1_max": max(load1),
        "load1_over_4_pct": round(100 * sum(x > 4 for x in load1) / len(load1), 1),
        "mem_free_pct_min": min((r["mem_free_pct"] for r in rows if r["mem_free_pct"] is not None),
                                default=None),
        "gaps_over_3x": [[r["t"], r["gap_s"]] for r in rows if r["gap_s"] > 3 * every],
        "processes_at_50pct_cpu_or_more": dict(sorted(heavy.items(), key=lambda x: -x[1])[:10]),
        "scanner_cpu_s_delta": {k: round(scan1.get(k, 0) - scan0.get(k, 0), 1) for k in scan1},
    }


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("out")
    r.add_argument("--every", type=float, default=5)
    s = sub.add_parser("summary")
    s.add_argument("out")
    s.add_argument("--from", dest="start")
    s.add_argument("--to", dest="end")
    a = ap.parse_args()
    if a.cmd == "run":
        run(a.out, a.every)
    else:
        json.dump(summarize(a.out, a.start, a.end), sys.stdout, indent=1)
        print()


if __name__ == "__main__":
    main()
