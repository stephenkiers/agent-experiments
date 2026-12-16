#!/usr/bin/env python3
"""Grading helpers for the R12 builder-model experiment.

  grade.py cost   <ticket>     per-arm token use and USD (transcripts of the arm's worktree)
  grade.py hollow <ticket>     test files from the arm run against the base code: a suite that
                               passes there does not test the new behaviour
  grade.py packet <ticket>     blind packet: plan + shuffled A/B/C diffs; key.json kept apart
  grade.py check  <ticket>     re-run the minimum check in each arm worktree

Prices: platform.claude.com/docs/en/about-claude/pricing, read 2026-12-15.
"""
from __future__ import annotations

import json
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNS = HERE / "runs.jsonl"
MAIN = Path.home() / ("Repositories/claude-helpers/worktrees/main")

# $/MTok: input, 5m write, 1h write, cache read, output
PRICES = {
    "claude-opus-5-5": (4.0, 5.0, 8.0, 0.20, 20.0),
    "claude-sonnet-5-5": (2.0, 2.5, 4.0, 0.10, 10.0),
    "claude-haiku-5-5": (0.10, 0.125, 0.20, 0.01, 0.50),
    "claude-haiku-5-5@long": (0.50, 0.625, 1.0, 0.05, 2.50),
}


def arms(ticket: str) -> list[dict]:
    rows = [json.loads(x) for x in RUNS.read_text().splitlines() if x.strip()]
    rows = [r for r in rows if r["ticket"] == ticket]
    latest: dict[str, dict] = {}
    for r in rows:
        latest[r["model"]] = r
    # GRADE_ARMS picks the arms (in this order); default is the R12 trio, so R13 rows never leak in.
    only = __import__("os").environ.get("GRADE_ARMS", "opus,sonnet,haiku").split(",")
    return [latest[m] for m in only if m in latest]


def transcript_dir(worktree: str) -> Path:
    return Path.home() / ".claude" / "projects" / worktree.replace("/", "-").replace(".", "-")


def cost(ticket: str) -> list[dict]:
    out = []
    for a in arms(ticket):
        seen: set = set()
        tot = {"msgs": 0, "input": 0, "w5m": 0, "w1h": 0, "read": 0, "output": 0, "usd": 0.0}
        models: dict[str, int] = {}
        for f in sorted(transcript_dir(a["worktree"]).rglob("*.jsonl")):
            for line in f.read_text(errors="replace").splitlines():
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                m = d.get("message") if isinstance(d, dict) else None
                if not isinstance(m, dict) or "usage" not in m or d.get("type") != "assistant":
                    continue
                key = (m.get("id"), d.get("requestId"))
                if key in seen:
                    continue
                seen.add(key)
                u = m["usage"]
                model = m.get("model", "?")
                if model == "<synthetic>":
                    continue
                cc = u.get("cache_creation") or {}
                w5 = cc.get("ephemeral_5m_input_tokens")
                w1 = cc.get("ephemeral_1h_input_tokens")
                if w5 is None and w1 is None:
                    w5, w1 = u.get("cache_creation_input_tokens", 0), 0
                w5, w1 = w5 or 0, w1 or 0
                inp, rd, o = u.get("input_tokens", 0), u.get("cache_read_input_tokens", 0), u.get("output_tokens", 0)
                pk = model
                if model.startswith("claude-haiku-5-5") and inp + rd + w5 + w1 > 100_000:
                    pk = "claude-haiku-5-5@long"
                p = PRICES.get(pk)
                if p is None:
                    p = PRICES.get(next((k for k in PRICES if model.startswith(k)), ""), None)
                usd = 0.0 if p is None else (inp * p[0] + w5 * p[1] + w1 * p[2] + rd * p[3] + o * p[4]) / 1e6
                models[model] = models.get(model, 0) + 1
                tot["msgs"] += 1
                tot["input"] += inp
                tot["w5m"] += w5
                tot["w1h"] += w1
                tot["read"] += rd
                tot["output"] += o
                tot["usd"] += usd
        tot["usd"] = round(tot["usd"], 2)
        out.append({"model": a["model"], "models_seen": models, **tot})
    return out


