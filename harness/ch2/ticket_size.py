#!/usr/bin/env python3
"""The ticket-size experiment: one big ticket, or the same work as smaller ones? Baseline arm only (no split).

Conditions (each a single ticket, built by one Sonnet session on top of the base sign-up service):
  cabins, meals, budget   one new domain each
  all3                    one ticket asking for all three domains, plus cross-domain decisions (X)
Per condition: floor x1 (the request only), ceiling x1 (the request and the full decision record), and
planned x2 (all3: x3). Every planned run is a FRESH stage 1 plan (no transcript is ever reused across runs)
followed by its own build. all3 rotates the order of the three domains in the request across its planned
runs: planned run k reads `agent-facing/ch2/domains/all3/REQUEST.<k>.md` (k = 1, 2, 3); floor and ceiling
read variant 1. If a REQUEST.<k>.md is missing the plain REQUEST.md is used and the dry run says that the
rotation is unavailable (the rotation choice is files, not a marker inside one file).

Order (cheap and validating first, serial, one build at a time): the stage 1 answerer gate for every
condition; then the single conditions (floor, ceiling, planned...), then all3. A condition whose gate fails
is not run. A condition stops when one build passes its per-build cost ceiling or when the next unit would
pass the experiment's cap; identical repeats never stop anything and n is fixed.

Resumable: finished units are kept in <out>/units.jsonl and skipped on the next start. A unit that failed
twice is not tried again. Spend is held in the BENCH_EXP-scoped ledger (default exp TS1, cap 80).

usage:
  ticket_size.py --dry-run                 print the plan and the cost estimate; run nothing, write nothing
  ticket_size.py --smoke                   run one condition end to end on fake models and fake checks (no spend)
  ticket_size.py                           run it (spends money; needs the domain files to exist)
  options: --exp ID  --cap USD  --conditions cabins,meals,budget,all3  --arm panel  --mode strict
           --planned N  --out DIR  --summary-only  --est gate=N,floor=N,ceiling=N,stage1=N,build=N"""
import argparse, datetime, json, os, subprocess, sys, tempfile, time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _early(flag, default):
    """Read --exp / --cap before `common` is imported: the ledger scope is fixed when it loads."""
    for i, a in enumerate(sys.argv):
        if a == flag and i + 1 < len(sys.argv):
            return sys.argv[i + 1]
        if a.startswith(flag + "="):
            return a.split("=", 1)[1]
    return default


if "--smoke" in sys.argv:
    _tmp = Path(os.environ.get("BENCH_SMOKE_DIR") or tempfile.mkdtemp(prefix="ticket-size-smoke-"))
    for k, v in {"BENCH_STUB": "1", "BENCH_NO_COMMIT": "1", "BENCH_PRIVATE": str(_tmp / "private"),
                 "BENCH_RUNS_DIR": str(_tmp / "runs"), "BENCH_WORK": str(_tmp / "work"),
                 "BENCH_LEDGER": str(_tmp / "private" / "spend.jsonl")}.items():
        os.environ.setdefault(k, v)
os.environ["BENCH_EXP"] = os.environ.get("BENCH_EXP") or _early("--exp", "TS1")
os.environ["BENCH_CAP"] = os.environ.get("BENCH_CAP") or _early("--cap", "80")
os.environ.pop("BENCH_PRODUCT", None)      # the parent only schedules; each unit runs as its own process
import common as c  # noqa: E402

CONDITIONS = ["cabins", "meals", "budget", "all3"]
PLANNED = {"cabins": 2, "meals": 2, "budget": 2, "all3": 3}
# Dollars per step, a planning estimate and not a measurement (no ticket-size build has been run yet). The
# per-build ceiling (BENCH_BUILD_CEILING, default 5.0) bounds what one build can really cost.
EST = {"gate": 1.2, "floor": 2.5, "ceiling": 3.0, "stage1": 1.6, "build": 3.5,
       "all3": {"gate": 1.5, "floor": 3.5, "ceiling": 4.0, "stage1": 2.2, "build": 4.5}}


def override_estimates(text):
    """--est "gate=0.7,floor=0.8,...": replace the per-step planning guesses, for conditions whose real
    prices are known. Applies to the single-domain conditions and to all3 alike."""
    for item in [x for x in text.split(",") if x]:
        step, _, usd = item.partition("=")
        if step not in EST or step == "all3":
            raise SystemExit(f"--est: unknown step {step!r}")
        EST[step] = EST["all3"][step] = float(usd)


