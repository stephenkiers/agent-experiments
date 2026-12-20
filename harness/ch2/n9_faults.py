#!/usr/bin/env python3
"""N9: seeded faults against each final tree's own test suite. No model call.

usage: n9_faults.py <run-folder> [...]      writes faults.json into each
       n9_faults.py --tree DIR --out FILE   any tree (used by the tests)

A candidate is one small change to the code (not the tests): a comparison or and/or swapped, a `not`
removed, True/False swapped, a number plus one, or one statement that does something deleted. Candidates
are taken in a seeded random order (SEED) over all of the tree's code. A candidate is a FAULT when the
server still starts and at least one hidden check that passes on the unchanged tree now fails, twice.
The first FAULTS faults found (from at most TRIES candidates) are then put to the tree's own test suite,
run sandboxed with `python3 -m unittest discover tests`. A fault is caught when the suite has a failing
test it did not have on the unchanged tree, does not finish, or stops passing."""
import ast, json, os, random, re, shutil, signal, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
TESTS = ROOT / "hidden" / "ch2" / "signup" / "tests"
sys.path.insert(0, str(TESTS))
from club import BOXED, PROFILE  # noqa: E402

SEED, FAULTS, TRIES = 9, 25, 90
PARALLEL, CHECK_JOBS = 4, 6
SUITE_TIMEOUT = 240

SWAP = {ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt,
        ast.In: ast.NotIn, ast.NotIn: ast.In, ast.Is: ast.IsNot, ast.IsNot: ast.Is}


def code_files(tree):
    return sorted(p for p in Path(tree).rglob("*.py")
                  if ".git" not in p.parts and "__pycache__" not in p.parts
                  and "tests" not in p.relative_to(tree).parts and not p.name.startswith("test"))


class Mutator(ast.NodeTransformer):
    """Walks a module in a fixed order; counts the sites, and changes site number `target`."""

    def __init__(self, target=None):
        self.n, self.target, self.sites = 0, target, []

    def site(self, node, what):
        hit = self.n == self.target
        self.n += 1
        self.sites.append((what, getattr(node, "lineno", 0)))
        return hit

    def visit_Compare(self, node):
        self.generic_visit(node)
        if type(node.ops[0]) in SWAP and self.site(node, "compare"):
            node.ops[0] = SWAP[type(node.ops[0])]()
        return node

    def visit_BoolOp(self, node):
        self.generic_visit(node)
        if self.site(node, "and-or"):
            node.op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
        return node

    def visit_UnaryOp(self, node):
        self.generic_visit(node)
        if isinstance(node.op, ast.Not) and self.site(node, "not"):
            return node.operand
        return node

    def visit_Constant(self, node):
        if isinstance(node.value, bool):
            if self.site(node, "bool"):
                return ast.copy_location(ast.Constant(not node.value), node)
        elif isinstance(node.value, int) and self.site(node, "number"):
            return ast.copy_location(ast.Constant(node.value + 1), node)
        return node

    def visit_JoinedStr(self, node):
        return node

    def _drop(self, node, what):
        self.generic_visit(node)
        if self.site(node, what):
            return ast.copy_location(ast.Pass(), node)
        return node

    def visit_Expr(self, node):
        if isinstance(node.value, ast.Call):
            return self._drop(node, "drop-call")
        return node                       # a docstring or a bare value

    def visit_Assign(self, node):
        if any(isinstance(t, (ast.Attribute, ast.Subscript)) for t in node.targets):
            return self._drop(node, "drop-store")
        self.generic_visit(node)
        return node

    def visit_AugAssign(self, node):
        return self._drop(node, "drop-update")

    def visit_Raise(self, node):
        return self._drop(node, "drop-raise")


def candidates(tree):
    out = []
    for p in code_files(tree):
        rel = str(p.relative_to(tree))
        try:
            m = Mutator()
            m.visit(ast.parse(p.read_text()))
        except (SyntaxError, ValueError, UnicodeDecodeError):
            continue
        out += [(rel, i, what, line) for i, (what, line) in enumerate(m.sites)]
    random.Random(SEED).shuffle(out)
    return out


def mutate(text, index):
    m = Mutator(index)
    return ast.unparse(ast.fix_missing_locations(m.visit(ast.parse(text))))


def make(tree, cand, where):
    copy = Path(where) / "tree"
    shutil.copytree(tree, copy, ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc", "data", "outbox"))
    if cand:
        rel, index = cand[0], cand[1]
        (copy / rel).write_text(mutate((copy / rel).read_text(), index))
    return copy


def checks(build, only=None):
    cmd = [sys.executable, str(TESTS / "changes.py"), str(build), "--upto", "8", "--jobs", str(CHECK_JOBS)]
    if only:
        cmd += ["--only", ",".join(only)]
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=45 * 60)
    return json.loads(out.stdout)["results"]


