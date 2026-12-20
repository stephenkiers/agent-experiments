#!/usr/bin/env python3
"""Run one sandboxed agent session in a build folder, save its record, commit the build.

usage: run_session.py --workdir DIR --out FILE.json --prompt TEXT [--model sonnet]
                      [--resume SESSION_ID] [--budget 3] [--label NAME]
                      [--compact-window TOKENS] [--stream FILE.jsonl]

The session can read and write only inside --workdir, has no web access, and loads none of the
experimenter's own Claude Code settings (see sandbox-settings.json). The build folder is its own
git repository; this script commits whatever the session changed, so every session can be diffed."""
import argparse, json, os, signal, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import envrecord  # noqa: E402
TOOLS = "Read,Edit,Write,Glob,Grep,Bash"
TIMEOUT = 40 * 60  # seconds; a session that runs longer is stopped and recorded as timed out


def git(workdir, *args):
    return subprocess.run(["git", "-C", str(workdir), "-c", "user.name=bench",
                           "-c", "user.email=bench@example.invalid", *args],
                          capture_output=True, text=True)


def events_of(out):
    """The CLI's output as events: one JSON value (--output-format json), else one per line (stream-json)."""
    try:
        return json.loads(out)
    except ValueError:
        pass
    events = []
    for line in out.splitlines():
        try:
            events.append(json.loads(line))
        except ValueError:
            pass
    return [e for e in events if isinstance(e, dict)] or None


def claude(cmd, cwd, compact_window=None, stream=None):
    """Run the CLI; returns (exit code, result event or None, stderr, wall seconds). With `stream`, the
    whole output is also written there, with the home folder's path replaced."""
    start = time.time()
    proc = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            start_new_session=True, env=envrecord.child_env(compact_window))
    try:
        out, err = proc.communicate(timeout=TIMEOUT)
        code = proc.returncode
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        out, err = proc.communicate()
        code, err = -9, (err or "") + "\ntimed out"
    if stream:
        Path(stream).write_text(out.replace(str(Path.home()), "~"))
    events = events_of(out)
    result = None
    if isinstance(events, list):
        result = next((e for e in reversed(events) if e.get("type") == "result"), None)
    elif isinstance(events, dict):
        result = events
    return code, result, err, round(time.time() - start, 1)


EFFORT = {"haiku": "low"}  # what the owner's settings gave each model when this was pinned (2026-12-15)


def effort_for(model):
    """Effort is passed on every call so a change to the owner's own settings cannot move results."""
    return os.environ.get("BENCH_EFFORT") or EFFORT.get(model, "medium")


def run_session(workdir, out, prompt, model="sonnet", resume=None, budget="3", label="session",
                compact_window=None, stream=None):
    workdir = Path(workdir).resolve()
    if not (workdir / ".git").exists():
        git(workdir, "init", "-q", "-b", "main")
    cmd = ["claude", "-p", prompt, "--model", model, "--restricted", "--tools", TOOLS,
           "--settings", str(HERE / "sandbox-settings.json"), "--strict-mcp-config",
           "--disable-slash-commands", "--permission-prompts", "none",
           "--max-budget-usd", str(budget), "--output-format", "stream-json" if stream else "json",
           "--effort", effort_for(model)] + (["--verbose"] if stream else [])
    if resume:
        cmd += ["--resume", resume]
    pin = {"compact_window": compact_window} if compact_window else {}
    code, result, err, wall = claude(cmd, workdir, **pin, **({"stream": stream} if stream else {}))
    environment = envrecord.claude_block(cmd, result, compact_window)
    git(workdir, "add", "-A")
    committed = git(workdir, "commit", "-qm", label).returncode == 0
    stat = git(workdir, "show", "--shortstat", "--format=%H", "HEAD").stdout.strip().splitlines()
    record = {"label": label, "model_requested": model, "resumed": resume, "exit_code": code,
              "wall_seconds": wall, "command": [c if c != prompt else "<prompt>" for c in cmd],
              "prompt": prompt, "build_commit": stat[0] if committed and stat else None,
              "build_change": stat[-1].strip() if committed and len(stat) > 1 else None,
              "environment": environment, "result": result, "stderr_tail": err[-2000:] if code else ""}
    # keep the experimenter's home folder path out of published records
    Path(out).write_text(json.dumps(record, indent=2).replace(str(Path.home()), "~"))
    return record


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--resume")
    ap.add_argument("--budget", default="3")
    ap.add_argument("--label", default="session")
    ap.add_argument("--compact-window", type=int)
    ap.add_argument("--stream", help="ask for stream-json and keep the whole stream in this file")
    a = ap.parse_args()
    rec = run_session(a.workdir, a.out, a.prompt, a.model, a.resume, a.budget, a.label, a.compact_window, a.stream)
    r = rec["result"] or {}
    print(json.dumps({"exit": rec["exit_code"], "wall_seconds": rec["wall_seconds"],
                      "cost_usd": r.get("total_cost_usd"), "turns": r.get("num_turns"),
                      "session_id": r.get("session_id"), "build_change": rec["build_change"]}))
    return rec["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