def estimate(cond, step):
    return (EST["all3"] if cond == "all3" else EST)[step]


def condition_paths(cond):
    return {"facing": c.ROOT / "agent-facing" / "ch2" / "domains" / cond,
            "hidden": c.ROOT / "hidden" / "ch2" / "domains" / cond}


def runs_dir(cond):
    return Path(os.environ.get("BENCH_RUNS_DIR", c.ROOT / "runs")) / f"ch2-{cond}"


def variant_for(cond, kind, k):
    """The request variant a unit reads: all3 planned run k reads REQUEST.<k>.md; everything else the default."""
    if cond != "all3":
        return None
    return str(k if kind == "planned" else 1)


def plan(conditions, planned_n=None):
    """The ordered units. Gates first (cheap, and they decide whether a condition is worth building), then
    singles, then all3. A unit: {id, condition, kind: gate|floor|ceiling|planned, rep, estimate}."""
    units = [{"id": f"gate:{cond}", "condition": cond, "kind": "gate", "rep": 1, "estimate": estimate(cond, "gate")}
             for cond in conditions]
    for cond in conditions:
        units.append({"id": f"floor:{cond}:1", "condition": cond, "kind": "floor", "rep": 1,
                      "estimate": estimate(cond, "floor")})
        units.append({"id": f"ceiling:{cond}:1", "condition": cond, "kind": "ceiling", "rep": 1,
                      "estimate": estimate(cond, "ceiling")})
        for k in range(1, (planned_n or PLANNED[cond]) + 1):
            units.append({"id": f"planned:{cond}:{k}", "condition": cond, "kind": "planned", "rep": k,
                          "estimate": round(estimate(cond, "stage1") + estimate(cond, "build"), 2)})
    return units


def problems(conditions):
    """Files the experiment needs and that are not there (the domain files come from elsewhere)."""
    out = []
    for cond in conditions:
        p = condition_paths(cond)
        for f in (p["facing"] / "REQUEST.md", p["facing"] / "CONTRACT.md", p["hidden"] / "DECISIONS.md",
                  p["hidden"] / "VISION.md", p["hidden"] / "checks.py", p["hidden"] / "product.json",
                  p["hidden"] / "answerer_tests.json"):
            if not f.exists():
                out.append(f"{cond}: missing {f.relative_to(c.ROOT)}")
        if cond == "all3":
            for k in (1, 2, 3):
                if not (p["facing"] / f"REQUEST.{k}.md").exists():
                    out.append(f"all3: no REQUEST.{k}.md, so the domain order cannot rotate for planned run {k} "
                               "(REQUEST.md is used)")
    if not c.BASE.exists():
        out.append("missing agent-facing/ch2/base (run harness/ch2/tools/make_base.py)")
    return out


def print_plan(units, conditions):
    total = sum(u["estimate"] for u in units)
    ceiling = float(os.environ.get("BENCH_BUILD_CEILING", "5.0"))
    builds = [u for u in units if u["kind"] != "gate"]
    worst = sum(u["estimate"] for u in units if u["kind"] == "gate") + \
        sum((ceiling + (estimate(u["condition"], "stage1") if u["kind"] == "planned" else 0)) for u in builds)
    print(f"ticket-size experiment {c.EXP}, cap ${c.CAP:.0f}, {len(units)} units, one at a time")
    for i, u in enumerate(units, 1):
        v = variant_for(u["condition"], u["kind"], u["rep"])
        print(f"  {i:2d}. {u['id']:<20} est ${u['estimate']:5.2f}" + (f"  request variant {v}" if v else ""))
    print(f"estimated total ${total:.2f} (cap ${c.CAP:.0f}, margin ${c.CAP - total:+.2f}); "
          f"worst case, every build at its ${ceiling:.2f} ceiling: ${worst:.2f}")
    print("each step first reserves its whole allowance in the ledger, so the reserved total, not the "
          "estimate, is what the cap is checked against")
    return total, worst


def load():
    return c.load_average()


def child_env(unit, extra=None):
    env = dict(os.environ)
    env["BENCH_PRODUCT"] = unit["condition"]
    if env.get("BENCH_WORK"):     # one work folder per condition: run names repeat across conditions
        env["BENCH_WORK"] = str(Path(env["BENCH_WORK"]) / unit["condition"])
    variant = variant_for(unit["condition"], unit["kind"], unit["rep"])
    if variant:
        env["BENCH_REQUEST_VARIANT"] = variant
    env.update(extra or {})
    return env


