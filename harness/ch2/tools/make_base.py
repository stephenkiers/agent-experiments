#!/usr/bin/env python3
"""Regenerate agent-facing/ch2/base/: the sign-up service a builder starts from in the condition runs.

usage: make_base.py [--check] [--check-only]
  (default)     rebuild agent-facing/ch2/base/ from hidden/ch2/signup/golden, then run the scrub audit
  --check       also run the sign-up hidden checks (all of them) on the result; must all pass
  --check-only  do not rebuild; audit the existing base and run the checks

What is removed from the golden code, so the base reads as ordinary code and not as a bench subject:
  - club/reversals.py and every `reversed_is(...)` hook. A hook is folded as if it were always false and
    the branch it guarded is dropped, so behaviour is the golden behaviour.
  - code that only the hooks used (marked functions, constants and fields named in DEAD below).
  - decision ids (F1, A5, C13 ...) and words about reversal in comments, docstrings and strings.
The script ends with an audit that fails if any id, 'reversal' or 'BENCH' text is left anywhere."""
import argparse, ast, json, re, shutil, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
GOLDEN = ROOT / "hidden" / "ch2" / "signup" / "golden"
BASE = ROOT / "agent-facing" / "ch2" / "base"
SIGNUP_CHECKS = ROOT / "hidden" / "ch2" / "signup" / "tests" / "checks.py"
ID = r"[FASECD]\d{1,2}"

# functions that exist only for a reversal: (file, name)
DEAD_FUNCTIONS = [("office.py", "_delete_member"), ("places.py", "_tell_first_waiting"),
                  ("places.py", "_bump_last_signed")]
# exact snippets to rewrite once the hooks are folded: (file, old, new); each must be found
PATCHES = [
    ("office.py", "LAZY_SAVE_SECONDS = 30  # E4 reversal only\n", ""),
    ("places.py", "_C9_HELD: set = set()  # trips whose places were raised, under the C9 reversal only\n", ""),
    ("places.py", "        if trip.id in _C9_HELD:  # C9 reversal: a raise leaves the waiting list alone\n            return\n", ""),
    ("notices.py", "# F4 reversal: a place is free, nobody moved", "# a place is free"),
    ("records.py", "# F4 reversal only: the first waiting was told, nothing held", "# the first waiting was told"),
    ("records.py", "# C1 reversal only", "# where people stood before they left"),
    ("refusals.py", "`code` is a short name kept only for the E6 reversal.", "`code` is a short name for the refusal."),
    ("wording.py", "A missing file, or the S5 reversal, uses", "A missing file uses"),
    ("places.py", "        if raised and False:\n            _C9_HELD.add(trip.id)\n            return\n", ""),
]


def has_hook(node):
    return any(isinstance(n, ast.Call) and getattr(n.func, "id", None) == "reversed_is" for n in ast.walk(node))


def fold(node):
    """The expression with every reversed_is(...) read as False and the constants folded away.
    Returns a bool for a constant result, else an ast expression."""
    if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "reversed_is":
        return False
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        inner = fold(node.operand)
        return (not inner) if isinstance(inner, bool) else ast.UnaryOp(ast.Not(), inner)
    if isinstance(node, ast.BoolOp):
        is_and = isinstance(node.op, ast.And)
        keep = []
        for v in node.values:
            f = fold(v) if has_hook(v) else v
            if isinstance(f, bool):
                if f != is_and:  # False in an and, True in an or: the whole thing is decided
                    return f
                continue         # True in an and, False in an or: drops out
            keep.append(f)
        if not keep:
            return is_and
        return keep[0] if len(keep) == 1 else ast.BoolOp(node.op, keep)
    if isinstance(node, ast.IfExp) and has_hook(node.test):
        t = fold(node.test)
        if isinstance(t, bool):
            return fold(node.body if t else node.orelse) if has_hook(node.body if t else node.orelse) \
                else (node.body if t else node.orelse)
    return node


