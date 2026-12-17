"""Fake model calls and fake checks, so the whole harness can be exercised with no model and no spend.

BENCH_STUB=1 makes `common` install these in place of the `claude -p` calls (`install`) and makes
`scoring.run_checks` ask `fake_checks` instead of running a check script. Replies are deterministic from
the prompt text, so a run is repeatable. Every fake call reports a small cost so the spend ledger, the
reservations and the caps are exercised for real. Nothing here is used when BENCH_STUB is unset."""
import hashlib, json, os, re
from pathlib import Path

ASK_COST = float(os.environ.get("BENCH_STUB_ASK_COST", "0.01"))
BUILD_COST = float(os.environ.get("BENCH_STUB_BUILD_COST", "0.40"))


def _h(*parts):
    return int(hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest(), 16)


def _result(text, cost, **extra):
    return {"type": "result", "result": text, "total_cost_usd": cost, "num_turns": 1, "session_id": "stub-session",
            "usage": {"input_tokens": 100, "output_tokens": 50}, "modelUsage": {"stub": {}}, **extra}


def _ids():
    import common as c
    return [i for i in c.NON_DEFAULT if i not in c.CROSS] + list(c.CROSS)


def reply_for(prompt, system=""):
    """The fake model's text for one no-tool call, chosen from what the prompt says."""
    import common as c
    if prompt.startswith("The decisions:"):        # the marker
        items = re.findall(r"^(\d+)\. QUESTION: (.*)$", prompt, flags=re.M)
        tests = {}
        tests_file = c.HIDDEN / (c.SPEC or {}).get("answerer_tests", "answerer_tests.json")
        if tests_file.exists():
            tests = {t["q"]: t for t in json.loads(tests_file.read_text())}
        out = []
        for n, q in items:
            if q in tests:
                got = list(tests[q].get("must", []))
            else:
                nd = [i for i in c.NON_DEFAULT]
                got = [nd[_h(q, k) % len(nd)] for k in range(1 + _h(q) % 2)] if nd else []
            out.append({"n": int(n), "asked": got, "revealed": got})
        return json.dumps(out)
    if prompt.startswith("The developer's questions:") or "The developer's questions:" in prompt:
        part = prompt.split("The developer's questions:", 1)[1]
        items = re.findall(r"^(\d+)\. (.*)$", part, flags=re.M)
        return json.dumps([{"n": int(n), "answer": f"Stub answer to: {q[:60]}"} for n, q in items])
    if "Developer 1:" in prompt:                    # the merge of several askers' lists
        lines = [x[2:].strip() for x in prompt.splitlines() if x.startswith("- ")]
        seen = []
        for q in lines:
            if q not in seen:
                seen.append(q)
        return json.dumps([{"q": q, "from": [1]} for q in seen[:int(os.environ.get("BENCH_STUB_QUESTIONS", "8"))]])
    if "# The request" in prompt:                    # an asker
        n = int(os.environ.get("BENCH_STUB_QUESTIONS", "8"))
        tag = _h(prompt) % 997
        return json.dumps([f"Stub question {k} ({tag}): what should happen in case {k}?" for k in range(1, n + 1)])
    return "[]"


def fake_quick(cmd, cwd):
    """Stands in for common.quick: (exit code, result event, stderr, wall seconds)."""
    prompt = cmd[2]
    system = cmd[cmd.index("--system-prompt") + 1] if "--system-prompt" in cmd else ""
    return 0, _result(reply_for(prompt, system), ASK_COST), "", 0.01


def fake_session(cmd, cwd):
    """Stands in for run_session.claude: a builder session writes a file; a judge returns scores."""
    tools = cmd[cmd.index("--tools") + 1] if "--tools" in cmd else ""
    if "Write" in tools:
        (Path(cwd) / "STUB_BUILD.txt").write_text("a stub builder was here\n")
        seed = _h(cmd[2])
        extra = {"num_turns": 10 + seed % 20, "usage": {"input_tokens": 50000 + seed % 1000, "output_tokens": 9000,
                                                        "cache_read_input_tokens": 120000}}
        r = _result("built", BUILD_COST, **extra)
        if os.environ.get("BENCH_STUB_HIT_BUDGET"):
            r["subtype"] = "error_max_budget_usd"
        return 0, r, "", 0.05
    scores = {"rules_apart": 3, "domain_words": 3, "small_parts": 3, "maintainable": 3, "reasons": {},
              "worst_thing": "x", "best_thing": "y"}
    return 0, _result(json.dumps(scores), ASK_COST), "", 0.01


def fake_checks(script, build, extra=()):
    """What a check script prints, without running one. Domain checks pass by how much the builder was told
    (ceiling most, floor least; a stubbed answer record in between), with one id that flips between runs;
    the base checks all pass (no regressions) unless BENCH_STUB_REGRESS names ids."""
    import common as c
    build = Path(build)
    run = int(os.environ.get("BENCH_SCORE_RUN_INDEX", "1"))
    only = None
    if "--only" in extra:
        only = set(extra[extra.index("--only") + 1].split(","))
    is_base = "signup" in str(script) or "tests" in Path(script).parts
    if is_base and (c.DOMAIN or "domains" in str(build)):
        names = ["contract"] + [f"{p}{i}" for p, n in (("F", 7), ("A", 7), ("S", 5), ("E", 7), ("C", 13)) for i in range(1, n + 1)] + \
                [f"D{i}" for i in range(1, 7)]
        broken = set(filter(None, os.environ.get("BENCH_STUB_REGRESS", "").split(",")))
        results = {n: {"ok": n not in broken, "why": "" if n not in broken else "stub regression", "seconds": 0.1}
                   for n in names if only is None or n in only}
    else:
        know = 0.9 if (build / "DECISIONS.md").exists() else 0.5 if (build / "ANSWERS.md").exists() else 0.3
        results = {"contract": {"ok": True, "why": "", "seconds": 0.1}}
        for i in c.ALL:
            ok = (_h("know", i, build.name) % 1000) / 1000 < know
            if i == c.ALL[0]:                       # one id that flips from run to run
                ok = run % 2 == 1
            why = "" if ok else "stub: the build did not do this"
            if i == c.ALL[-1] and run == 1 and not ok:
                why = "the server did not start in 20s"
            results[i] = {"ok": ok, "why": why, "seconds": 0.1}
        if only is not None:
            results = {k: v for k, v in results.items() if k in only}
            for k in results:                         # a retry of a slow start works
                if results[k]["why"].startswith("the server did not start"):
                    results[k] = {"ok": True, "why": "", "seconds": 0.1}
    return {"results": results, "passed": sorted(k for k, v in results.items() if v["ok"]),
            "failed": sorted(k for k, v in results.items() if not v["ok"])}


def install(common):
    import run_session
    common.quick = fake_quick
    run_session.claude = fake_session