def run_child(args, unit, extra_env=None):
    """One stage as its own process (prompts are built from the product at import, so each unit gets its own)."""
    proc = subprocess.run([sys.executable, str(HERE / args[0]), *args[1:]], cwd=HERE, capture_output=True,
                          text=True, env=child_env(unit, extra_env))
    lines = [x for x in proc.stdout.splitlines() if x.startswith("{")]
    value = json.loads(lines[-1]) if lines else {}
    return proc.returncode, value, (proc.stderr or "")[-1500:]


def read_summary(cond, run):
    p = runs_dir(cond) / run / "summary.json"
    return json.loads(p.read_text()) if p.exists() else {}


class State:
    """<out>/units.jsonl: one line per finished or failed attempt of a unit; the last line of a unit wins."""

    def __init__(self, out):
        self.out = Path(out)
        self.out.mkdir(parents=True, exist_ok=True)
        self.path = self.out / "units.jsonl"
        self.steps = self.out / "steps.jsonl"

    def rows(self):
        if not self.path.exists():
            return []
        return [json.loads(x) for x in self.path.read_text().splitlines() if x.strip()]

    def latest(self):
        last = {}
        attempts = {}
        for r in self.rows():
            last[r["unit"]] = r
            if r.get("status") != "stage1-done":
                attempts[r["unit"]] = attempts.get(r["unit"], 0) + 1
        return last, attempts

    def add(self, row):
        with open(self.path, "a") as f:
            f.write(json.dumps(row) + "\n")


def do_unit(unit, state, args):
    """Run one unit and return its row. Never raises for a failed unit; raises c.CapReached for the cap."""
    cond, t0, before = unit["condition"], time.time(), load()
    row = {"unit": unit["id"], "condition": cond, "kind": unit["kind"], "rep": unit["rep"], "status": "failed",
           "request_variant": variant_for(cond, unit["kind"], unit["rep"]), "load_before": before,
           "started": datetime.datetime.now().isoformat(timespec="seconds")}
    spent0 = c.spent(include_reserved=False)
    env = {"BENCH_STEPLOG": str(state.steps)}
    try:
        if unit["kind"] == "gate":
            tests = condition_paths(cond)["hidden"] / "answerer_tests.json"
            if not tests.exists() and args.smoke:
                row.update(status="done", gate="skipped: no answerer_tests.json yet (smoke run only)")
            else:
                dest = state.out / "gates" / f"{cond}.json"
                if dest.exists():       # a retry: the first result is never overwritten
                    dest = state.out / "gates" / f"{cond}.retry.json"
                code, _, err = run_child(["answerer.py", "gate", args.mode, "3", str(dest)], unit, env)
                row.update(status="done" if code == 0 else "gate-failed", gate="passed" if code == 0 else "failed",
                           error=err if code else None)
        elif unit["kind"] in ("floor", "ceiling"):
            code, out, err = run_child(["stage2.py", unit["kind"], str(unit["rep"])], unit, env)
            summary = read_summary(cond, out.get("run", "")) if out.get("run") else {}
            row.update(stage2=slim(summary), error=err if not summary else None)
            row["status"] = status_of(summary)
        else:
            prior = state.latest()[0].get(unit["id"], {})
            s1run = prior.get("stage1", {}).get("run") if prior.get("status") == "stage1-done" else None
            if s1run:
                s1 = read_summary(cond, s1run)    # this unit's own stage 1 from an interrupted attempt
            else:
                code, out, err = run_child(["stage1.py", args.arm, args.mode, str(unit["rep"])], unit, env)
                s1 = read_summary(cond, out.get("run", "")) if out.get("run") else {}
                s1run = out.get("run")
                if s1.get("complete"):
                    state.add({**row, "status": "stage1-done", "stage1": slim(s1)})
            row["stage1"] = slim(s1)
            if not s1.get("complete"):
                row.update(status="stopped" if s1.get("stopped") else "failed",
                           error="stage 1 did not complete: " + str(s1.get("stopped") or "no usable plan"))
            else:
                code, out, err = run_child(["stage2.py", args.arm, str(unit["rep"]), s1run], unit, env)
                summary = read_summary(cond, out.get("run", "")) if out.get("run") else {}
                row.update(stage2=slim(summary), error=err if not summary else None)
                row["status"] = status_of(summary)
    except c.CapReached as e:
        row.update(status="stopped", error=str(e))
    row.update(wall_seconds=round(time.time() - t0, 1), load_after=load(),
               cost_usd=round(c.spent(include_reserved=False) - spent0, 4))
    state.add(row)
    with open(state.steps, "a") as f:
        f.write(json.dumps({"step": row["unit"], "status": row["status"], "wall_seconds": row["wall_seconds"],
                            "cost_usd": row["cost_usd"], "load_before": before, "load_after": row["load_after"]}) + "\n")
    return row


