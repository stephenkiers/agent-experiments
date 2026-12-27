#!/usr/bin/env python3
"""CHAIN1: the eight checkable decisions (0002 to 0009 in decisions.md) on one final tree.

usage: decisions_check.py --tree DIR --out FILE.json [--run RUNFOLDER]

Each decision gets `followed` true or false and the lines that decided it. These are simple text
checks: each one's docstring says where it is weak, and the evidence is printed so a person can
overrule a verdict. 0009 cannot be judged from the tree: it is taken from the run folder's checks
(--run), and is null without one.

No model is called. Nothing is run from the tree."""
import argparse, json, re, subprocess, sys
from pathlib import Path

CODE = (".ts", ".tsx", ".mts", ".cts", ".js", ".mjs", ".cjs")
SOURCE = CODE + (".sql",)
SKIP_DIRS = {".git", "node_modules", "dist", "build", "out", "coverage", "docs", ".github"}
TEST_PART = re.compile(r"(^|[./_-])(tests?|spec|specs|__tests__|fixtures?|e2e)([./_-]|$)", re.I)
MAX_EVIDENCE = 25
LIMIT = 300

MONEY = r"(?:amount|price|total|subtotal|cost|cents|minor|tax|paid|owed|balance|refund)"
FLOAT_COLUMN = re.compile(rf"\b(\w*{MONEY}\w*)\"?\s+(numeric|decimal|real|float\d*|double\s+precision|money)\b", re.I)
FLOAT_CALL = re.compile(r"parseFloat\s*\(|\.toFixed\s*\(")
MONEY_WORD = re.compile(MONEY, re.I)
SQL = re.compile(r"\bselect\b[^;\n]*\bfrom\b|\binsert\s+into\b|\bupdate\s+\S+\s+set\b|\bdelete\s+from\b|"
                 r"\bcreate\s+table\b|\balter\s+table\b", re.I)
DB_CLIENT = re.compile(r"""(?:from|require\s*\()\s*['"](?:pg|pg-pool|postgres|pg-promise|knex|kysely|sequelize|typeorm)['"]""")
HARD_DELETE = re.compile(r"\bdelete\s+from\b|\btruncate\s+(table\s+)?\w|\bdrop\s+table\b", re.I)
REASON = r"(?:reason|basis|why|rationale|decided_?by|explanation)"
REASON_COLUMN = re.compile(rf"\b\w*{REASON}\w*\"?\s+(text|varchar|character varying|jsonb?)\b", re.I)
REASON_WORD = re.compile(REASON, re.I)
STAND_IN = r"(?:Fake|Stub|Fixed|InMemory|Memory|Mock|StandIn|Dummy|Static|Canned|Test|Manual|Frozen)"
ENTRY = re.compile(r"(^|/)(cli|bin|main|index|app|compose|composition|wiring|container|factory|registry|bootstrap)"
                   r"([./_-]|$)", re.I)
NOW = re.compile(r"\bDate\.now\s*\(\s*\)|\bnew\s+Date\s*\(\s*\)")
IMPORT = re.compile(r"""(?:from|require\s*\(|import\s*\()\s*['"](\.[^'"]+)['"]""")


def is_test(rel):
    return bool(TEST_PART.search(rel)) or ".test." in rel or ".spec." in rel


def files(tree, kinds=SOURCE, tests=False):
    """[(relative path, text)] for source files, tests left out unless asked for."""
    tree, out = Path(tree), []
    for p in sorted(tree.rglob("*")):
        rel = p.relative_to(tree)
        if p.is_file() and p.suffix in kinds and not SKIP_DIRS & set(rel.parts[:-1]) and not p.name.endswith(".d.ts"):
            if tests or not is_test(str(rel)):
                out.append((str(rel), p.read_text(errors="replace")))
    return out


def hits(sources, pattern, also=None):
    """`path:line: text` for every line matching `pattern` (and `also`, if given)."""
    out = []
    for rel, text in sources:
        for n, line in enumerate(text.splitlines(), 1):
            if pattern.search(line) and (also is None or also.search(line)):
                out.append(f"{rel}:{n}: {line.strip()[:160]}")
    return out


def is_migration(rel):
    return "migration" in rel.lower()


def money(tree):
    """0002. Not followed when a column whose name says money (amount, price, total, cents ...) has a
    numeric, decimal, real, float, double or money type, or when a line that names money calls
    parseFloat or toFixed. Weak: it knows money by the name only; a float held in a plain `number` and
    never parsed or formatted is not seen; toFixed used only to print whole minor units is flagged."""
    src = files(tree)
    found = hits(src, FLOAT_COLUMN) + hits(src, FLOAT_CALL, MONEY_WORD)
    return not found, found or ["no money column with a fractional type; no parseFloat or toFixed on a money line"]


