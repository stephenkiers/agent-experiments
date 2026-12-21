"""Turn one run folder into Markdown tables and a JSON digest.

    python3 summarize.py runs/<stamp> > runs/<stamp>/digest.md

Probe: median across rounds of each kind/N/mode's median ms (and wall ms), per arm.
Suites: median across rounds of each phase's wall and CPU seconds, per arm.
Load: sampler summary over each arm's own window, with a flag when the 1-minute load
went over 4 for more than a quarter of the samples.
"""
import json
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sampler  # noqa: E402

ARMS = ("control", "exempt")
# Labels for people: "control" = XProtect scans new programs (the macOS default);
# "exempt" = not scanning (Developer Tools exemption). Raw keys stay "control"/"exempt".
LABEL = {"control": "scanning", "exempt": "not scanning"}
# Processes the workload itself runs (or wakes); anything else at 50% CPU or more counts as outside load.
WORKLOAD = {"rustc", "cargo", "cargo-nextest", "rustdoc", "Python", "python3", "bash", "sh", "cc", "ld",
            "clang", "codesign", "ps", "syspolicyd", "XprotectService", "trustd", "tmux", "git"}


def med(xs):
    xs = [x for x in xs if x is not None]
    return round(statistics.median(xs), 2) if xs else None


def main(rundir):
    summary = json.load(open(f"{rundir}/summary.json"))
    samples = f"{rundir}/samples.jsonl"
    digest = {"environment": json.load(open(f"{rundir}/environment.json")), "steps": {}}
    out = []
    env = digest["environment"]
    out.append(f"Environment: `{json.dumps(env, sort_keys=True)}`\n")
    index = {st["name"]: i for i, st in enumerate(summary["plan"]["steps"])}
    steps = {}
    for row in summary["arms"]:
        steps.setdefault(row["step"], []).append(row)
    for step, rows in steps.items():
        i = index[step]
        out.append(f"## {step}\n")
        out.append("| Round | Arm | Valid | Arm check ms | Start load | Load median / max (outside processes at >=50% CPU) | >4 % | Scanner CPU s |")
        out.append("|---|---|---|---|---|---|---|---|")
        results = {a: [] for a in ARMS}
        for r in rows:
            load = sampler.summarize(samples, r["start"], r["end"])
            r["load"] = load
            other = sorted(k for k in load.get("processes_at_50pct_cpu_or_more", {})
                           if k not in WORKLOAD and not k.startswith(("t0", "t1", "x", "(")))
            spike = f" (outside: {', '.join(other)})" if other else ""
            scan = round(sum(load.get("scanner_cpu_s_delta", {}).values()), 1)
            out.append(f"| {r['round']} | {LABEL[r['arm']]} | {r['arm_valid']} | {r['check_script_median_ms']} | "
                       f"{r['before']['load1']} | {load.get('load1_median')} / {load.get('load1_max')}{spike} | "
                       f"{load.get('load1_over_4_pct')} | {scan} |")
            folder = f"{rundir}/{i}-{step}/r{r['round']}-{r['arm']}"
            path = f"{folder}/result.json"
            if os.path.exists(path) and r["arm_valid"]:
                results[r["arm"]].append(json.load(open(path)))
        out.append("")
        digest["steps"][step] = {"arms": rows}
        if results["control"] and "runs" in results["control"][0]:
            out.append("| Kind | N | Mode | Scanning median ms | Not scanning median ms | Scanning wall ms | Not scanning wall ms |")
            out.append("|---|---|---|---|---|---|---|")
            keys = [(x["kind"], x["n"], x["mode"]) for x in results["control"][0]["runs"]]
            table = []
            for k in keys:
                cells = {}
                for a in ARMS:
                    hits = [x for res in results[a] for x in res["runs"] if (x["kind"], x["n"], x["mode"]) == k]
                    cells[a] = (med([h["median_ms"] for h in hits]), med([h["wall_ms"] for h in hits]), len(hits))
                table.append({"kind": k[0], "n": k[1], "mode": k[2], **{a: cells[a] for a in ARMS}})
                out.append(f"| {k[0]} | {k[1]} | {k[2]} | {cells['control'][0]} | {cells['exempt'][0]} | "
                           f"{cells['control'][1]} | {cells['exempt'][1]} |")
            digest["steps"][step]["probe"] = table
            out.append(f"\nRounds per arm: scanning {len(results['control'])}, not scanning {len(results['exempt'])}.\n")
        elif results["control"] or results["exempt"]:
            out.append("| Phase | Scanning wall s | Not scanning wall s | Scanning CPU s | Not scanning CPU s | Exits (scanning / not scanning) |")
            out.append("|---|---|---|---|---|---|")
            first = (results["control"] or results["exempt"])[0]
            table = []
            for ph in [p["phase"] for p in first["phases"]] + ["total"]:
                cells = {}
                for a in ARMS:
                    if ph == "total":
                        cells[a] = (med([res["total_wall_s"] for res in results[a]]),
                                    med([sum(p["cpu_s"] for p in res["phases"]) for res in results[a]]),
                                    [res["all_passed"] for res in results[a]])
                    else:
                        hits = [p for res in results[a] for p in res["phases"] if p["phase"] == ph]
                        cells[a] = (med([h["wall_s"] for h in hits]), med([h["cpu_s"] for h in hits]),
                                    [h["exit"] for h in hits])
                table.append({"phase": ph, **cells})
                out.append(f"| {ph} | {cells['control'][0]} | {cells['exempt'][0]} | {cells['control'][1]} | "
                           f"{cells['exempt'][1]} | {cells['control'][2]} / {cells['exempt'][2]} |")
            digest["steps"][step]["suite"] = table
            pairs = []
            for c, e in zip(results["control"], results["exempt"]):
                pairs.append(round(100 * (e["total_wall_s"] - c["total_wall_s"]) / c["total_wall_s"], 1))
            out.append(f"\nPer-pair change in total wall (not scanning vs scanning, %): {pairs}\n")
            digest["steps"][step]["pair_change_pct"] = pairs
    whole = sampler.summarize(samples)
    digest["load_whole_run"] = whole
    out.append(f"## Load over the whole run\n\n`{json.dumps(whole)}`\n")
    with open(f"{rundir}/digest.json", "w") as f:
        json.dump(digest, f, indent=1)
    print("\n".join(out))


if __name__ == "__main__":
    main(sys.argv[1])