def status_of(summary):
    if not summary:
        return "failed"
    if summary.get("build_aborted"):
        return "stopped"
    return "done" if summary.get("complete") else "failed"


SLIM_DROP = {"sessions", "matched_ids", "asked_ids", "surfaced_top20_ids"}


def slim(summary):
    return {k: v for k, v in summary.items() if k not in SLIM_DROP or k in ("matched_ids", "surfaced_ids")}


def low_ceiling(state, args):
    """--min-cabins-ceiling: a reason to stop if the cabins ceiling build matched under that share."""
    floor_share = getattr(args, "min_cabins_ceiling", None)
    row = state.latest()[0].get("ceiling:cabins:1")
    if floor_share is None or not row or row.get("status") != "done":
        return None
    got = row["stage2"].get("matched_new_domain")
    ids = json.loads((condition_paths("cabins")["hidden"] / "product.json").read_text()).get("non_default") or []
    total = len(ids) or 14
    if got is None or got >= floor_share * total:
        return None
    return f"the cabins ceiling matched {got} of {total}, under {floor_share:.0%}"


def run_all(units, state, args):
    done, attempts = state.latest()
    stopped = set()
    bad_gates = set()
    for u in units:
        prior = done.get(u["id"])
        retry = (getattr(args, "retry_gates", False) and u["kind"] == "gate" and prior is not None
                 and prior["status"] == "gate-failed" and attempts.get(u["id"], 0) < 2)
        low = low_ceiling(state, args)
        if low and u["kind"] != "gate":
            print(f"STOP: {low}")
            break
        if not retry and prior and prior["status"] in ("done", "gate-failed", "stopped"):
            if prior["status"] == "gate-failed":
                bad_gates.add(u["condition"])
            if prior["status"] == "stopped" and u["kind"] != "gate":
                stopped.add(u["condition"])
            continue
        if attempts.get(u["id"], 0) >= 2 and prior and prior["status"] == "failed":
            print(f"skip {u['id']}: failed twice, not retried")
            continue
        if u["condition"] in bad_gates:
            print(f"skip {u['id']}: the answerer gate for {u['condition']} failed")
            continue
        if u["condition"] in stopped:
            print(f"skip {u['id']}: {u['condition']} was stopped (a build passed its cost ceiling)")
            continue
        try:
            c.room(u["estimate"])
        except c.CapReached as e:
            print(f"STOP: the next unit {u['id']} would pass the cap ({e}); nothing further runs")
            state.add({"unit": u["id"], "condition": u["condition"], "kind": u["kind"], "rep": u["rep"],
                       "status": "not-run", "error": f"cap: {e}"})
            break
        print(f"run {u['id']} (est ${u['estimate']:.2f}, spent ${c.spent():.2f}, load {load()})", flush=True)
        row = do_unit(u, state, args)
        print(f"  -> {row['status']} ${row.get('cost_usd', 0):.2f} {row.get('wall_seconds')}s", flush=True)
        if (row["status"] == "gate-failed" and getattr(args, "retry_gates", False)
                and attempts.get(u["id"], 0) == 0):
            print(f"run {u['id']} again, once (the first result is kept)", flush=True)
            row = do_unit(u, state, args)
            print(f"  -> {row['status']} ${row.get('cost_usd', 0):.2f} {row.get('wall_seconds')}s", flush=True)
        if row["status"] == "gate-failed":
            bad_gates.add(u["condition"])
        if row["status"] == "stopped":
            if u["kind"] != "gate":
                stopped.add(u["condition"])
            if "cap" in (row.get("error") or "").lower() or "spent or held" in (row.get("error") or ""):
                print("STOP: the experiment cap was reached")
                break


