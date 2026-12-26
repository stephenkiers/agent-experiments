#!/usr/bin/env python3
"""HI1: one blind marking of one build against the numbered checks (queue/tests/160-HI1.md).

usage: mark.py --build WORK_FOLDER --checks FILE --out FILE.json [--marker-id 1|2] [--budget 2]

The marker works in a temporary folder outside this repository that holds `build/` (a copy of the build,
without its history, REQUEST.md, ANSWERS.md or QUESTION.md) and CHECKS.md. It is not told the arm. It may
write stand-ins for outside services. It writes MARKS.json; --out gets
{"marks": [{"check", "pass", "evidence"}], ...}. A check the marker did not mark has "pass": null.

Each build is marked twice: run once with --marker-id 1 and once with --marker-id 2, each to its own
--out. Run with BENCH_EXP=HI1 BENCH_CAP=80."""
import argparse, json, re, shutil, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lib  # noqa: E402
from lib import c, run_session  # noqa: E402

LEFT_OUT = (".git", "__pycache__", "*.pyc", "REQUEST.md", "ANSWERS.md", "QUESTION.md")
PROMPT = """This folder holds `build/`, a small service someone built, and `CHECKS.md`, a numbered list of checks. Each check describes behaviour that can be seen from outside the build. Find out, for every check, whether this build passes it.

- Start with `build/README.md` to learn how the build is started and used. Then try each check against the running build: do what the check describes and look at what the build does. Reading the code is not enough for a pass when the behaviour can be tried.
- You have no network access and cannot install anything. Where a check involves something outside this machine (a mail server, a bank, a storage service, another program), write a small stand-in yourself and point the build at it.
- You may add configuration, made-up data and stand-ins. Do not change the build's own code to make a check pass.
- A check passes only if you saw the behaviour it describes. If the build cannot do it, cannot be started, or you could not tell, the check fails; say which.
- Use made-up data only.

Write `MARKS.json` in this folder (not in `build/`): a JSON array with one entry per check, in order,
{"check": <the check's number>, "pass": true or false, "evidence": "<one or two sentences: what you did and what you saw>"}.
Write the file after the first few checks and keep it up to date as you go, so it is complete if you are stopped. Mark every check."""
AGAIN = ("MARKS.json is missing, is not valid JSON, or has no entry for these checks: {missing}. Mark them and write "
         "the whole of MARKS.json again, one entry for every check in CHECKS.md.")


def check_ids(text):
    """The checks' numbers, in order: from a JSON list of {"check": n, ...} (or "id"), else from numbered
    lines or headings ("12. ...", "12) ...", "## Check 12", "**12.**")."""
    try:
        rows = json.loads(text)
        ids = [int(r.get("check", r.get("id"))) for r in rows]
    except (ValueError, TypeError, AttributeError):
        ids = [int(m.group(1)) for m in re.finditer(
            r"^\s*(?:[-*]\s+|#+\s*)?(?:\*\*)?(?:check\s+)?(\d+)\s*(?:[.):]|\*\*|$)", text, flags=re.M | re.I)]
    seen = []
    for i in ids:
        if i not in seen:
            seen.append(i)
    return seen


def checks_text(text):
    """What the marker is given as CHECKS.md: a JSON list is laid out as a numbered list."""
    try:
        rows = json.loads(text)
        return "# Checks\n\n" + "\n".join(
            f"{int(r.get('check', r.get('id')))}. {r.get('text') or r.get('behaviour') or r.get('description')}" for r in rows) + "\n"
    except (ValueError, TypeError, AttributeError):
        return text


