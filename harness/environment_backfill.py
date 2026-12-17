#!/usr/bin/env python3
"""Rebuild what past runs ran under, from their records and the local session transcripts.

usage: environment_backfill.py                  runs/ and build-tooling/ -> analysis/environment/
       environment_backfill.py --private DIR    records under DIR -> DIR/environment-backfill.json

Writes new files only. Each value sits under "recorded" (it is in the run folder) or "recovered"
(read back from a transcript or git history on this machine). Transcripts name the experimenter, so
only derived fields are copied. Fields: CONTRIBUTING.md, "What each run records"."""
import argparse, collections, json, re, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import envrecord  # noqa: E402

BENCH_DIRS = re.compile(r"scratchpad-bench|planning-bench-work|-T-tmp|flow3-experiments|-xbed-")
NOT_CALLS = {"summary.json", "manifest.json", "environment-backfill.json"}  # totals repeat the calls
KEEP = ("cli_version", "models", "effort", "peak_context_tokens", "compaction_count", "compactions", "tools",
        "system_prompt_sha256", "tools_sha256", "system_snapshot_sha256", "advisor_model", "advisor_calls",
        "api_calls", "started", "request_params")


def index():
    """Transcripts of bench sessions, findable by session id, by cost and by final reply."""
    by_id, by_cost, by_text = {}, collections.defaultdict(list), collections.defaultdict(list)
    for folder in envrecord.projects_dir().iterdir():
        if not BENCH_DIRS.search(folder.name):
            continue
        for path in folder.glob("*.jsonl"):
            cost, text = None, ""
            for line in path.read_text(errors="replace").splitlines():
                if '"cost-state"' not in line and '"assistant"' not in line:
                    continue
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                if d.get("type") == "cost-state":
                    cost = d.get("totalCostUSD")
                elif d.get("type") == "assistant":
                    said = [b.get("text", "") for b in (d.get("message") or {}).get("content") or []
                            if isinstance(b, dict) and b.get("type") == "text"]
                    text = "".join(said) or text
            by_id[path.stem] = path
            if cost:
                by_cost[round(cost, 6)].append(path)
            if text.strip():
                by_text[envrecord.sha(text.strip())].append(path)
    return by_id, by_cost, by_text


def calls_in(value, pointer=""):
    """(pointer, dict) for every record of one model call inside a parsed JSON file."""
    if isinstance(value, dict):
        result = value.get("result")
        if isinstance(result, dict) and result.get("session_id"):
            yield pointer, value
            return
        ran = "wall_seconds" in value or "exit_code" in value
        if "cost_usd" in value and ran or "router_cost_usd" in value:
            yield pointer, value
            return
        for k, v in value.items():
            yield from calls_in(v, f"{pointer}/{k}")
    elif isinstance(value, list):
        for i, v in enumerate(value):
            yield from calls_in(v, f"{pointer}/{i}")


def match(call, found):
    by_id, by_cost, by_text = found
    result = call.get("result") if isinstance(call.get("result"), dict) else {}
    if result.get("session_id"):
        path = by_id.get(result["session_id"])
        return ("session id", path) if path else ("none", None)
    cost = call.get("cost_usd") or call.get("router_cost_usd")
    hits = by_cost.get(round(cost, 6), []) if cost else []
    if cost and not hits and round(cost, 4) == cost:  # some records round the cost to 4 places
        hits = [p for c, paths in by_cost.items() if round(c, 4) == cost for p in paths]
    if len(hits) == 1:
        return "cost", hits[0]
    text = (call.get("text") or "").strip()
    said = by_text.get(envrecord.sha(text), []) if text else []
    both = [p for p in said if p in hits] or said
    return ("reply text", both[0]) if len(both) == 1 else ("none", None)