# ----- results -----

def mean(xs):
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), 2) if xs else None


def share(planned, floor, ceiling):
    """(planned - floor) / (ceiling - floor), not clamped; None when the ends are the same."""
    if planned is None or floor is None or ceiling is None or ceiling == floor:
        return None
    return round((planned - floor) / (ceiling - floor), 3)


def cross_ids(cond):
    p = condition_paths(cond)["hidden"] / "product.json"
    if p.exists():
        spec = json.loads(p.read_text())
        if spec.get("cross"):
            return set(spec["cross"])
    return set()


def summarise(state):
    last, _ = state.latest()
    by = {}
    for r in last.values():
        by.setdefault(r["condition"], []).append(r)
    out = {"experiment": c.EXP, "cap_usd": c.CAP, "spent_usd": round(c.spent(), 2), "conditions": {}}
    for cond, rows in by.items():
        def s2(kind):
            return [r["stage2"] for r in rows if r["kind"] == kind and r.get("stage2") and r["status"] in ("done",)]

        def val(kind, key):
            return [x.get(key) for x in s2(kind)]
        floor, ceiling = mean(val("floor", "matched_new_domain")), mean(val("ceiling", "matched_new_domain"))
        planned = val("planned", "matched_new_domain")
        pm = mean(planned)
        cross = cross_ids(cond)
        surfaced = [len([i for i in (r["stage1"].get("surfaced_ids") or []) if i not in cross])
                    for r in rows if r["kind"] == "planned" and r.get("stage1")]
        info = {
            "units": {r["unit"]: r["status"] for r in rows},
            "gate": next((r.get("gate") for r in rows if r["kind"] == "gate"), None),
            "new_domain_matched": {"floor": floor, "ceiling": ceiling, "planned": planned, "planned_mean": pm},
            "floor_to_ceiling_share_unclamped": share(pm, floor, ceiling),
            "share_per_planned_run": [share(p, floor, ceiling) for p in planned],
            "cross_domain_matched": {k: val(k, "matched_cross") for k in ("floor", "ceiling", "planned")},
            "base_regressions": {k: [x.get("base_regressions") for x in s2(k)] for k in ("floor", "ceiling", "planned")},
            "shape_vs_behaviour": {k: [x.get("shape_behaviour") for x in s2(k)] for k in ("floor", "ceiling", "planned")},
            "surfaced_vs_matched": [{"surfaced_new_domain": a, "matched_new_domain": b}
                                    for a, b in zip(surfaced, planned)],
            "flips": {k: [x.get("flips") for x in s2(k)] for k in ("floor", "ceiling", "planned")},
            "infra_failures": [x.get("infra_failures") for k in ("floor", "ceiling", "planned") for x in s2(k)],
            "build_aborted": [r["unit"] for r in rows if (r.get("stage2") or {}).get("build_aborted")],
            "missing_cost": [r["unit"] for r in rows if (r.get("stage2") or {}).get("missing_cost")],
            "cost_usd": round(sum(r.get("cost_usd") or 0 for r in rows), 2),
            "wall_seconds": round(sum(r.get("wall_seconds") or 0 for r in rows), 1),
            "load": [(r["unit"], r.get("load_before"), r.get("load_after")) for r in rows],
            "build_turns": {k: val(k, "turns") for k in ("floor", "ceiling", "planned")},
            "hit_budget": [r["unit"] for r in rows if (r.get("stage2") or {}).get("hit_budget")],
        }
        out["conditions"][cond] = info
    singles = [out["conditions"].get(x, {}).get("new_domain_matched", {}).get("planned_mean")
               for x in ("cabins", "meals", "budget")]
    a3 = out["conditions"].get("all3", {}).get("new_domain_matched", {}).get("planned_mean")
    out["additivity"] = {
        "sum_of_three_singles_planned_mean": round(sum(singles), 2) if all(s is not None for s in singles) else None,
        "all3_planned_mean_new_domain": a3,
        "all3_minus_sum": round(a3 - sum(singles), 2) if a3 is not None and all(s is not None for s in singles) else None,
        "note": "new-domain decisions only; cross-domain (X) decisions are reported apart"}
    return out