def suite(tree):
    """(exit code or None for a timeout, failing test ids, number run) of the tree's own tests."""
    with tempfile.TemporaryDirectory(prefix="n9-suite-") as tmp:
        copy = make(tree, None, tmp)
        for args in (["discover", "tests"], ["discover", "-s", "tests", "-t", "."], ["discover"]):
            cmd = ["python3", "-m", "unittest", *args, "-v"]
            if BOXED:
                cmd = ["/usr/bin/sandbox-exec", "-p", PROFILE] + cmd
            proc = subprocess.Popen(cmd, cwd=copy, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                    start_new_session=True, errors="replace",
                                    env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
            try:
                out, _ = proc.communicate(timeout=SUITE_TIMEOUT)
                code = proc.returncode
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.communicate()
                return None, set(), 0, " ".join(args)
            finally:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)      # servers a test left behind
                except (ProcessLookupError, PermissionError):
                    pass
            ran = re.search(r"^Ran (\d+) tests?", out, flags=re.M)
            ran = int(ran.group(1)) if ran else 0
            if ran:
                break
        return code, set(re.findall(r"^(?:ERROR|FAIL): (.+)$", out, flags=re.M)), ran, " ".join(args)


def analyse(tree, faults=FAULTS, tries=TRIES):
    tree = Path(tree).resolve()
    with tempfile.TemporaryDirectory(prefix="n9-base-") as tmp:
        # the unchanged tree, rewritten the way a mutant is rewritten
        base = make(tree, None, tmp)
        for p in code_files(base):
            try:
                p.write_text(ast.unparse(ast.parse(p.read_text())))
            except (SyntaxError, ValueError):
                pass
        passing = {i for i, r in checks(base).items() if r["ok"]}
        first, second = suite(base), suite(base)
    has_tests = first[2] > 0
    flaky = first[1] ^ second[1]
    baseline_fail = first[1] | second[1]
    out = {"seed": SEED, "tests_run": first[2], "suite_command": first[3], "suite_exit_unchanged": first[0],
           "tests_failing_unchanged": sorted(baseline_fail), "checks_passing_unchanged": len(passing),
           "tried": 0, "invisible": 0, "no_start": 0, "faults": []}

    def judge_one(cand):
        with tempfile.TemporaryDirectory(prefix="n9-mut-") as tmp:
            try:
                copy = make(tree, cand, tmp)
                res = checks(copy)
                broke = sorted(i for i in passing if not res.get(i, {}).get("ok"))
                if not broke:
                    return "invisible", None
                if len(broke) >= 0.8 * len(passing):
                    return "no_start", None
                again = checks(copy, broke)
                broke = [i for i in broke if not again.get(i, {}).get("ok")]
                if not broke:
                    return "invisible", None
            except (ValueError, KeyError, subprocess.TimeoutExpired):
                return "no_start", None
            caught = None
            if has_tests:
                code, failed, ran, _ = suite(copy)
                caught = bool(code is None or failed - baseline_fail - flaky
                              or (first[0] == 0 and code != 0))
            rel, index, what, line = cand
            return "fault", {"file": rel, "site": index, "kind": what, "line": line, "checks_broken": broke,
                             "caught": bool(caught)}

    todo = candidates(tree)[:tries]
    out["candidates"] = len(candidates(tree))
    with ThreadPoolExecutor(PARALLEL) as pool:
        for start in range(0, len(todo), PARALLEL):
            if len(out["faults"]) >= faults:
                break
            for kind, fault in pool.map(judge_one, todo[start:start + PARALLEL]):
                if len(out["faults"]) >= faults:
                    break               # counted in candidate order, so the set does not depend on timing
                out["tried"] += 1
                if kind == "fault":
                    out["faults"].append(fault)
                else:
                    out[kind] += 1
    out["found"] = len(out["faults"])
    out["caught"] = sum(f["caught"] for f in out["faults"])
    return out


def main():
    if sys.argv[1] == "--tree":
        result = analyse(sys.argv[2])
        Path(sys.argv[4]).write_text(json.dumps(result, indent=1))
        print(json.dumps({k: v for k, v in result.items() if k != "faults"}))
        return
    for name in sys.argv[1:]:
        folder = Path(name).resolve()
        if (folder / "faults.json").exists():
            continue
        result = analyse(folder / "build")
        (folder / "faults.json").write_text(json.dumps(result, indent=1).replace(str(Path.home()), "~"))
        print(folder.name, json.dumps({k: result[k] for k in ("tests_run", "tried", "found", "caught")}), flush=True)


if __name__ == "__main__":
    main()
