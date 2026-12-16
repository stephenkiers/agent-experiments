import json, subprocess, sys, time, pathlib
runs = [json.loads(l) for l in open(pathlib.Path.home()/".claude/flow3/experiments/builder-models/runs.jsonl")]
keys = set(sys.argv[1:])
runs = [r for r in runs if r["ticket"] in keys]
deadline = time.time() + 5*3600
while True:
    panes = set(subprocess.run(["tmux","list-panes","-a","-F","#{pane_id}"],capture_output=True,text=True).stdout.split())
    status = []
    for r in runs:
        rd = pathlib.Path(r["run_dir"]); rep = rd/"out/report.md"
        pane = json.loads((rd/"launch.json").read_text())["pane_id"]
        if rep.exists() and rep.stat().st_size: s = rep.read_text().splitlines()[0][:40]
        elif pane not in panes: s = "PANE GONE, NO REPORT"
        else: s = None
        status.append((r["ticket"], r["model"], s))
    if all(s for *_, s in status) or time.time() > deadline:
        for t, m, s in status: print(f"{t:24} {m:7} {s or 'still running (timeout)'}")
        break
    time.sleep(60)
