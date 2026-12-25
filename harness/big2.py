#!/usr/bin/env python3
"""BIG2 (queue/tests/130-BIG2.md): build and probe BIG1-2's instrument. Every model call goes through
here (via big1p's Part), so the ledger holds each session's whole limit and refuses to pass the cap.

usage: big2.py env | stop | <part> ...      (parts are added below)

Run with BENCH_EXP=BIG2 BENCH_CAP=250 BENCH_LEDGER=<repo>/private/ch2-spend.jsonl."""
import json, os, shutil, signal, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import big1p as b  # noqa: E402  (pops the BENCH_* variables after common has read them)
import common as c  # noqa: E402
import run_session  # noqa: E402

LAYERS = c.ROOT / "experiments" / "devtools-exemption-speed" / "layers"
FACING = c.ROOT / "agent-facing" / "ch2" / "big2"
HIDDEN = c.ROOT / "hidden" / "ch2" / "big2"
PROMPTS = HERE / "big2_prompts"
MODEL = "claude-sonnet-5-5"       # builders: the full id, never an alias


class Part(b.Part):
    def __init__(self, part, about, manifest):
        self.folder = c.RunFolder(f"big2-{part}", f"# BIG2: {part}\n\n{about}\n\nSpec: `queue/tests/130-BIG2.md`. Harness: `harness/big2.py`.\n",
                                  {"experiment": "BIG2", "part": part, "cap_usd": c.CAP, **manifest})
        self.log = c.StepLog(self.folder.dir)
        self.rows, self.n = [], 0


def prompt_file(name):
    return (PROMPTS / name).read_text()


def env():
    folder = c.RunFolder("big2-environment", "BIG2: machine record and load sampler for the whole test.\n", {"experiment": "BIG2"})
    out = subprocess.run([sys.executable, str(LAYERS / "env.py")], capture_output=True, text=True).stdout
    folder.write("environment.json", out)
    proc = subprocess.Popen([sys.executable, str(LAYERS / "sampler.py"), "run", str(folder.dir / "load.jsonl"), "--every", "10"],
                            start_new_session=True)
    folder.write("sampler.pid", str(proc.pid))
    print(folder.dir, proc.pid)


def stop_sampler():
    for d in sorted((c.ROOT / "runs/ch2").glob("*big2-environment")):
        pid = (d / "sampler.pid").read_text().strip() if (d / "sampler.pid").exists() else None
        if pid:
            try:
                os.killpg(int(pid), signal.SIGTERM)
            except (ProcessLookupError, PermissionError, ValueError):
                pass
            print("stopped sampler", pid)


PARTS = {}


def main():
    cmd = sys.argv[1]
    if cmd == "env":
        return env()
    if cmd == "stop":
        return stop_sampler()
    if c.EXP != "BIG2":
        sys.exit("set BENCH_EXP=BIG2, BENCH_CAP=250 and BENCH_LEDGER")
    try:
        return PARTS[cmd](*sys.argv[2:])
    except c.CapReached as e:
        print(f"stopped at the cap: {e}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
