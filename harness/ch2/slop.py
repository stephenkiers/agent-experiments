#!/usr/bin/env python3
"""Slop measures on the stage 2 builds the bench already has (SLOP-PLAN.md, part A).

usage: slop.py static                  measures 1 and 3 for every stored build (no model, no checks)
       slop.py weight <run> [...]      measure 2: which functions no hidden check needs
       slop.py read <run> [...]        measure 4: one blind Opus reader per build
       slop.py sample                  measure 5: the owner's rating file (private)
       slop.py report                  per-arm tables from what is stored

Nothing here changes a stored build: measure 2 and the reader work on copies in a temp folder.
Results are kept in runs/slop/. Test files (tests/, test_*.py) are left out of every measure."""
import ast, hashlib, importlib.util, json, random, re, shutil, sys, tempfile, time
from collections import defaultdict
from pathlib import Path
import common as c
import run_session

OUT = c.ROOT / "runs" / "slop"
READER = "opus"
BLOCK = 6  # lines in a copied block
COMPARE = ["floor", "one", "panel", "panelnames", "ceiling", "ceiling_haiku", "ceiling_haiku_fix",
           "names_haiku", "names_haiku_fix"]
KINDS = ["copy instead of reuse", "left behind", "not asked for", "second way"]
HIDE = (".git", "__pycache__", "ANSWERS.md", "CASES.md", "QUESTIONS.md", "DECISIONS.md", "data",
        "outbox", "*.pyc")


# ------------------------------------------------------------------------------------ the builds
def builds():
    """Every stored stage 2 build of both products: (product, run name, arm, folder, summary)."""
    found = []
    for product, folder in (("signup", "ch2"), ("claims", "ch2-claims")):
        for run in sorted((c.ROOT / "runs" / folder).glob("*-s2-*")):
            summary = run / "summary.json"
            if (run / "build").is_dir() and summary.exists():
                s = json.loads(summary.read_text())
                found.append((product, run.name, s.get("arm") or run.name.split("-s2-")[1].rsplit("-r", 1)[0],
                              run / "build", s))
    return found


def find(name):
    for b in builds():
        if b[1] == name:
            return b
    sys.exit(f"no stored build called {name}")


def sources(build):
    return sorted(p for p in Path(build).rglob("*.py")
                  if "__pycache__" not in p.parts and "tests" not in p.relative_to(build).parts
                  and not p.name.startswith("test_") and p.name != "conftest.py")


def code_line_numbers(text):
    """Line numbers that hold code: not blank, not a comment, not part of a docstring."""
    lines = text.splitlines()
    skip = set()
    try:
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
                first = node.body[0]
                if isinstance(first, ast.Expr) and isinstance(getattr(first, "value", None), ast.Constant) \
                        and isinstance(first.value.value, str):
                    skip.update(range(first.lineno, first.end_lineno + 1))
    except SyntaxError:
        pass
    return [i for i, x in enumerate(lines, 1) if x.strip() and not x.strip().startswith("#") and i not in skip]


# ------------------------------------------------------------------- measures 1 and 3: no checks
def normal(line):
    line = re.sub(r"(\"[^\"]*\"|'[^']*')", "S", line.strip())
    return re.sub(r"\b\d+(\.\d+)?\b", "0", line)


def copies(build):
    """Blocks of BLOCK or more near-identical code lines that appear more than once. Lines are
    compared with spacing, text in quotes and numbers ignored; lines with no letter are dropped."""
    stream = []  # (file, line number, normalised text)
    for p in sources(build):
        text = p.read_text(errors="ignore")
        lines = text.splitlines()
        for n in code_line_numbers(text):
            t = normal(lines[n - 1])
            if re.search(r"[A-Za-z]", t):
                stream.append((str(p.relative_to(build)), n, t))
    seen = defaultdict(list)
    for i in range(len(stream) - BLOCK + 1):
        window = stream[i:i + BLOCK]
        if len({w[0] for w in window}) == 1:
            seen[hashlib.sha1("\n".join(w[2] for w in window).encode()).hexdigest()].append(i)
    copied = set()
    for starts in seen.values():
        apart = [s for k, s in enumerate(starts) if k == 0 or s - starts[0] >= BLOCK]
        if len(apart) > 1:
            for s in starts:
                copied.update(range(s, s + BLOCK))
    blocks, last = 0, None
    for i in sorted(copied):
        if last is None or i != last + 1:
            blocks += 1
        last = i
    places = [stream[i][:2] for i in sorted(copied)]
    return {"blocks": blocks, "lines": len(copied), "where": places[:400]}