def recorded(call):
    result = call.get("result") if isinstance(call.get("result"), dict) else {}
    usage = result.get("modelUsage") or {}
    cmd = call.get("command") or []
    flag = lambda name: cmd[cmd.index(name) + 1] if name in cmd[:-1] else None
    out = {"model_requested": call.get("model_requested") or call.get("router_model")
           or (call.get("model") if isinstance(call.get("model"), str) else None),
           "models": sorted(usage) or call.get("models") or (call["model"] if isinstance(call.get("model"), list) else None),
           "effort": flag("--effort") or call.get("effort"),
           "context_window": {m: u.get("contextWindow") for m, u in usage.items()} or None,
           "tools": flag("--tools"), "settings_file": Path(flag("--settings")).name if flag("--settings") else None,
           "max_budget_usd": flag("--max-budget-usd")}
    if cmd:
        out["flags"] = sorted(p for p in cmd if p.startswith("--"))
    return {k: v for k, v in out.items() if v not in (None, [], {})}


def settings_at(commit):
    """The sandbox settings as they stood at a run's frozen commit."""
    p = subprocess.run(["git", "-C", str(ROOT), "show", f"{commit}:harness/sandbox-settings.json"],
                       capture_output=True, text=True)
    return envrecord.sha(p.stdout) if p.returncode == 0 else None


def run_level(folder):
    """What the run folder's manifest recorded for the whole run."""
    try:
        m = json.loads((folder / "manifest.json").read_text())
    except (OSError, ValueError):
        return {}, None
    env = m.get("environment") or {}
    out = {"cli_version": m.get("cli_version") or m.get("tool"), "date": m.get("started") or m.get("date"),
           "load_average": env.get("load_average"), "cpus": env.get("cpus")}
    return {k: v for k, v in out.items() if v}, m.get("frozen_commit") or m.get("protocol_commit")


def walk(base, found):
    """One entry per call record under base."""
    runs, entries = {}, []
    for path in sorted(base.rglob("*.json")):
        if path.name in NOT_CALLS or "build" in path.relative_to(base).parts:
            continue
        try:
            data = json.loads(path.read_text())
        except (ValueError, UnicodeDecodeError):
            continue
        folder = next((p for p in path.parents if (p / "manifest.json").exists() and p != base), None)
        if folder and folder not in runs:
            level, commit = run_level(folder)
            runs[folder] = (level, commit, settings_at(commit) if commit else None)
        level, _, settings = runs.get(folder, ({}, None, None))
        for pointer, call in calls_in(data):
            how, transcript = match(call, found)
            have = recorded(call)
            codex = str(have.get("model_requested", "")).startswith("codex")
            got = {}
            if transcript and not codex:
                f = envrecord.facts([transcript] + sorted((transcript.parent / transcript.stem).rglob("*.jsonl")))
                got = {k: f[k] for k in KEEP if f.get(k) not in (None, [])}
            if settings and have.get("settings_file"):
                got["settings_sha256"] = settings
            entries.append({"file": str(path.relative_to(base)), "at": pointer or "/",
                            "runner": "codex" if codex else "claude", "matched_by": how,
                            "recorded": have, "recorded_for_run": level, "recovered": got})
    return entries


def intern(entries):
    """Move the long values most calls share into one table each."""
    tables = {"tools": {}, "request_params": {}, "flags": {}}
    for e in entries:
        for side in (e["recorded"], e["recovered"]):
            for name, table in tables.items():
                if name in side:
                    text = json.dumps(side[name], sort_keys=True)
                    key = envrecord.sha(text)[:10]
                    table[key] = side[name]
                    side[name] = key
    return tables


def summarize(entries):
    def count(key, items):
        c = collections.Counter()
        for e in items:
            v = e["recovered"].get(key, e["recorded"].get(key))
            c[json.dumps(v, sort_keys=True) if v is not None else "unknown"] += 1
        return dict(c.most_common())

    claude = [e for e in entries if e["runner"] == "claude"]
    peaks = [e["recovered"]["peak_context_tokens"] for e in claude if "peak_context_tokens" in e["recovered"]]
    return {"call_records": len(entries), "claude": len(claude), "codex": len(entries) - len(claude),
            "claude_matched_to_a_transcript": sum(e["matched_by"] != "none" for e in claude),
            "matched_by": dict(collections.Counter(e["matched_by"] for e in claude)),
            "cli_version": count("cli_version", claude), "models": count("models", claude),
            "effort": count("effort", claude), "compaction_count": count("compaction_count", claude),
            "advisor_model": count("advisor_model", claude), "advisor_calls": count("advisor_calls", claude),
            "context_window_recorded": sum("context_window" in e["recorded"] for e in claude),
            "context_window_values": dict(collections.Counter(
                str(w) for e in claude for w in (e["recorded"].get("context_window") or {}).values())),
            "max_peak_context_tokens": max(peaks, default=None),
            "system_prompt_hashes": len({h for e in claude for h in e["recovered"].get("system_prompt_sha256", [])})}


