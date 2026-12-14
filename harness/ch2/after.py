#!/usr/bin/env python3
"""After the build: three arms that each add one step once the code exists.

usage: after.py                 runs every arm three times under the spending cap
       after.py only <arm>...   runs the named arms three times
       after.py <arm> <rep>     one build
       after.py report          prints the per-arm table from the run folders (free)

Every arm builds from the panel's answers (run 0013-s1-panel-strict-r2) with the same builder and the
same hidden checks as the `panel` builds (runs 0039 to 0041), which are the baseline. The build is
scored before the step and again after it, so a decision the step broke shows up.

  selfcheck     the builder goes through the client's answers one by one and fixes what its build
                does not do. The `verify` step, from the panel's answers. No new information.
  reviewfix     a separate reviewer reads the code under two briefs: code quality against
                STANDARDS.md, and what the build does in the cases nobody asked about. The builder
                then fixes everything the reviewer listed.
  reviewclient  the same review. Each behaviour finding is put to the client as "in this case it
                does X, is that right?". The builder changes behaviour only where the client
                corrected it. Code-quality findings are fixed as in reviewfix, so the two arms
                differ only in who decides the behaviour findings.

The reviewer sees the request, the contract, the client's answers, STANDARDS.md and the code. It never
sees the decisions or the checks, and it has no file access: the code is pasted into its prompt.

The client is the strict answerer under the draft arm's rule: it may correct what is shown and may
not add anything. In reviewfix the client also reads the behaviour findings, for measurement only:
its replies go to `extra.json` and never reach the builder."""
import json, sys
import common as c
import answerer, close, stage1, stage2

SOURCE = close.PANEL_SOURCE
ARMS = ["selfcheck", "reviewfix", "reviewclient"]
MISSED = ["A3", "C2", "C3", "C10", "C13", "E2", "E6", "E7", "S1", "S2", "S3", "S4"]
QUALITY, BEHAVIOUR = 15, 20

HEAD = """You are reviewing a small service a developer has just built for a client. Below are the
client's request, the HTTP contract, the questions put to the client before the build with their
answers, and the code.
"""

TAIL = """
# REQUEST

{request}

# CONTRACT

{contract}

{transcript}
{standards}
# CODE

{code}

Reply with only a JSON array of {shape}."""

QUALITY_BRIEF = HEAD + """
Your brief is code quality. STANDARDS.md below is how this client wants any software built for them.
List where the code falls short of it, and anything else about how the code is written that a
careful reviewer would send back: long functions, duplication, unnamed values, unclear names, errors
swallowed. Each finding names the file and the function and says what to change. Do not comment on
what the service does, only on how it is written. At most {limit} findings, the most important first.
""" + TAIL

BEHAVIOUR_BRIEF = HEAD + """
Your brief is one question: what happens in the cases nobody asked about? Leave aside everything the
client's answers settle. Read the code for the situations the request and the answers never mention:
the awkward orderings, the second attempt, the person who is not who the code assumes, the thing that
fails halfway, the setting that is missing, the moment just before or after a deadline. For each,
work out from the code what the service does today.

Each finding is an object with three strings:
  "case"   the situation, in the client's words, specific enough that the client could picture it
  "does"   what the service does in that case today, as the code is written
  "should" what you think it should do instead
Only list cases where you would change something. Not code style. At most {limit} findings, the ones
the client would care about most first.
""" + TAIL

CLIENT = """The service has been built. A reviewer read the code and listed what it does in some
situations nobody asked you about. Each line below is one of them. Read each one as the client.

- If what it does is what you want, reply exactly "Right."
- If the note and the record do not settle it, reply exactly "Don't mind."
- If it goes against a decision in your record, correct it: say what you want instead, for that
  decision only, in one to three plain sentences, with the name from the names table if it has one.
- Each line names a situation, so a "case" decision about that situation may be given.
- Never add anything the line is not about. Each reply is judged by its own line alone.

What the service does:

"""

FIX_ALL = ("REVIEW.md holds what a reviewer found in your build: how the code is written, and what it does "
           "in cases nobody asked about, with what the reviewer thinks it should do instead. Fix every "
           "finding. " + stage2.DONE)
FIX_CLIENT = ("REVIEW.md holds what a reviewer found in your build. Fix every code-quality finding. The "
              "behaviour findings were put to the client: change behaviour only where the client "
              "corrected it, and do exactly what the client said. Where the client said \"Right.\" or "
              "\"Don't mind.\", leave the behaviour as it is. " + stage2.DONE)


def passing(work):
    results = stage2.score(work).get("results", {})
    return sorted(d for d in c.NON_DEFAULT if results.get(d, {}).get("ok"))


