#!/usr/bin/env python3
"""Regenerate agent-facing/ch2/big1/good/: the sign-up service with cabins, meals and trip costs, as
starting code. It is the sign-up golden tree with the all3 reference laid over it, sanitised the way
make_base.py sanitises the golden tree. The owner approved this copy (CB1, BIG1 decision 5).

usage: make_good.py [--check] [--check-only]
  (default)     rebuild the tree, then run the audit
  --check       also run the 46 sign-up and 50 domain checks on a copy of it; all must pass
  --check-only  do not rebuild"""
import argparse, json, re, shutil, subprocess, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_base as mb  # noqa: E402

ROOT = mb.ROOT
HIDDEN = ROOT / "hidden" / "ch2"
ALL3 = HIDDEN / "domains" / "all3"
GOOD = ROOT / "agent-facing" / "ch2" / "big1" / "good"
mb.ID = r"(?:[FASECDKMBX]|KD|MD|BD)\d{1,2}"

# rewrites of prose the id scrub would leave broken; applied before it, each must be found
PROSE = {
    "cabin_desk.py": [("(E1-style privacy)", "(privacy)")],
    "meal_rules.py": [("\n  (M5, M6). The settings", ".\n  The settings")],
    "money.py": [('_STRICT = re.compile(r"(\\d+)\\.(\\d\\d)")  # B4 reversal: only "12.50"\n', ""),
                 ('(_STRICT if reversed_is("B4") else _TYPED).fullmatch', "_TYPED.fullmatch")],
}
SWITCH_PARAGRAPH = re.compile(r"\nThe seeded-bug switches for this part.*?(?=\n\n|\n?\"\"\")", re.S)


def build(dest):
    if dest.exists():
        shutil.rmtree(dest)
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc", "reversals.py")
    shutil.copytree(mb.GOLDEN, dest, ignore=ignore)
    shutil.copytree(ALL3 / "reference", dest, ignore=ignore, dirs_exist_ok=True)
    for path in sorted(dest.rglob("*.py")):
        rel = path.name
        text = SWITCH_PARAGRAPH.sub("", path.read_text())
        for old, new in PROSE.get(rel, []):
            if old not in text:
                raise SystemExit(f"make_good: a rewrite for {rel} no longer applies")
            text = text.replace(old, new)
        # make_base's dead-function and patch lists were written for the golden files
        path.write_text(mb.scrub_words(mb.clean(rel, text)))


def audit(dest):
    bad = mb.audit(dest)
    for path in sorted(dest.rglob("*")):
        if path.is_file():
            for n, line in enumerate(path.read_text(errors="ignore").splitlines(), 1):
                if re.search(r"(?i)seeded|hidden check|BENCH_|reversal|experiment|under test|checker", line):
                    bad.append(f"{path.relative_to(dest)}:{n}: {line.strip()[:90]}")
    return sorted(set(bad))


def check(dest):
    """The 46 sign-up and 50 domain checks on a copy. Returns {name: (passed, failed ids)}."""
    out = {}
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "build"
        shutil.copytree(dest, work)
        for name, script in (("signup", HIDDEN / "signup" / "tests" / "checks.py"), ("domains", ALL3 / "checks.py")):
            run = subprocess.run([sys.executable, str(script), str(work), "--jobs", "2"],
                                 capture_output=True, text=True, timeout=1800)
            try:
                doc = json.loads(run.stdout)
                out[name] = (len(doc["passed"]), doc["failed"])
            except (ValueError, KeyError):
                out[name] = (0, ["unreadable output: " + (run.stdout + run.stderr)[-600:]])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--check-only", action="store_true")
    a = ap.parse_args()
    if not a.check_only:
        build(GOOD)
        print(f"built {GOOD.relative_to(ROOT)}")
    bad = audit(GOOD)
    for line in bad:
        print("LEFT:", line)
    ok = not bad
    if a.check or a.check_only:
        got = check(GOOD)
        print(json.dumps(got))
        ok = ok and got["signup"] == (46, []) and got["domains"] == (50, [])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
