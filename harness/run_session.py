#!/usr/bin/env python3
"""Run one sandboxed agent session in a build folder, save its record, commit the build.

usage: run_session.py --workdir DIR --out FILE.json --prompt TEXT [--model sonnet]
                      [--resume SESSION_ID] [--budget 3] [--label NAME]

The session can read and write only inside --workdir, has no web access, and loads none of the
experimenter's own Claude Code settings (see sandbox-settings.json). The build folder is its own
git repository; this script commits whatever the session changed, so every session can be diffed."""
import argparse, json, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = "Read,Edit,Write,Glob,Grep,Bash"


def git(workdir, *args):
    return subprocess.run(["git", "-C", str(workdir), "-c", "user.name=bench",
                           "-c", "user.email=bench@example.invalid", *args],
                          capture_output=True, text=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--resume")
    ap.add_argument("--budget", default="3")
    ap.add_argument("--label", default="session")
    a = ap.parse_args()
    workdir = Path(a.workdir).resolve()
    if not (workdir / ".git").exists():
        git(workdir, "init", "-q", "-b", "main")
    cmd = ["claude", "-p", a.prompt, "--model", a.model, "--restricted", "--tools", TOOLS,
           "--settings", str(HERE / "sandbox-settings.json"), "--strict-mcp-config",
           "--disable-slash-commands", "--permission-prompts", "none",
           "--max-budget-usd", a.budget, "--output-format", "json"]
    if a.resume:
        cmd += ["--resume", a.resume]
    start = time.time()
    proc = subprocess.run(cmd, cwd=workdir, capture_output=True, text=True)
    wall = round(time.time() - start, 1)
    try:
        events = json.loads(proc.stdout)
    except ValueError:
        events = None
    result = None
    if isinstance(events, list):
        result = next((e for e in reversed(events) if e.get("type") == "result"), None)
    elif isinstance(events, dict):
        result = events
    git(workdir, "add", "-A")
    committed = git(workdir, "commit", "-qm", a.label).returncode == 0
    stat = git(workdir, "show", "--shortstat", "--format=%H", "HEAD").stdout.strip().splitlines()
    record = {"label": a.label, "model_requested": a.model, "resumed": a.resume, "exit_code": proc.returncode,
              "wall_seconds": wall, "command": [c if c != a.prompt else "<prompt>" for c in cmd],
              "prompt": a.prompt, "build_commit": stat[0] if committed and stat else None,
              "build_change": stat[-1].strip() if committed and len(stat) > 1 else None,
              "result": result, "stderr_tail": proc.stderr[-2000:] if proc.returncode else ""}
    text = json.dumps(record, indent=2)
    # keep the experimenter's home folder path out of published records
    text = text.replace(str(Path.home()), "~")
    Path(a.out).write_text(text)
    r = result or {}
    print(json.dumps({"exit": proc.returncode, "wall_seconds": wall, "cost_usd": r.get("total_cost_usd"),
                      "turns": r.get("num_turns"), "session_id": r.get("session_id"),
                      "build_change": record["build_change"]}))
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