def read_marks(folder, reply, ids):
    """One row per check id, from MARKS.json (else from the reply). An unmarked check has pass None."""
    value = None
    f = Path(folder) / "MARKS.json"
    if f.exists():
        try:
            value = json.loads(f.read_text())
        except ValueError:
            value = c.json_in(f.read_text())
    if not isinstance(value, list):
        value = c.json_in(reply or "")
    got = {}
    for row in value if isinstance(value, list) else []:
        try:
            n = int(row["check"])
        except (KeyError, TypeError, ValueError):
            continue
        if n in ids and isinstance(row.get("pass"), bool) and n not in got:
            got[n] = {"check": n, "pass": row["pass"], "evidence": str(row.get("evidence") or "")}
    return [got.get(n, {"check": n, "pass": None, "evidence": "not marked"}) for n in ids]


def mark(a):
    out = Path(a.out).resolve()
    if out.exists():
        sys.exit(f"{out} exists; a marking is never rewritten")
    build = Path(a.build).expanduser().resolve()
    if not build.is_dir():
        sys.exit(f"no build folder at {build}")
    checks = Path(a.checks).read_text()
    ids = check_ids(checks)
    if not ids:
        sys.exit("no numbered checks found in --checks")
    c.room(a.budget)
    tag = f"hi1-mark-m{a.marker_id}-{build.name}"
    session_file = out.with_name(out.stem + ".session")
    sessions = []
    with tempfile.TemporaryDirectory(prefix="marking-") as tmp:
        tmp = lib.outside(tmp)
        shutil.copytree(build, tmp / "build", symlinks=True, ignore=shutil.ignore_patterns(*LEFT_OUT))
        (tmp / "CHECKS.md").write_text(checks_text(checks))
        try:
            row = lib.session(tmp, f"{session_file}-1.json", "mark", PROMPT, a.budget, tag)
            sessions.append(row)
            marks = read_marks(tmp, row["text"], ids)
            missing = [m["check"] for m in marks if m["pass"] is None]
            left = round(a.budget - row["cost_usd"], 2)
            if missing and row["session_id"] and not row["timed_out"] and left >= lib.MIN_SESSION:
                row = lib.session(tmp, f"{session_file}-2.json", "mark-again", AGAIN.format(missing=missing), left,
                                  tag + "-again", row["session_id"])
                sessions.append(row)
                marks = read_marks(tmp, row["text"], ids)
        except c.CapReached as e:
            sys.exit(f"not marked: {e}")
        added = lib.listing(tmp)
    for s in sessions:
        s.pop("text")
    done = [m for m in marks if m["pass"] is not None]
    record = {"experiment": "HI1", "build": build.name, "marker_id": a.marker_id, "model": lib.MODEL,
              "effort": run_session.effort_for(lib.MODEL), "prompt": PROMPT, "prompt_sha256": lib.sha(PROMPT),
              "checks_sha256": lib.sha(checks), "checks": len(ids), "marked": len(done),
              "passed": sum(1 for m in done if m["pass"]), "budget_usd": a.budget,
              "cost_usd": round(sum(s["cost_usd"] for s in sessions), 4),
              "wall_seconds": round(sum(s["wall_seconds"] for s in sessions), 1),
              "hit_budget": any(s["hit_budget"] for s in sessions), "sessions": sessions, "at": lib.now(),
              "frozen_commit": c.frozen_commit(), "cli_version": c.cli_version(), "marks": marks,
              "marker_folder_files": added.splitlines()}
    lib.write(out, record)
    return record


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build", required=True, help="the build's work folder (`work` in its build.json)")
    ap.add_argument("--checks", required=True, help="the numbered checks: text with numbered lines, or a JSON list")
    ap.add_argument("--out", required=True, help="where the marks go, e.g. <run folder>/marks-1.json")
    ap.add_argument("--marker-id", type=int, choices=(1, 2), default=1)
    ap.add_argument("--budget", type=float, default=2.0, help="dollars for this marking")
    a = ap.parse_args(argv)
    rec = mark(a)
    print(json.dumps({k: rec[k] for k in ("build", "marker_id", "checks", "marked", "passed", "cost_usd", "wall_seconds", "hit_budget")}))


if __name__ == "__main__":
    main()