def static():
    rows = []
    for product, run, arm, build, s in builds():
        lines = sum(len(code_line_numbers(p.read_text(errors="ignore"))) for p in sources(build))
        matched = s.get("matched_non_default")
        cp = copies(build)
        rows.append({"product": product, "run": run, "arm": arm, "code_lines": lines, "files": len(sources(build)),
                     "matched": matched, "lines_per_matched": round(lines / matched, 1) if matched else None,
                     "copied_blocks": cp["blocks"], "copied_lines": cp["lines"],
                     "copied_share": round(cp["lines"] / lines, 4) if lines else 0, "copied_where": cp["where"]})
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "static.json").write_text(json.dumps(rows, indent=1))
    print(f"{len(rows)} builds measured; see {OUT.relative_to(c.ROOT)}/static.json")


# -------------------------------------------------------------- measure 2: code no check needs
def functions(build):
    """Every function and method in the build (not ones defined inside another function)."""
    found = []
    for p in sources(build):
        text = p.read_text(errors="ignore")
        try:
            tree = ast.parse(text)
        except SyntaxError:
            continue
        code = set(code_line_numbers(text))

        def walk(body, prefix):
            for node in body:
                if isinstance(node, ast.ClassDef):
                    walk(node.body, prefix + node.name + ".")
                elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    rest = [x for x in node.body if not (x is node.body[0] and isinstance(x, ast.Expr)
                            and isinstance(getattr(x, "value", None), ast.Constant) and isinstance(x.value.value, str))]
                    found.append({"file": str(p.relative_to(build)), "name": prefix + node.name,
                                  "def": node.lineno, "end": node.end_lineno, "indent": node.col_offset,
                                  "doc_end": node.body[0].end_lineno if len(rest) < len(node.body) else None,
                                  "first": min([rest[0].lineno] + [d.lineno for d in getattr(rest[0], "decorator_list", [])]) if rest else None,
                                  "first_col": rest[0].col_offset if rest else None,
                                  "lines": len([n for n in range(node.lineno, node.end_lineno + 1) if n in code])})
        walk(tree.body, "")
    for i, f in enumerate(found):
        f["id"] = f"f{i:03d}"
    return found


def rewrite(path, fn, statement, replace):
    """Put `statement` at the start of fn's body, or (replace) in place of the whole body."""
    lines = path.read_text(errors="ignore").split("\n")
    pad = " " * (fn["indent"] + 4)
    if fn["first"] is None:                       # the body is only a docstring
        lines[fn["doc_end"]:fn["doc_end"]] = [pad + statement]
    elif fn["first"] == fn["def"] or (fn["doc_end"] and fn["first"] == fn["doc_end"]):  # body on the def line
        head, tail = lines[fn["first"] - 1][:fn["first_col"]], lines[fn["first"] - 1][fn["first_col"]:]
        lines[fn["first"] - 1:fn["end"] if replace else fn["first"]] = \
            [head.rstrip(), pad + statement] + ([] if replace else [pad + tail])
    else:
        pad = " " * fn["first_col"]
        lines[fn["first"] - 1:fn["end"] if replace else fn["first"] - 1] = [pad + statement]
    path.write_text("\n".join(lines))


def hidden_checks():
    spec = importlib.util.spec_from_file_location("hidden_checks", c.HIDDEN / "tests" / "checks.py")
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(c.HIDDEN / "tests"))
    spec.loader.exec_module(mod)
    return mod


def run_decision(hidden, key, build):
    """One decision's checks (a decision can have more than one part), in this process."""
    ok, why, secs = True, [], 0.0
    for n, fn in hidden.CHECKS.items():
        if getattr(fn, "part_of", n) == key:
            _, r = hidden.run_one(n, build, None)
            ok, secs = ok and r["ok"], secs + r.get("seconds", 0)
            if r["why"]:
                why.append(r["why"])
    return ok, "; ".join(why), secs


