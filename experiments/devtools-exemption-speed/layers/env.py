#!/usr/bin/env python3
"""Record the machine and toolchain a run happened on, as JSON.

    python3 env.py > environment.json

Writes no account names, serial numbers or home paths. Every bench experiment records this at the
start of each run (queue/README.md, standing rule 9).
"""
import datetime as dt
import json
import os
import platform
import re
import subprocess


def sh(*cmd):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        return (r.stdout or r.stderr).strip()
    except (OSError, subprocess.TimeoutExpired):
        return None


def first_line(*cmd):
    out = sh(*cmd)
    return out.splitlines()[0] if out else None


def hardware():
    out = sh("system_profiler", "SPHardwareDataType") or ""
    keep = ("Model Name", "Model Identifier", "Chip", "Total Number of Cores", "Memory")
    hw = {}
    for line in out.splitlines():
        k, _, v = line.strip().partition(":")
        if k in keep:
            hw[k] = v.strip()
    return hw


def main():
    load = os.getloadavg()
    xp = sh("xprotect", "version") or ""
    m = re.search(r"Version:\s*(\S+)\s+Installed:\s*(.+)", xp)
    env = {
        "recorded_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "mac": hardware(),
        "cpu_count": os.cpu_count(),
        "macos": {"version": first_line("sw_vers", "-productVersion"),
                  "build": first_line("sw_vers", "-buildVersion"),
                  "kernel": platform.release()},
        "xprotect": {"version": m.group(1) if m else None,
                     "installed": m.group(2).strip() if m else None},
        "sip": first_line("csrutil", "status"),
        "power": (first_line("pmset", "-g", "batt") or "").replace("Now drawing from ", ""),
        "uptime": first_line("uptime"),
        "load_1_5_15": [round(x, 2) for x in load],
        "tools": {
            "rustc": first_line("rustc", "--version"),
            "cargo": first_line("cargo", "--version"),
            "cargo_nextest": first_line("cargo", "nextest", "--version"),
            "clang": first_line("clang", "--version"),
            "python3": first_line("python3", "--version"),
            "node": first_line("node", "--version"),
            "bun": first_line("bun", "--version"),
            "git": first_line("git", "--version"),
            "tmux": first_line("tmux", "-V"),
            "claude_code": first_line("claude", "--version"),
        },
    }
    print(json.dumps(env, indent=1))


if __name__ == "__main__":
    main()
