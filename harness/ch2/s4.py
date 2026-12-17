#!/usr/bin/env python3
"""S4: the letter-picking client with an "other" escape used at the owner's rate. Asking only, signup,
question list, Sonnet askers, Opus only as the client and the marker. See CHAPTER-2-RUN-12.md.

It is S2's question-list run (s2.run_list) with three things replaced: the client step, so that a
seeded share of items carries an [other] tag the asker never sees; the run folder's name and text;
and the experiment label. `abc` here is S2's `abc`, unchanged, as a same-day anchor when money is left.

usage: BENCH_EXP=S4 BENCH_CAP=10 s4.py                 three abc_other repeats, then one abc if there is room
       BENCH_EXP=S4 BENCH_CAP=10 s4.py <style> <rep>   style: abc_other | abc"""
import json, os, subprocess, sys
import common as c
import answerer, close, more, overnight as o, stage1
import s2

REPS = tuple(int(x) for x in os.environ.get("S4_REPS", "1,2,3").split(","))
RATE = 0.37  # share of items on which "other" is open to the client; see the chapter file
s2.EST["list", "abc"] = 2.5  # S2's three abc runs cost 2.28 to 2.59
ANCHOR_REP = 1

PICK = """1. You reply by picking one letter per item, and you write nothing else, except on an item tagged [other].
2. Pick the option that states your decision on what the item asks.
3. If no option states your decision:
   - on an item tagged [other], answer "other" and state your decision in at most 15 words of your own;
   - on an item without the tag, pick the option closest to what you want.
3a. The [other] tag stands in square brackets after the item's number. The developer did not write it
   and cannot see it. It says that on this item you would bother to type. Never answer "other" on an
   item without the tag. On a tagged item where an option states your decision, pick that letter.
4. If the note and the record do not settle the item, or it is open fishing, pick A, tagged or not.
   Where a rule below would have you say "That's up to you", pick A.
4a. An item that names a situation counts as that situation being put to you.
"""
RULES = s2.HEAD + PICK + s2.KEPT_PICK + s2.PICK_TAIL["abc_other"]


def rules(style):
    return RULES if style == "abc_other" else s2.rules(style)


def client(items, kind, thing, rows, style, calls, what, rng):
    """s2.pick, with the [other] tag drawn per item for abc_other. The tag is shown to the client only."""
    if style != "abc_other":
        return s2.pick(items, kind, thing, rows, style, calls, what)
    opts = s2.options(items, kind, rows, calls, what + "-options")
    open_ = [rng.random() < RATE for _ in items]
    shown = [q + "\n" + "\n".join(f"   {'ABCD'[i]}. {x}" for i, x in enumerate(op)) for q, op in zip(items, opts)]
    intro = ("The developer's questions, each with lettered options:\n\n" if kind == "question"
             else s2.REVIEW_PICK.format(thing=thing[0], title=thing[1]))
    listing = answerer.numbered([("[other] " if t else "") + s for s, t in zip(shown, open_)])
    value, recs = c.ask_json(s2.earlier(rows) + intro + listing, answerer.MODEL, RULES + answerer.destination(), what, budget="4")
    calls += recs
    picks = [("A", "")] * len(items)
    for item in value or []:
        if isinstance(item, dict) and isinstance(item.get("n"), int) and 1 <= item["n"] <= len(items):
            picks[item["n"] - 1] = (str(item.get("pick", "A")).strip(), " ".join(str(item.get("other", "")).split()[:15]))
    out = []
    for op, sh, t, (p, other) in zip(opts, shown, open_, picks):
        base = {"shown": sh, "options": op, "flags": ["other"] if t else []}
        if p.lower() == "other" and other and t:
            out.append(dict(base, a=other, ok=False, said=f"other: {other}"))
            continue
        n = "ABCD".find(p[:1].upper())
        n = n if 0 <= n < len(op) else 0
        accept = kind == "statement" and n == 0
        out.append(dict(base, a="Fine." if accept else op[n], ok=accept, said="ABCD"[n],
                        other_refused=p.lower() == "other"))  # "other" on an untagged item falls back to A
    return out


def finished(style, rep):
    for p in sorted(c.RUNS.glob(f"[0-9]*-s4-list-{style}-r{rep}/summary.json")):
        m = json.loads(p.read_text())
        if m.get("complete") and m.get("experiment") == "S4":
            return p.parent
    return None