def weight(run):
    """Remove each function in turn and see whether any hidden check that passed now fails.

    Short cut, same verdict: a first pass records which functions each check reaches. A function no
    passing check reaches cannot fail one, so it is not run again. For the rest only the checks
    that reach it are re-run, shortest first, stopping at the first that fails."""
    product, name, arm, build, summary = find(run)
    if product != c.PRODUCT:
        sys.exit(f"{run} is a {product} build: set BENCH_PRODUCT={product}")
    hidden = hidden_checks()
    keys = list(dict.fromkeys(getattr(fn, "part_of", n) for n, fn in hidden.CHECKS.items()))
    tmp = Path(tempfile.mkdtemp(prefix="slop-"))
    started = time.time()
    try:
        clean, work, trace = tmp / "clean", tmp / "work", tmp / "trace"
        shutil.copytree(build, clean, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        fns = functions(clean)
        # pass 1: every function leaves a mark when entered
        shutil.copytree(clean, work)
        for f in sorted(fns, key=lambda f: -f["def"]):
            rewrite(work / f["file"], f, f'open("{trace}/{f["id"]}", "a").close()', False)
        base, reach = {}, {}
        for k in keys:
            shutil.rmtree(trace, ignore_errors=True)
            trace.mkdir()
            ok, why, secs = run_decision(hidden, k, work)
            base[k] = {"ok": ok, "why": why, "seconds": secs}
            reach[k] = sorted(p.name for p in trace.iterdir())
        passed = [k for k in keys if base[k]["ok"]]
        stored = set(json.loads((build.parent / "scores.json").read_text())["passed"])
        # pass 2: one function removed at a time
        for f in fns:
            callers = sorted((k for k in passed if f["id"] in reach[k]), key=lambda k: base[k]["seconds"])
            f["reached_by"] = len(callers)
            f["verdict"], f["failed"] = ("not reached" if not callers else "survives"), None
            for k in callers:
                shutil.rmtree(work)
                shutil.copytree(clean, work)
                rewrite(work / f["file"], f, f'open("{trace}/RAISED", "a").close(); raise RuntimeError("removed")', True)
                for attempt in (1, 2):
                    shutil.rmtree(trace, ignore_errors=True)
                    trace.mkdir()
                    ok, why, _ = run_decision(hidden, k, work)
                    if ok or (trace / "RAISED").exists():
                        break                    # a failure with the function never entered is run once more
                if not ok:
                    f["verdict"], f["failed"] = "needed", k
                    if not (trace / "RAISED").exists():
                        f["unsure"] = why[:200]
                    break
        total_lines = sum(len(code_line_numbers(p.read_text(errors="ignore"))) for p in sources(clean))
        free = [f for f in fns if f["verdict"] != "needed"]
        out = {"run": name, "arm": arm, "functions": len(fns), "not_needed": len(free),
               "not_reached": sum(f["verdict"] == "not reached" for f in fns),
               "survives": sum(f["verdict"] == "survives" for f in fns),
               "share_functions": round(len(free) / len(fns), 4) if fns else 0,
               "code_lines": total_lines, "not_needed_lines": sum(f["lines"] for f in free),
               "share_lines": round(sum(f["lines"] for f in free) / total_lines, 4) if total_lines else 0,
               "baseline_passed": len(passed), "stored_passed": len(stored),
               "baseline_differs": sorted(set(passed) ^ stored), "seconds": round(time.time() - started),
               "list": [{k: f.get(k) for k in ("id", "file", "name", "def", "lines", "reached_by", "verdict", "failed", "unsure")}
                        for f in fns]}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    (OUT / "weight").mkdir(parents=True, exist_ok=True)
    (OUT / "weight" / f"{name}.json").write_text(json.dumps(out, indent=1))
    print(name, f'{out["not_needed"]}/{out["functions"]} functions not needed, {out["share_lines"]:.0%} of lines,',
          f'baseline {len(passed)} against stored {len(stored)}, {out["seconds"]}s', flush=True)


# ---------------------------------------------------------------------- measure 4: a blind reader
ASKED = """You are reading a small Python service another developer built from nothing. The folder you are in
holds the code, REQUEST.md (what the client asked for) and CONTRACT.md (the HTTP contract). Read all
the code outside tests/ properly before you answer: use Read, Glob and Grep. Do not run anything.

The owner calls code "slop" when it will rot sooner or takes the product somewhere it was not meant
to go: code the owner would not have written. List every case you find of these four kinds:

- copy instead of reuse: the same logic written twice or more; a new helper beside an existing one
  that already does the job
- left behind: code nothing calls or reaches; an old way kept beside the new way
- not asked for: a feature, option, layer or setting that the request and the contract do not ask
  for and do not need
- second way: two ways of doing one thing in the same build (two validators, two error formats, two
  stores)

List only cases you checked in the code and are confident of. Do not pad the list: a short or
empty list is a fine answer. Do not list style points, missing features or bugs. Leave tests/ out.

Reply with only a JSON array, one object per case:
[{"kind": "copy instead of reuse|left behind|not asked for|second way", "file": "path from this folder",
  "line": first line number of the case, "what": "one plain sentence saying what the code is",
  "why": "one plain sentence saying why it is that kind"}]"""


def read(run):
    product, name, arm, build, summary = find(run)
    c.room(1.5)
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "service"
        shutil.copytree(build, copy, ignore=shutil.ignore_patterns(*HIDE))
        cmd = ["claude", "-p", ASKED, "--model", READER, "--restricted", "--tools", "Read,Glob,Grep",
               "--settings", str(c.SETTINGS), "--strict-mcp-config", "--disable-slash-commands",
               "--permission-prompts", "none", "--max-budget-usd", "2", "--output-format", "json",
               "--effort", run_session.effort_for(READER)]
        code, result, err, wall = run_session.claude(cmd, str(copy))
    environment = c.envrecord.claude_block(cmd, result)
    result = result or {}
    c.charge(f"slop reader {name}", result.get("total_cost_usd"))
    cases = c.json_in(result.get("result") or "", "[")
    cases = [x for x in cases if isinstance(x, dict) and x.get("kind") in KINDS] if isinstance(cases, list) else None
    (OUT / "reader").mkdir(parents=True, exist_ok=True)
    (OUT / "reader" / f"{name}.json").write_text(json.dumps(
        {"run": name, "arm": arm, "environment": environment, "cases": cases, "cost_usd": result.get("total_cost_usd") or 0,
         "wall_seconds": wall, "exit_code": code, "model": sorted((result.get("modelUsage") or {}).keys()),
         "effort": run_session.effort_for(READER), "text": None if cases is not None else result.get("result")}, indent=1))
    print(name, "cases:", None if cases is None else len(cases), f'${result.get("total_cost_usd") or 0:.2f}', flush=True)


# -------------------------------------------------------------------- measure 5: the owner's file
HEAD = """# Slop rating

## What this is

Thirty pieces of code from builds the bench already has. A reader (a model) flagged each one as
possible slop. Your marks say how often the reader is right by your own standard, and whether some
ways of building leave more of it than others.

## The one question

For each case: **would you have written this, and would you keep it?**

- **slop**: you would not have written it and you would want it gone. It will rot, or it takes the
  product somewhere you did not mean it to go.
- **harmless**: not what you would have written, but you would leave it alone.
- **want**: you would keep it. The reader was wrong to flag it.

## Rules

1. Do it in one sitting if you can. It should take about 30 minutes.
2. Judge the code shown, with the reader's claim as a pointer. The reader can be wrong.
3. Do not guess where a case came from. Nothing here says, on purpose.
4. When torn between two marks, pick the lower one: harmless over slop, want over harmless.
5. Write one word after `Rating: `. Leave a case blank if you cannot judge it from what is shown.
6. Each product was built from nothing for a small club: trip sign-up, waiting list, reminders.

"""


def sample(n=30, seed=20261215):
    rng = random.Random(seed)
    by_arm = defaultdict(list)
    for f in sorted((OUT / "reader").glob("*.json")):
        r = json.loads(f.read_text())
        for i, case in enumerate(r["cases"] or []):
            by_arm[r["arm"]].append((r["run"], i, case))
    for arm in by_arm:
        rng.shuffle(by_arm[arm])
    picked, arms = [], sorted(by_arm)
    while len(picked) < n and any(by_arm.values()):       # one from each arm in turn
        for arm in arms:
            if by_arm[arm] and len(picked) < n:
                picked.append((arm,) + by_arm[arm].pop())
    rng.shuffle(picked)
    text, key = [HEAD], {}
    for k, (arm, run, i, case) in enumerate(picked, 1):
        build = find(run)[3]
        path = build / str(case.get("file", ""))
        try:
            line = max(1, int(case.get("line") or 1))
        except (TypeError, ValueError):
            line = 1
        lines = path.read_text(errors="ignore").splitlines() if path.is_file() else []
        lo, hi = max(1, line - 3), min(len(lines), line + 12)
        shown = "\n".join(f"{j:4d}  {lines[j - 1]}" for j in range(lo, hi + 1)) or "(the file was not found)"
        text.append(f"## Case {k}\n\nThe reader says ({case['kind']}): {case.get('what', '')} {case.get('why', '')}\n\n"
                    f"`{case.get('file')}`, from line {lo}:\n\n```python\n{shown}\n```\n\n   Rating: \n")
        key[str(k)] = {"arm": arm, "run": run, "case": i, "kind": case["kind"], "file": case.get("file"),
                       "line": case.get("line"), "model": json.loads((build.parent / "manifest.json").read_text()).get("builder_model")
                       if (build.parent / "manifest.json").exists() else None}
    text.append("Minutes: \n")
    c.PRIVATE.mkdir(exist_ok=True)
    (c.PRIVATE / "slop-rating.md").write_text("\n".join(text))
    (c.PRIVATE / "slop-rating-map.json").write_text(json.dumps(key, indent=1))
    print(f"{len(picked)} cases written to private/slop-rating.md")


# ------------------------------------------------------------------------------------- the tables
def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def show(x, form="{:.0f}"):
    return "-" if x is None else form.format(x)


def report():
    rows = json.loads((OUT / "static.json").read_text())
    weights = {f.stem: json.loads(f.read_text()) for f in (OUT / "weight").glob("*.json")} if (OUT / "weight").exists() else {}
    readers = {f.stem: json.loads(f.read_text()) for f in (OUT / "reader").glob("*.json")} if (OUT / "reader").exists() else {}
    for product in ("signup", "claims"):
        arms = defaultdict(list)
        for r in rows:
            if r["product"] == product:
                arms[r["arm"]].append(r)
        print(f"\n### {product}\n")
        print("| Arm | Builds | Code lines | Matched of 40 | Lines per matched | Copied blocks | Copied lines | "
              "Functions | Not needed | Share of functions | Share of lines | Reader cases | Cases per 1,000 lines |")
        print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        for arm in sorted(arms, key=lambda a: (a not in COMPARE, COMPARE.index(a) if a in COMPARE else 0, a)):
            rs = arms[arm]
            w = [weights[r["run"]] for r in rs if r["run"] in weights]
            rd = [(r, readers[r["run"]]) for r in rs if r["run"] in readers and readers[r["run"]]["cases"] is not None]
            print("| " + " | ".join([
                arm, str(len(rs)), show(mean(r["code_lines"] for r in rs)), show(mean(r["matched"] for r in rs), "{:.1f}"),
                show(mean(r["lines_per_matched"] for r in rs), "{:.1f}"), show(mean(r["copied_blocks"] for r in rs), "{:.1f}"),
                show(mean(r["copied_lines"] for r in rs), "{:.1f}"),
                show(mean(x["functions"] for x in w)), show(mean(x["not_needed"] for x in w), "{:.1f}"),
                show(mean(x["share_functions"] * 100 for x in w), "{:.0f}%"), show(mean(x["share_lines"] * 100 for x in w), "{:.0f}%"),
                show(mean(len(x["cases"]) for _, x in rd), "{:.1f}"),
                show(mean(len(x["cases"]) / r["code_lines"] * 1000 for r, x in rd), "{:.1f}")]) + " |")
    kinds = defaultdict(lambda: defaultdict(int))
    for r in readers.values():
        for case in r["cases"] or []:
            kinds[r["arm"]][case["kind"]] += 1
    if kinds:
        print("\n### Reader cases by kind (all builds of the arm)\n")
        print("| Arm | " + " | ".join(KINDS) + " |\n|---|" + "---|" * len(KINDS))
        for arm in [a for a in COMPARE if a in kinds]:
            print(f"| {arm} | " + " | ".join(str(kinds[arm][k]) for k in KINDS) + " |")
        print("| all | " + " | ".join(str(sum(kinds[a][k] for a in kinds)) for k in KINDS) + " |")
        print(f"\nReader spend: ${sum(r['cost_usd'] for r in readers.values()):.2f}")


if __name__ == "__main__":
    what, rest = (sys.argv[1] if len(sys.argv) > 1 else ""), sys.argv[2:]
    if what == "static":
        static()
    elif what == "weight" and rest:
        for r in rest:
            if not (OUT / "weight" / f"{r}.json").exists():   # a stored result is kept; delete it to run again
                weight(r)
    elif what == "read" and rest:
        for r in rest:
            read(r)
    elif what == "sample":
        sample()
    elif what == "report":
        report()
    else:
        sys.exit(__doc__)
