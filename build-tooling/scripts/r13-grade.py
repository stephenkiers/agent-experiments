"""R13 per ticket: cost, hollow, blind 5-arm packet, one headless Opus grader call."""
import json, os, re, subprocess, sys
from pathlib import Path
HERE = Path(__file__).parent
os.environ["GRADE_TAG"] = "r13"
os.environ["GRADE_ARMS"] = "opus,sonnet,sonnet-rerun,opus-map,opus-review"
sys.path.insert(0, str(HERE)); import grade
REPO = Path.home() / "Repositories/claude-helpers/worktrees/xbed-1-seam"
TOOLS = "Read Grep Glob Bash(git diff:*) Bash(git log:*) Bash(git show:*)"
for t in sys.argv[1:]:
    out = HERE / "results" / f"r13-{t}.json"
    if out.exists(): print("skip", t); continue
    cost = grade.cost(t)
    r12 = json.loads((HERE / "results" / f"{t}.cost.json").read_text())
    r12s = next(c for c in (r12 if isinstance(r12, list) else r12["arms"]) if c["model"] == "sonnet")["usd"]
    for c in cost:
        if c["model"] == "opus-review":
            c["usd_own"] = c["usd"]; c["usd"] = round(c["usd"] + r12s, 2)  # includes the parent Sonnet build
    hollow = grade.hollow(t)
    pdir = grade.packet(t)
    key = json.loads((HERE / "keys" / f"r13-{t}.json").read_text())
    inv = {v: k for k, v in key.items()}
    facts = "\n".join(f"{inv[h['model']]}: {h['shortstat']}; new test suites run against the base code: "
                      + (", ".join(f"{s} {v}" for s, v in h["suites"].items()) or "none") for h in hollow)
    prompt = (HERE / "grader-prompt-r13.md").read_text().replace("{PACKET}", str(pdir)).replace("{REPO}", str(REPO)).replace("{FACTS}", facts)
    r = subprocess.run(["claude", "-p", "--model", "opus", "--add-dir", str(pdir), "--allowedTools", TOOLS],
                       input=prompt, cwd=REPO, capture_output=True, text=True, timeout=5400)
    raw = r.stdout
    m = re.search(r"\{.*\}", raw, re.S)
    try: g = json.loads(m.group(0)) if m else None
    except ValueError: g = None
    (HERE / "results" / f"r13-{t}.raw.txt").write_text(raw + "\n--stderr--\n" + r.stderr)
    if g is None: print("grader output unparsed", t); continue
    out.write_text(json.dumps({"key": key, "cost": cost, "hollow": hollow, "grade": g}, indent=1))
    print("graded", t, "winner", g.get("winner"), "->", [key.get(x) for x in re.findall(r"[A-E]", str(g.get("winner")))])