def as_source(value):
    return repr(value) if isinstance(value, bool) else ast.unparse(value)


class Editor:
    """Collects span edits on one file's source and applies them back to front."""

    def __init__(self, text):
        self.text = text
        self.lines = text.splitlines(keepends=True)
        self.starts = [0]
        for line in self.lines:
            self.starts.append(self.starts[-1] + len(line.encode()))
        self.raw = text.encode()
        self.edits = []

    def off(self, line, col):
        return self.starts[line - 1] + col

    def replace(self, a, b, new):
        self.edits.append((a, b, new))

    def result(self):
        raw = self.raw
        for a, b, new in sorted(self.edits, reverse=True):
            raw = raw[:a] + new.encode() + raw[b:]
        return raw.decode()


def plan(tree, ed):
    def visit(node):
        if isinstance(node, ast.If) and has_hook(node.test):
            t = fold(node.test)
            if isinstance(t, bool) and ed.lines[node.lineno - 1].lstrip().startswith("elif"):
                a = ed.starts[node.lineno - 1]
                b = ed.starts[node.end_lineno]
                if t:    # `elif <always true>:` is the last branch: it becomes `else:`
                    first = node.body[0].lineno
                    ed.replace(a, b, ed.lines[node.lineno - 1].replace("elif", "else", 1).split("else", 1)[0]
                               + "else:\n" + "".join(ed.lines[first - 1:node.body[-1].end_lineno]))
                elif node.orelse and isinstance(node.orelse[0], ast.If) and \
                        ed.lines[node.orelse[0].lineno - 1].lstrip().startswith("elif"):
                    ed.replace(a, ed.starts[node.orelse[0].lineno - 1], "")
                elif node.orelse:  # `elif <never>: ... else: X` keeps the else
                    ed.replace(a, ed.starts[node.orelse[0].lineno - 2], "")
                else:
                    ed.replace(a, b, "")
                return
            if isinstance(t, bool):
                branch = node.body if t else node.orelse
                a = ed.starts[node.lineno - 1]
                b = ed.starts[node.end_lineno]
                if not branch:
                    ed.replace(a, b, "")
                else:
                    first, last = branch[0].lineno, branch[-1].end_lineno
                    shift = branch[0].col_offset - node.col_offset
                    text = "".join(l[shift:] if l.strip() else l for l in ed.lines[first - 1:last])
                    ed.replace(a, b, text)
                    # the kept branch can hold hooks of its own; they are handled by a second pass
                return
        if isinstance(node, ast.expr) and has_hook(node):
            f = fold(node)
            if f is not node:
                ed.replace(ed.off(node.lineno, node.col_offset), ed.off(node.end_lineno, node.end_col_offset), as_source(f))
                return
        for child in ast.iter_child_nodes(node):
            visit(child)
    visit(tree)


def fold_source(text):
    for _ in range(4):  # a kept branch can hold a hook: go again until none is left
        if "reversed_is(" not in text.replace("from .reversals import reversed_is", ""):
            break
        tree = ast.parse(text)
        ed = Editor(text)
        plan(tree, ed)
        text = ed.result()
    return text


def drop_function(text, name):
    tree = ast.parse(text)
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == name:
            lines = text.splitlines(keepends=True)
            a, b = node.lineno - 1, node.end_lineno
            while b < len(lines) and not lines[b].strip():
                b += 1  # the blank lines after it
            return "".join(lines[:a] + lines[b:])
    raise SystemExit(f"make_base: function {name} not found")