def builders():
    """The R12 and R13 builds: unattended sessions under the owner's own setup, one worktree each."""
    out = []
    for line in (ROOT / "build-tooling" / "data" / "runs.jsonl").read_text().splitlines():
        row = json.loads(line)
        folder = envrecord.projects_dir() / re.sub(r"[/.]", "-", row["worktree"].replace("~", str(Path.home()), 1))
        files = sorted(folder.rglob("*.jsonl")) if folder.is_dir() else []
        entry = {"experiment": row.get("experiment", "R12" if not row["ticket"].startswith("3") else "after R13"),
                 "ticket": row["ticket"], "arm": row["model"],
                 "recorded": {"model_requested": row.get("builder", row["model"]), "started": row["started"]},
                 "transcripts": len(files), "recovered": {}}
        if files:
            f = envrecord.facts(files)
            kinds, mcp = set(), {t for t in f["tools"] if t.startswith("mcp__")}
            for path in files:
                for text in path.read_text(errors="replace").splitlines():
                    if '"attachment"' in text:
                        kinds.add((json.loads(text).get("attachment") or {}).get("type"))
            got = {k: f[k] for k in KEEP if f.get(k) not in (None, [])}
            got["tools"] = [t for t in f["tools"] if t not in mcp]  # connector names are the owner's own
            got["mcp_tool_count"] = len(mcp)
            got["personal_setup_seen"] = sorted(kinds & {"instructions", "skill_listing", "agent_listing_delta",
                                                         "mcp_instructions_delta", "hook_success", "nested_memory"})
            entry["recovered"] = got
        out.append(entry)
    return out


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(value, separators=(",", ":")) if path.name == "calls.json" else json.dumps(value, indent=1)
    path.write_text(text.replace("},{\"file\"", "},\n{\"file\"").replace(str(Path.home()), "~") + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--private", type=Path)
    ap.add_argument("--branch", help="only calls not in analysis/environment/calls.json, written to "
                                     "analysis/environment/<BRANCH>/ (for a branch with runs of its own)")
    a = ap.parse_args()
    found = index()
    if a.private:
        entries = walk(a.private.expanduser(), found)
        write(a.private.expanduser() / "environment-backfill.json", {"summary": summarize(entries), "calls": entries})
        print(json.dumps(summarize(entries), indent=1))
        return
    out = ROOT / "analysis" / "environment"
    entries = walk(ROOT / "runs", found)
    if a.branch:
        done = {(e["file"], e["at"]) for e in json.loads((out / "calls.json").read_text())}
        entries = [e for e in entries if (e["file"], e["at"]) not in done]
        out = out / a.branch
    built = [] if a.branch else builders()
    summary = summarize(entries)
    write(out / "shared-values.json", intern(entries))
    write(out / "calls.json", entries)
    if built:
        write(out / "builds-r12-r13.json", built)
    write(out / "summary.json", summary)
    print(json.dumps(summary, indent=1))
    for b in built:
        g = b["recovered"]
        print(b["experiment"], b["ticket"], b["arm"], b["transcripts"], g.get("models"), g.get("effort"),
              g.get("peak_context_tokens"), g.get("compaction_count"),
              [(c["trigger"], c["pre_tokens"]) for c in g.get("compactions", [])], g.get("advisor_calls"),
              g.get("advisor_model"), g.get("cli_version"), g.get("personal_setup_seen"))


if __name__ == "__main__":
    main()