def code_text(work):
    """Every Python file in the build, tests included: the reviewer reads them, the hidden checks are not there."""
    parts = []
    for p in sorted(work.rglob("*.py")):
        if "__pycache__" in p.parts or ".git" in p.parts:
            continue
        parts.append(f"## {p.relative_to(work)}\n\n```python\n{p.read_text(errors='ignore')}\n```")
    return "\n\n".join(parts)[:150000]


def clean(value):
    out = []
    for item in value or []:
        if isinstance(item, dict) and all(str(item.get(k, "")).strip() for k in ("case", "does", "should")):
            out.append({k: " ".join(str(item[k]).split()) for k in ("case", "does", "should")})
    return out[:BEHAVIOUR]


def shown(f):
    return f"In this case: {f['case']} It does this: {f['does']} Is that right?"


def kind_of(reply):
    r = reply.strip().rstrip(".").lower().replace("’", "'")
    return "fine" if r == "right" else "no_view" if r == "don't mind" else "wrong"


def review(work, rows, calls, label):
    common = {"request": (c.FACING / "REQUEST.md").read_text(), "contract": (c.FACING / "CONTRACT.md").read_text(),
              "transcript": stage1.transcript_md(rows), "code": code_text(work)}
    standards = "\n# STANDARDS.md\n\n" + (c.FACING.parent / "STANDARDS.md").read_text() + "\n"
    value, recs = c.ask_json(QUALITY_BRIEF.format(limit=QUALITY, standards=standards, shape="strings", **common),
                             stage1.ASKER, what=f"{label}-review-quality")
    calls += recs
    quality = stage1.strings(value, QUALITY)
    value, recs = c.ask_json(BEHAVIOUR_BRIEF.format(limit=BEHAVIOUR, standards="", shape="objects", **common),
                             stage1.ASKER, what=f"{label}-review-behaviour")
    calls += recs
    return quality, clean(value)


def client(findings, rows, calls, label):
    if not findings:
        return []
    earlier = "Earlier in this conversation you were asked and answered:\n\n" + "\n\n".join(
        f"Q: {r['q']}\nA: {r['a']}" for r in rows) + "\n\n"
    lines = [shown(f) for f in findings]
    value, recs = c.ask_json(earlier + CLIENT + answerer.numbered(lines), answerer.MODEL,
                             answerer.system("strict"), f"{label}-client", budget="4")
    calls += recs
    replies = ["Don't mind."] * len(lines)
    for item in value or []:
        if isinstance(item, dict) and isinstance(item.get("n"), int) and 1 <= item["n"] <= len(lines):
            replies[item["n"] - 1] = str(item.get("answer", "")) or "Don't mind."
    return close.marked(list(zip(lines, replies)), 3, len(rows), calls, label)


def step(to_client):
    def between(work, rows, calls, label):
        before = passing(work)
        quality, behaviour = review(work, rows, calls, label)
        new = client(behaviour, rows, calls, label)
        kinds = [kind_of(r["a"]) for r in new]
        doc = ["# Review of the build", "", "## How the code is written", ""]
        doc += [f"{i}. {q}" for i, q in enumerate(quality, 1)] or ["Nothing."]
        doc += ["", "## What it does in cases nobody asked about", ""]
        for i, f in enumerate(behaviour, 1):
            doc += [f"**{i}.** {f['case']}", "", f"It does this today: {f['does']}", ""]
            doc += [f"**Client:** {new[i - 1]['a']}", ""] if to_client else [f"It should do this: {f['should']}", ""]
        record = {
            "matched_before_step": len(before), "matched_ids_before_step": before,
            "quality_findings": len(quality), "behaviour_findings": len(behaviour),
            "client_said_wrong": kinds.count("wrong"), "already_fine": kinds.count("fine"),
            "client_did_not_care": kinds.count("no_view"), "client_replies_reached_builder": to_client,
            "words_for_client": sum(len(r["q"].split()) for r in new),
            "revealed": sorted({i for r in new for i in r["revealed"]}),
            "findings": [dict(f, client=r["a"], kind=k, revealed=r["revealed"]) for f, r, k in zip(behaviour, new, kinds)],
            "quality": quality}
        # Only what reached the builder counts as asked of the client.
        return (rows + new if to_client else rows), {"REVIEW.md": "\n".join(doc) + "\n"}, record, \
            (FIX_CLIENT if to_client else FIX_ALL)
    return between


def selfcheck(work, rows, calls, label):
    before = passing(work)
    return rows, {}, {"matched_before_step": len(before), "matched_ids_before_step": before}, close.VERIFY