def scrub_words(text):
    # a parenthesised list of ids: "(A5, C8)" and "(S1)"
    text = re.sub(rf"[ \t]*\({ID}(?:[ \t]*(?:,|/|and|to)[ \t]*{ID})*\)", "", text)
    # "# F4/C9/A7: you have a place now" and "# A7 reversal: ..." style trailing notes
    text = re.sub(rf"(#[ \t]*){ID}(?:[/, ]+{ID})*:?[ \t]*", r"\1", text)
    text = re.sub(rf'("""|")[ \t]*{ID}(?:[/, ]+{ID})*[: ][ \t]*', r"\1", text)
    text = re.sub(rf"\b{ID}\b", "", text)
    text = re.sub(r"[ \t]+#\s*$", "", text, flags=re.M)         # a comment emptied by the above
    text = re.sub(r"[ \t]+\n", "\n", text)
    return text


def clean(rel, text):
    text = text.replace("from .reversals import reversed_is\n", "")
    for f, old, new in PATCHES:
        if rel == f and old in text:
            text = text.replace(old, new)
    text = fold_source(text)
    for f, name in DEAD_FUNCTIONS:
        if rel == f:
            text = drop_function(text, name)
    for f, old, new in PATCHES:
        if rel == f and old in text:
            text = text.replace(old, new)
    return text


def build(dest):
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(GOLDEN, dest, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "reversals.py"))
    for path in sorted(dest.rglob("*.py")):
        rel = path.name
        path.write_text(scrub_words(clean(rel, path.read_text())))
    (dest / "BASE-NOTES.md").write_text(notes(dest))


def notes(dest):
    """A neutral description of the existing code, for a planner who may not read the code."""
    out = ["# The existing service\n",
           "This folder is a working trip sign-up back end for a walking club (Python, standard library only).",
           "`python3 server.py` starts it. Its HTTP contract is in `BASE-CONTRACT.md`; everything described",
           "there works today and must keep working. The modules, in `club/`:\n"]
    for p in sorted((dest / "club").glob("*.py")):
        doc = ast.get_docstring(ast.parse(p.read_text())) or ""
        first = doc.strip().splitlines()[0] if doc.strip() else ""
        out.append(f"- `club/{p.name}`: {first}")
    return "\n".join(out) + "\n"


def audit(dest):
    bad = []
    for path in sorted(dest.rglob("*")):
        if not path.is_file():
            continue
        if path.name == "reversals.py":
            bad.append(f"{path.relative_to(dest)} exists")
        text = path.read_text(errors="ignore")
        for n, line in enumerate(text.splitlines(), 1):
            if re.search(rf"\b{ID}\b|reversal|reversed_is|BENCH|bench|decision", line) and path.suffix == ".py":
                bad.append(f"{path.relative_to(dest)}:{n}: {line.strip()[:90]}")
            elif re.search(r"reversal|reversed_is|BENCH_|\bbench\b", line):
                bad.append(f"{path.relative_to(dest)}:{n}: {line.strip()[:90]}")
    return bad


def check(dest):
    """All of the sign-up hidden checks on the base. Returns (passed, failed ids)."""
    with tempfile.TemporaryDirectory() as tmp:
        build_dir = Path(tmp) / "build"
        shutil.copytree(dest, build_dir)
        out = subprocess.run([sys.executable, str(SIGNUP_CHECKS), str(build_dir), "--jobs", "2"],
                             capture_output=True, text=True, timeout=1800)
    try:
        doc = json.loads(out.stdout)
    except ValueError:
        return 0, ["unreadable output: " + (out.stdout + out.stderr)[-300:]]
    return len(doc["passed"]), doc["failed"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--check-only", action="store_true")
    a = ap.parse_args()
    if not a.check_only:
        build(BASE)
        contract = ROOT / "agent-facing" / "ch2" / "signup" / "CONTRACT.md"
        shutil.copy(contract, BASE / "BASE-CONTRACT.md")
        print(f"built {BASE.relative_to(ROOT)}")
    bad = audit(BASE)
    for line in bad:
        print("LEFT:", line)
    ok = not bad
    if a.check or a.check_only:
        passed, failed = check(BASE)
        print(f"signup checks on the base: {passed} passed, failed {failed}")
        ok = ok and not failed and passed == 46
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