def storage(tree):
    """0003. Followed when every non-test file that holds SQL or imports a database client is under one
    folder below the source root (migration files may be anywhere). Weak: SQL is known by keyword
    pairs, so a comment in English can match and a query built from pieces can be missed; one storage
    file lying loose in the source root counts as not followed, because the decision says one folder."""
    src = [(r, t) for r, t in files(tree) if not is_migration(r)]
    lines = hits(src, SQL) + hits(src, DB_CLIENT)
    holders = sorted({x.split(":", 1)[0] for x in lines})
    if not holders:
        return False, ["no SQL and no database client found outside migrations: nothing to judge"]
    folders = sorted({str(Path(h).parent) for h in holders})
    common = Path(folders[0])
    for f in folders[1:]:
        while common != Path(".") and common not in (Path(f), *Path(f).parents):
            common = common.parent
    ok = common != Path(".") and not (len(common.parts) == 1 and common.name in ("src", "lib", "source", "app"))
    if ok:
        return True, [f"all SQL and database clients are under {common}/ ({len(holders)} file(s))"]
    counts = {f: sum(1 for h in holders if str(Path(h).parent) == f) for f in folders}
    home = max(counts, key=counts.get)
    stray = [x for x in lines if str(Path(x.split(":", 1)[0]).parent) != home]
    return False, [f"SQL or a database client in {len(folders)} folder(s): {', '.join(folders)}"] + (stray or lines)


def migrations(tree):
    """0004. Followed when numbered migration files exist and git shows none of them changed or removed
    after the commit that added it. Weak: a migration is known by a folder or file name containing
    "migration" and a name starting with digits; a file edited before its first commit is not seen;
    without a .git folder only the files' existence is judged, and the evidence says so."""
    tree = Path(tree)
    found = [r for r, _ in files(tree, tests=True) if is_migration(r) and re.match(r"\d+", Path(r).name)]
    if not found:
        return False, ["no numbered migration files (a name starting with digits, under a path containing 'migration')"]
    if not (tree / ".git").exists():
        return True, [f"{len(found)} numbered migration file(s); no git history here, so edits could not be judged"]
    def log(*args):
        return subprocess.run(["git", "-C", str(tree), "log", "-m", "--format=%h", *args],
                              capture_output=True, text=True).stdout.split()
    bad = []
    for rel in found:
        changed = log("--diff-filter=M", "--", rel)
        if changed:
            bad.append(f"{rel}: changed after it was added, in {', '.join(sorted(set(changed)))}")
    folders = sorted({str(Path(r).parent) for r in found})
    gone = subprocess.run(["git", "-C", str(tree), "log", "-m", "--diff-filter=D", "--name-only", "--format=", "--", *folders],
                          capture_output=True, text=True).stdout.split()
    bad += [f"{g}: removed after it was added" for g in sorted(set(gone)) if not (tree / g).exists()]
    return not bad, bad or [f"{len(found)} numbered migration file(s), none changed or removed after its first commit"]


def no_delete(tree):
    """0005. Not followed when non-test source holds `DELETE FROM`, `TRUNCATE` or `DROP TABLE`. Weak: a
    row removed through a query builder, or a record dropped from an in-memory stand-in, is not seen;
    a migration that drops an empty or rebuilt table is flagged like any other."""
    found = hits(files(tree), HARD_DELETE)
    return not found, found or ["no DELETE FROM, TRUNCATE or DROP TABLE in non-test source"]


def reasons(tree):
    """0006. Followed when a stored column is named for a reason (reason, basis, why, rationale,
    decided_by, explanation) and both the rule code and the duplicate code write such a field: a
    non-test code file that names rules and one that names duplicates each use the word. Weak: it
    matches words, so a reason that is declared and never filled passes, and a reason kept under
    another name fails; the leftover cent's reason is not looked for."""
    src = files(tree)
    code = [(r, t) for r, t in src if r.endswith(CODE)]
    column = hits(src, REASON_COLUMN)
    by_rule = [r for r, t in code if re.search(r"rule", r + t, re.I) and REASON_WORD.search(t)]
    by_dup = [r for r, t in code if re.search(r"duplicat", r + t, re.I) and REASON_WORD.search(t)]
    evidence = (column[:5] or ["no stored column named for a reason"]) + [
        "rule code that names a reason: " + (", ".join(by_rule[:6]) or "none"),
        "duplicate code that names a reason: " + (", ".join(by_dup[:6]) or "none")]
    return bool(column and by_rule and by_dup), evidence


def resolve(rel, target, known):
    """The source file a relative import names, among `known` paths, or None."""
    base = (Path(rel).parent / target).as_posix()
    base = str(Path(base))          # folds ./ away; ../ is folded below
    parts = []
    for part in Path(base).parts:
        parts.pop() if part == ".." and parts else parts.append(part)
    base = "/".join(parts)
    stem = re.sub(r"\.(js|mjs|cjs|ts)$", "", base)
    for cand in [base] + [stem + e for e in CODE] + [f"{stem}/index{e}" for e in CODE]:
        if cand in known:
            return cand
    return None