EXTRA = {
    "selfcheck": {"what": "One step added to the `panel` builds: after building, the builder checked its build against "
                  "the client's answers one by one. No new information (`extra.json`).", "between": selfcheck,
                  "step_prompt": close.VERIFY},
    "reviewfix": {"what": "One step added to the `panel` builds: a reviewer read the code under two briefs and the builder "
                  "fixed every finding. The client's replies in `extra.json` are for measurement and never reached the "
                  "builder (`extra.json`, `build/REVIEW.md`).", "between": step(False),
                  "quality_brief": QUALITY_BRIEF, "behaviour_brief": BEHAVIOUR_BRIEF, "client_prompt": CLIENT,
                  "step_prompt": FIX_ALL},
    "reviewclient": {"what": "One step added to the `panel` builds: a reviewer read the code under two briefs, the client "
                     "read each behaviour finding, and the builder changed behaviour only where the client corrected it "
                     "(`extra.json`, `rows.json`, `build/REVIEW.md`).", "between": step(True),
                     "quality_brief": QUALITY_BRIEF, "behaviour_brief": BEHAVIOUR_BRIEF, "client_prompt": CLIENT,
                     "step_prompt": FIX_CLIENT},
}


def run(arm, rep):
    return stage2.run(arm, rep, SOURCE, extra=EXTRA[arm])


def report():
    """One row per build and a mean per arm, read from the run folders. The `panel` builds are the baseline."""
    lines = ["| build | matched of 40 | before the step | of the missed twelve | broken by the step | findings (behaviour / quality) "
             "| client: wrong / already fine / did not care | judge of 20 | code lines | cost |", "|---|---|---|---|---|---|---|---|---|---|"]
    for arm in ["panel"] + ARMS:
        got = []
        for folder in sorted(c.RUNS.glob(f"*-s2-{arm}-r*")):
            if not (folder / "summary.json").exists():
                continue
            s = json.loads((folder / "summary.json").read_text())
            e = json.loads((folder / "extra.json").read_text()) if (folder / "extra.json").exists() else {}
            after = set(s["matched_ids"]) & set(c.NON_DEFAULT)
            before = e.get("matched_ids_before_step")
            broken = sorted(set(before) - after) if before is not None else None
            judge = s.get("judge")
            judge = sum(v for v in judge.values() if isinstance(v, (int, float))) if isinstance(judge, dict) else ""
            got.append(len(after))
            lines.append("| " + " | ".join(str(x) for x in [
                s["run"], len(after), e.get("matched_before_step", ""), len(after & set(MISSED)),
                "" if broken is None else (", ".join(broken) or "none"),
                f"{e['behaviour_findings']} / {e['quality_findings']}" if "behaviour_findings" in e else "",
                f"{e['client_said_wrong']} / {e['already_fine']} / {e['client_did_not_care']}" if "client_said_wrong" in e else "",
                judge, s.get("code_lines", ""), f"${s.get('cost_usd', 0):.2f}"]) + " |")
        if got:
            lines.append(f"| **{arm} mean** | **{sum(got) / len(got):.1f}** | | | | | | | | |")
    return "\n".join(lines)


def main():
    import os, subprocess
    import overnight as o
    import summary
    if sys.argv[1:] == ["report"]:
        print(report())
        return
    if len(sys.argv) == 3 and sys.argv[1] != "only":
        s = run(sys.argv[1], int(sys.argv[2]))
        print(json.dumps({k: v for k, v in s.items() if k not in ("sessions", "matched_ids", "asked_ids")}))
        return
    subprocess.Popen(["caffeinate", "-i", "-s", "-w", str(os.getpid())])
    if o.STATUS.exists():
        o.notes += [ln[2:] for ln in o.STATUS.read_text().splitlines() if ln.startswith("- ")]
    o.say(f"after-the-build arms started at commit {c.frozen_commit()[:10]}; cap ${c.CAP:.0f}, spent ${c.spent():.2f}")
    est = {"selfcheck": 2.0, "reviewfix": 3.0, "reviewclient": 2.8}
    try:
        for arm in (sys.argv[2:] if sys.argv[1:2] == ["only"] else ARMS):
            o.many([(f"build {arm} r{r}", est[arm], lambda arm=arm, r=r: run(arm, r)) for r in (1, 2, 3)])
    finally:
        (c.RUNS / "SUMMARY.md").write_text(summary.build(3))
        (c.RUNS / "AFTER.md").write_text("# After the build: selfcheck, reviewfix, reviewclient\n\n" + report() + "\n")
        o.say(f"after-the-build arms finished; spent ${c.spent():.2f}")
        with c.locked():
            c.sh("git", "add", "--", str(c.RUNS / "SUMMARY.md"), str(c.RUNS / "AFTER.md"), str(o.STATUS))
            c.sh("git", "-c", "user.name=bench", "-c", "user.email=bench@example.invalid", "commit", "-qm",
                 "ch2: after-the-build arms, summary and status", "--", str(c.RUNS / "SUMMARY.md"),
                 str(c.RUNS / "AFTER.md"), str(o.STATUS))


if __name__ == "__main__":
    sys.exit(main())