def markdown(result):
    lines = [f"# Ticket-size experiment {result['experiment']}", "",
             f"Spent ${result['spent_usd']} of the ${result['cap_usd']:.0f} cap. Counts are absolute decisions matched "
             "(a majority of three scoring runs); the share is (planned - floor) / (ceiling - floor), unclamped, on "
             "new-domain decisions only.", ""]
    for cond, i in result["conditions"].items():
        n = i["new_domain_matched"]
        lines += [f"## {cond}", "",
                  f"- gate: {i['gate']}; units: {', '.join(f'{u}={s}' for u, s in i['units'].items())}",
                  f"- new-domain matched: floor {n['floor']}, ceiling {n['ceiling']}, planned {n['planned']} "
                  f"(mean {n['planned_mean']}); share {i['floor_to_ceiling_share_unclamped']}; "
                  f"per run {i['share_per_planned_run']}",
                  f"- cross-domain matched: {i['cross_domain_matched']}",
                  f"- base regressions (of 46): {i['base_regressions']}",
                  f"- shape vs behaviour: {i['shape_vs_behaviour']}",
                  f"- surfaced vs matched (planned): {i['surfaced_vs_matched']}",
                  f"- flips between scoring runs: {i['flips']}; infrastructure failures: {i['infra_failures']}",
                  f"- turns {i['build_turns']}; hit budget {i['hit_budget']}; aborted {i['build_aborted']}; "
                  f"missing cost {i['missing_cost']}",
                  f"- cost ${i['cost_usd']}, wall {i['wall_seconds']}s, load (unit, before, after) {i['load']}", ""]
    a = result["additivity"]
    lines += ["## Additivity", "", f"- all3 planned (mean) {a['all3_planned_mean_new_domain']} vs the three singles' "
              f"planned means summed {a['sum_of_three_singles_planned_mean']}; difference {a['all3_minus_sum']}",
              f"- {a['note']}", ""]
    return "\n".join(lines)


def write_results(state):
    result = summarise(state)
    text = json.dumps(result, indent=1).replace(str(c.ROOT), "<repo>").replace(str(Path.home()), "~")
    (state.out / "results.json").write_text(text)
    (state.out / "summary.md").write_text(markdown(result).replace(str(c.ROOT), "<repo>").replace(str(Path.home()), "~"))
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--summary-only", action="store_true")
    ap.add_argument("--exp")
    ap.add_argument("--cap")
    ap.add_argument("--conditions", default=",".join(CONDITIONS))
    ap.add_argument("--arm", default="panel", help="the stage 1 asker arm (default panel)")
    ap.add_argument("--mode", default="strict", help="the answerer mode (default strict)")
    ap.add_argument("--planned", type=int, help="planned runs per condition (default 2; all3 3)")
    ap.add_argument("--out")
    ap.add_argument("--retry-gates", action="store_true", help="run a failed gate once more, keeping both results")
    ap.add_argument("--min-cabins-ceiling", type=float, help="stop if the cabins ceiling matches under this share")
    ap.add_argument("--est", help="override step estimates in dollars, e.g. gate=0.7,floor=0.8,ceiling=1.0")
    args = ap.parse_args()
    if args.est:
        override_estimates(args.est)
    conditions = [x for x in args.conditions.split(",") if x]
    if args.smoke:
        conditions = [x for x in conditions if x != "all3"][:1] or ["cabins"]
        if "--conditions" not in sys.argv and not args.planned:
            args.planned = 2
    units = plan(conditions, args.planned)
    if args.dry_run:
        print_plan(units, conditions)
        warns = problems(conditions)
        for w in warns:
            print("WARNING:", w)
        return 0
    out = Path(args.out) if args.out else Path(os.environ.get("BENCH_RUNS_DIR", c.ROOT / "runs")) / f"ticket-size-{c.EXP}"
    state = State(out)
    if not args.summary_only:
        warns = problems(conditions)
        missing = [w for w in warns if "REQUEST." not in w]
        if missing and not args.smoke:
            for w in missing:
                print("MISSING:", w)
            print("not started: the files above must exist (the domain agents provide them)")
            return 2
        print_plan(units, conditions)
        run_all(units, state, args)
    result = write_results(state)
    print(markdown(result))
    print(f"results: {state.out / 'results.json'}\nsummary: {state.out / 'summary.md'}")
    failed_gates = sorted({r["condition"] for r in state.rows() if r.get("status") == "gate-failed"})
    if failed_gates:
        print("GATE FAILED:", ", ".join(failed_gates))
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