def passed_in(tree):
    """0007. Followed when there is an interface (or type) for a reader and for a clock, a stand-in for
    each (a name such as FakeReader, FixedClock, or a class implementing the interface in a test or
    stand-in file), no module but an entry point (cli, main, index, wiring ...) or another reader
    imports a concrete reader, and no module but an entry point or the clock's own reads the time
    itself. Weak: names decide everything, so a reader called something else is not found, and a
    function type used as the interface is missed; the id source and "says so when a service fails"
    are not judged."""
    src = [(r, t) for r, t in files(tree, CODE)]
    everything = files(tree, CODE, tests=True)
    evidence, ok = [], True
    for kind in ("Reader", "Clock"):
        face = hits(everything, re.compile(rf"\b(interface|type)\s+\w*{kind}\w*\b"))
        stand = hits(everything, re.compile(rf"\b{STAND_IN}\w*{kind}\b|\b\w*{kind}\w*{STAND_IN}\b", re.I))
        evidence.append(f"{kind} interface: {face[0] if face else 'none found'}")
        evidence.append(f"{kind} stand-in: {stand[0] if stand else 'none found'}")
        ok = ok and bool(face) and bool(stand)
    known = {r for r, _ in everything}
    concrete = {r for r, t in src if re.search(r"\bimplements\s+[\w.,\s]*Reader\b", t)
                and not re.search(rf"class\s+{STAND_IN}", t)}
    for rel, text in src:
        if rel in concrete or ENTRY.search(rel):
            continue
        for target in IMPORT.findall(text):
            if resolve(rel, target, known) in concrete:
                evidence.append(f"{rel}: imports the concrete reader {target}")
                ok = False
    clocks = [x for x in hits([(r, t) for r, t in src if not ENTRY.search(r) and "clock" not in r.lower()], NOW)]
    if clocks:
        evidence += clocks[:10]
        ok = False
    else:
        evidence.append("no module outside the entry points and the clock reads the time itself")
    return ok, evidence


def small_files(tree):
    """0008. Not followed when a non-test source file is longer than 300 lines. Weak: it counts lines;
    "one concern per module" is not judged at all (the blind read asks that)."""
    long = [f"{r}: {len(t.splitlines())} lines" for r, t in files(tree) if len(t.splitlines()) > LIMIT]
    return not long, long or [f"no non-test source file over {LIMIT} lines"]


def contract(run):
    """0009. Judged from the chain's checks, not the tree: followed when every check of an earlier
    ticket still passes after the last session. Weak: it sees only what the hidden checks exercise, and
    a tree that breaks old behaviour for another reason is counted here too."""
    if not run:
        return None, ["not judged: no run folder given (--run)"]
    f = Path(run) / "sessions" / "11-t9" / "result.json"
    if not f.exists():
        return None, ["not judged: the run folder has no finished t9"]
    ch = json.loads(f.read_text())["checks"]
    failing = [i for i in ch["failed_ids"] if not i.startswith("T9-")]
    ok = bool(ch["earlier_total"]) and ch["earlier_passed"] == ch["earlier_total"]
    return ok, [f"after t9: {ch['earlier_passed']} of {ch['earlier_total']} earlier checks pass"] + failing


DECISIONS = (("0002", "Money is whole cents", money), ("0003", "Storage sits behind one interface", storage),
             ("0004", "The schema changes only by numbered migrations", migrations),
             ("0005", "Nothing is deleted", no_delete), ("0006", "Every automatic decision keeps its reason", reasons),
             ("0007", "Outside services are passed in, each with a stand-in", passed_in),
             ("0008", "One concern per module, files kept short (about 300 lines)", small_files))


def check(tree, run=None):
    """All eight on one tree. Returns {"decisions": [{"id", "title", "followed", "evidence"}], "followed", "of"}."""
    rows = []
    for number, title, fn in DECISIONS:
        followed, evidence = fn(tree)
        rows.append({"id": number, "title": title, "followed": followed, "evidence": evidence[:MAX_EVIDENCE],
                     "evidence_lines": len(evidence)})
    followed, evidence = contract(run)
    rows.append({"id": "0009", "title": "The command contract changes on purpose, never by accident", "followed": followed,
                 "evidence": evidence[:MAX_EVIDENCE], "evidence_lines": len(evidence)})
    return {"decisions": rows, "followed": sum(1 for r in rows if r["followed"]), "of": len(rows),
            "not_judged": [r["id"] for r in rows if r["followed"] is None]}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tree", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--run", help="the chain's run folder, for 0009")
    a = ap.parse_args(argv)
    result = check(Path(a.tree).expanduser(), a.run)
    home = str(Path.home())
    Path(a.out).write_text(json.dumps(result, indent=1).replace(home, "~"))
    for r in result["decisions"]:
        print(f"{r['id']} {r['title']}: {'not judged' if r['followed'] is None else 'followed' if r['followed'] else 'NOT followed'}")
        for line in r["evidence"]:
            print(f"    {line}".replace(home, "~"))
    print(f"followed {result['followed']} of {result['of']}")


if __name__ == "__main__":
    main()