def folder_for(fmt, style, rep, src, prompts):
    return c.RunFolder(f"s4-list-{style}-r{rep}", f"""# S4, asking only: question list, `{style}` client, repeat {rep}

The question list with guesses (`panelboth_ask`): panel questions in two rounds, a round about the next
two years, the guess plan, the names. Nothing is built. Starts from the first-round questions of the
stored panel run `{src}`. The client answers by picking a letter{'; on items the script tagged [other] it may instead write up to 15 words' if style == 'abc_other' else ''}
(`manifest.json` has its instructions). `rows.json` has every item with its options, the pick, the tag
and what the unchanged marker says it was about and revealed. `accuracy.json` is S2's extra pass: per
decision, does the final record state the true value, a wrong one, both, or nothing.
See CHAPTER-2-RUN-12.md.
""", {"stage": 1, "experiment": "S4", "format": fmt, "style": style, "rep": rep, "source": src,
      "asker_model": stage1.ASKER, "answerer_model": answerer.MODEL, "limits": s2.LIMITS,
      "other_rate": RATE if style == "abc_other" else None,
      "prompts": dict(prompts, client_rules=rules(style), review_pick=s2.REVIEW_PICK, options=s2.OPTIONS,
                      option_rule=s2.OPTION_RULE, accuracy=s2.ACCURACY, marker=answerer.MARKER)})


def finish(folder, fmt, style, rep, rows, calls, reused, stopped=None):
    summary = s2.measures(rows) if rows else {}
    if rows and not stopped:
        try:
            acc = s2.accuracy(rows, calls, f"s4-{fmt}-{style}-r{rep}")
            folder.write("accuracy.json", acc)
            summary["accuracy"] = acc["counts"]
            summary["accuracy_ids"] = {s: acc[s] for s in ("wrong", "mixed")}
            summary["accuracy_engineering"] = acc["engineering"]
        except c.CapReached as e:
            stopped = str(e)
    ok = bool(rows) and summary["unanswered"] == 0 and not stopped and "accuracy" in summary
    if stopped:
        summary["stopped"] = stopped
    used = [r for r in rows if (r.get("said") or "").startswith("other")]
    summary.update(arm="panelboth_ask", format=fmt, style=style, rep=rep, run=folder.name, complete=ok, experiment="S4",
                   items=len(rows), other_open=sum(1 for r in rows if "other" in r.get("flags", [])),
                   other_used=len(used), other_refused=sum(1 for r in rows if r.get("other_refused")),
                   other_used_revealed=sum(1 for r in used if r.get("revealed")),
                   cost_usd=round(sum(r["cost_usd"] for r in calls) + reused["cost_usd"], 4),
                   seconds=round(sum(r["wall_seconds"] for r in calls) + reused["seconds"], 1),
                   calls=len(calls), reused=reused)
    folder.write("rows.json", rows)
    folder.write("calls.json", calls)
    folder.finish(summary)
    return summary


s2.client, s2.folder_for, s2.finish = client, folder_for, finish


def main():
    assert c.EXP == "S4", "run with BENCH_EXP=S4"
    if len(sys.argv) == 3:
        s = s2.run_list(sys.argv[1], int(sys.argv[2]))
        print(json.dumps({k: v for k, v in s.items() if k not in ("surfaced_top20_ids", "rounds")}))
        return
    subprocess.Popen(["caffeinate", "-i", "-s", "-w", str(os.getpid())])
    if o.STATUS.exists():
        o.notes += [ln[2:] for ln in o.STATUS.read_text().splitlines() if ln.startswith("- ")]
    o.say(f"S4 (letter picks with an 'other' escape, asking only) started at commit {c.frozen_commit()[:10]}; "
          f"cap ${c.CAP:.0f}, spent ${c.spent():.2f}")
    o.many([(f"abc_other r{r}", s2.EST["list", "abc_other"], lambda r=r: s2.run_list("abc_other", r))
            for r in REPS if not finished("abc_other", r)], width=3)
    if not finished("abc", ANCHOR_REP):
        o.many([(f"abc r{ANCHOR_REP} (same-day anchor)", s2.EST["list", "abc"], lambda: s2.run_list("abc", ANCHOR_REP))], width=1)
    o.say(f"S4 finished; spent ${c.spent():.2f}")
    with c.locked():
        c.sh("git", "add", "--", str(o.STATUS))
        c.sh("git", "-c", "user.name=bench", "-c", "user.email=bench@example.invalid", "commit", "-qm",
             "ch2: S4 status", "--", str(o.STATUS))


if __name__ == "__main__":
    main()