def git(wt: str, *args: str) -> str:
    return subprocess.run(["git", "-C", wt, *args], capture_output=True, text=True, check=True).stdout


def hollow(ticket: str) -> list[dict]:
    out = []
    for a in arms(ticket):
        wt, base, br = str(MAIN), a["base"], a["branch"]
        changed = [p for p in git(wt, "diff", "--name-only", f"{base}..{br}").split() if p]
        tests = [p for p in changed if p.startswith("tests/test_") and p.endswith(".py")]
        tmp = Path(tempfile.mkdtemp(prefix=f"hollow-{ticket}-{a['model']}-"))
        res = {}
        try:
            subprocess.run(["git", "-C", wt, "worktree", "add", "--detach", str(tmp / "wt"), base],
                           capture_output=True, check=True)
            base_wt = tmp / "wt"
            # bring the arm's test files (and helpers under tests/) onto the base code
            for p in changed:
                if p.startswith("tests/"):
                    blob = subprocess.run(["git", "-C", wt, "show", f"{br}:{p}"], capture_output=True)
                    if blob.returncode == 0:
                        dst = base_wt / p
                        dst.parent.mkdir(parents=True, exist_ok=True)
                        dst.write_bytes(blob.stdout)
            for t in tests:
                r = subprocess.run([sys.executable, t], cwd=base_wt, capture_output=True, text=True, timeout=600)
                res[t] = "PASSES-ON-BASE (hollow)" if r.returncode == 0 else "fails on base (tests new code)"
        finally:
            subprocess.run(["git", "-C", wt, "worktree", "remove", "--force", str(tmp / "wt")], capture_output=True)
            shutil.rmtree(tmp, ignore_errors=True)
        stat = git(wt, "diff", "--shortstat", f"{base}..{br}").strip()
        out.append({"model": a["model"], "shortstat": stat, "suites": res})
    return out


def packet(ticket: str) -> Path:
    rows = arms(ticket)
    tag = __import__("os").environ.get("GRADE_TAG", "r12")
    rng = random.Random(f"{tag}-{ticket}")
    rng.shuffle(rows)
    pdir = HERE / "packets" / (ticket if tag == "r12" else f"{tag}-{ticket}")
    if pdir.exists():
        shutil.rmtree(pdir)
    pdir.mkdir(parents=True)
    key = {}
    plan = (Path.home() / ".claude/plans" / f"xbed-{ticket}.md").read_text()  # the base plan, never an arm's variant
    (pdir / "plan.md").write_text(plan)
    for label, a in zip("ABCDE", rows):
        diff = git(str(MAIN), "diff", f"{a['base']}..{a['branch']}")
        for word in ("opus-review", "opus-map", "sonnet-rerun", "opus", "sonnet", "haiku"):
            diff = diff.replace(f"xbed-{ticket}-{word}", f"xbed-{ticket}-ARM")
        (pdir / f"{label}.diff").write_text(diff)
        key[label] = a["model"]
    keydir = HERE / "keys"
    keydir.mkdir(exist_ok=True)
    (keydir / (f"{ticket}.json" if tag == "r12" else f"{tag}-{ticket}.json")).write_text(json.dumps(key, indent=2))
    return pdir


def check(ticket: str) -> list[dict]:
    out = []
    for a in arms(ticket):
        r = subprocess.run(
            [sys.executable, "-m", "scripts.workflow.cli", "checks", "validate", "--mode", "minimum",
             "--worktree", a["worktree"], "--main-worktree", str(MAIN)],
            capture_output=True, text=True, timeout=1800, env={**__import__("os").environ, "PYTHONPATH": str(MAIN)},
        )
        tail = (r.stdout + r.stderr).strip().splitlines()[-3:]
        out.append({"model": a["model"], "exit": r.returncode, "tail": tail})
    return out


if __name__ == "__main__":
    cmd, ticket = sys.argv[1], sys.argv[2]
    if cmd == "packet":
        print(packet(ticket))
    else:
        print(json.dumps({"cost": cost, "hollow": hollow, "check": check}[cmd](ticket), indent=2))
