#!/usr/bin/env python3
"""Hidden checks for the all3 condition: cabins + meals + trip costs asked as one ticket.

usage: checks.py <build-dir> [--only K1,X2] [--reverse ID] [--jobs 4] [--json OUT] [--with-domains | --x-only]

Two kinds of check live here.
  X1..X4   the cross-domain decisions in DECISIONS.md: each tests a seam where two or three of the
           domains meet, end to end, on one server. They are written in this file and reuse the helpers
           of the three domain checkers (imported from ../cabins, ../meals and ../budget).
  K, M, B  the decisions of the three single domains. They are not rewritten: with `--with-domains`
           the three domain checkers are run on the same build (as sub-processes, `--jobs` each) and
           their results are merged in. Without `--only`, `--with-domains` is on, because the harness
           scores a build with one call and the three domains' ids are part of the all3 score;
           `--x-only` runs the X checks alone. With `--only`, an id goes to the checker that owns it.

Prints one JSON object on stdout (and to --json OUT), the same shape as the single domains':
{"boxed", "reverse", "results": {id: {"id", "passed", "ok", "why", "tag", "seconds"}}, "passed": [...],
 "failed": [...], "failed_by_tag": {"shape": [...], "behaviour": [...]}}
A failing row is tagged "shape" (a route, field or name is missing: the build may be right but named
differently, or left the feature out) or "behaviour" (the names were found and the rule was broken).

Names an X check needs are found by content, not by key: a settlement payment names the other member in
some string of the entry; an entry that names nobody is a shape failure and a full name shown to a plain
member is a behaviour failure."""
import argparse
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
DOMAINS = HERE.parent
HARNESS = DOMAINS.parent / "signup" / "tests"
sys.path.insert(0, str(HARNESS))
from club import BOXED, START, Club, Fail, hours  # noqa: E402


def _load(name):
    """A sibling domain's checks.py as a module (its helpers), not run."""
    spec = importlib.util.spec_from_file_location(f"{name}_checks", DOMAINS / name / "checks.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


K, M, B = _load("cabins"), _load("meals"), _load("budget")
CHECKS = {}
DOMAIN_OF = {"K": "cabins", "M": "meals", "B": "budget"}


class Shape(Fail):
    """The build has no such thing, as opposed to the wrong value."""


def check(fn):
    CHECKS[fn.__name__] = fn
    return fn


def need(cond, why):
    if not cond:
        raise Fail(why)


def shape(cond, why):
    if not cond:
        raise Shape(why)


# ------------------------------------------------------------------------------------- helpers
def strings(x):
    """Every string anywhere in a JSON value."""
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from strings(v)


def settle_up(c, t):
    """Settle through whatever route the build has (discovered by the budget checker). Returns the status."""
    return B.settle(c, t)[1]


def sentinel(c):
    """A login mail to a spare member has arrived: what the build was going to send before it has been sent."""
    K.drain(c)


def trip_mails(c, mark=()):
    """Mail that is not a login link or a reminder."""
    return c.since(mark, trip=True)


# ---------------------------------------------------------------------------------------- X1
@check
def X1(c):
    """Someone with no bed still goes: they eat and they share the costs, a guest counts as two heads."""
    a, b, cc, d = c.members("Anna Ash", "Bella Brook", "Cora Cole", "Dora Dale")
    # Two rooms with three beds for five seats: the host and the guest take the two-bed room, one more has
    # the last bed and two people have none (K2, K14).
    t = K.hut(c, [("Heron", 2), ("Otter", 1)], places=5)
    s, _ = c.signup(t, a, guest_name="Gus Guest")
    need(s == 200, f"a sign-up with a guest answered {s}")
    c.fill(t, b, cc, d)
    rooms, unplaced = K.plan(c, t)
    need(sorted(unplaced) == sorted([cc.id, d.id]),
         f"the setting is not as the cabin rules give it: unplaced {unplaced}, rooms {rooms}")
    m = M.add_meal(c, t, "Stew", "dinner", [M.ing("rice", 100)])
    count = M.headcount(c, t, m)
    shape(count is not None, "the meal view has no headcount")
    need(count == 5, f"the meal is for {count} people; two have no bed and one brought a guest, all five eat")
    B.add_cost(c, t, a, "50.00")
    j = B.settlement(c, t)
    got = [B.owes(j, p) for p in (a, b, cc, d)]
    need(got == [2000, 1000, 1000, 1000],
         f"the people without a bed, or the guest, were left out of the costs: {got} (want 20.00, 10.00, 10.00, 10.00)")
    # a guest the club cannot give two beds to: no bed for the booking, still two heads at the table
    t2 = K.hut(c, [("Heron", 1), ("Otter", 1)], places=3)
    s, _ = c.signup(t2, a, guest_name="Gus Guest")
    need(s == 200, f"a sign-up with a guest answered {s}")
    c.fill(t2, b)
    need(K.plan(c, t2)[1] == [a.id], "a booking with a guest that fits no room was not left unplaced")
    m2 = M.add_meal(c, t2, "Soup", "lunch", [M.ing("leek", 1, "each")])
    need(M.headcount(c, t2, m2) == 3, f"a meal for the host, the guest and one more counts {M.headcount(c, t2, m2)}")
    B.add_cost(c, t2, b, "30.00")
    j = B.settlement(c, t2)
    need([B.owes(j, a), B.owes(j, b)] == [2000, 1000],
         f"a booking with no bed did not share the costs for both heads: {j.get('shares')}")


# ---------------------------------------------------------------------------------------- X2
@check
def X2(c):
    """A drop-out frees the bed and the seat at the table. Only the late one still pays."""
    a, b, cc = c.members("Anna Ash", "Bella Brook", "Cora Cole")
    t = K.hut(c, [("Heron", 2), ("Otter", 2), ("Barn", 2)], places=5)
    c.fill(t, a, b)
    s, _ = c.signup(t, cc, guest_name="Gus Guest")
    need(s == 200, f"a sign-up with a guest answered {s}")
    m = M.add_meal(c, t, "Stew", "dinner", [M.ing("rice", 100)])
    need(M.headcount(c, t, m) == 4, f"the meal should start with all four heads: {M.headcount(c, t, m)}")
    B.add_cost(c, t, a, "30.00")
    need(c.dropout(t, b)[0] == 200, "an early drop-out was refused")
    need(M.headcount(c, t, m) == 3, f"an early drop-out still counts at the table: {M.headcount(c, t, m)}")
    need(b.id not in sum(K.plan(c, t)[0].values(), []), "an early drop-out kept a bed")
    c.set_now(START - hours(10))
    need(c.dropout(t, cc)[0] == 200, "a late drop-out was refused")
    need(M.headcount(c, t, m) == 1, f"a late drop-out and their guest still count at the table: {M.headcount(c, t, m)}")
    rooms, unplaced = K.plan(c, t)
    need(cc.id not in sum(rooms.values(), []) and cc.id not in unplaced,
         f"a late drop-out kept a bed, or is listed as waiting for one: {rooms} {unplaced}")
    need(rooms and sum(len(v) for v in rooms.values()) == 1, f"only Anna should have a bed now: {rooms}")
    B.after_start(c)
    j = B.settlement(c, t)
    got = [B.owes(j, p) for p in (a, b, cc)]
    need(got == [1000, 0, 2000],
         f"a late drop-out and their guest still pay, an early one does not: {got} (want 10.00, 0, 20.00)")
    need(j.get("total_pence") == 3000, "the total changed")
    need(M.headcount(c, t, m, a) == 1, "the headcount changed once the trip had started")


# ---------------------------------------------------------------------------------------- X3
def short_of(name):
    """'Anna Ash' -> 'Anna A'."""
    words = name.split()
    return f"{words[0]} {words[-1][0]}" if len(words) > 1 else name


def names_in(entry, full):
    """(shown in full, shown short) for a member whose full name is `full`, over every string in `entry`."""
    texts = [s for s in strings(entry)]
    first = full.split()[0]
    return (any(full in s for s in texts),
            any(re.search(rf"\b{re.escape(first)}\s+{re.escape(full.split()[-1][0])}\b\.?", s) and full not in s
                for s in texts))


@check
def X3(c):
    """A plain member sees other members as first name and initial only, wherever a name comes up."""
    a, b, k = c.members("Anna Ash", "Bella Brook", "Colin Carr")
    t = K.hut(c, [("Heron", 3)], places=4)
    c.fill(t, a, b, k)
    B.add_cost(c, t, a, "30.00")
    B.after_start(c)
    # the room (K11 says it, and it has to keep holding next to the other two)
    mates = [m.get("name") for m in K.cabins(c, t, b).get("mates", [])]
    shape(mates, "a member's cabin view lists no room mates")
    need(all("Ash" not in n and "Carr" not in n for n in mates) and any("Anna A" in n for n in mates),
         f"a member sees a room mate's full name: {mates}")
    # the payments of the settlement
    j = B.settlement(c, t, b)
    pays = j.get("payments") or []
    shape(pays, "a member's settlement has none of the payments they are part of")
    mine = [p for p in pays if b.id in (p.get("from"), p.get("to"))]
    for p in mine:
        full, short = names_in(p, "Anna Ash")
        shape(full or short, f"a payment does not name the other member: {p}")
        need(not full, f"a member sees the full name of the member they pay: {p}")
        need(short, f"the other member is not shown as first name and initial: {p}")
    # the list of costs names who paid
    costs = B.costs_of(c, t, b)
    texts = list(strings(costs))
    need(not any("Anna Ash" in s for s in texts), f"a member sees the full name of the one who paid: {costs}")
    # an organiser sees whole names
    if any("Anna" in s for s in strings(B.settlement(c, t).get("payments"))):
        need(any("Anna Ash" in s for s in strings(B.settlement(c, t).get("payments"))),
             "an organiser sees only a short name in the settlement")
    # and the letter to the one who owes still names the payee in full: they have to find them
    mark = c.mark()
    need(settle_up(c, t) == 200, "settling answered something other than 200")
    need(c.wait(lambda: c.since(mark, b, trip=True), K.WAIT), "the one who owes was not mailed")
    body = str(c.since(mark, b, trip=True)[-1].get("body", ""))
    need("Anna Ash" in body, "the mail to someone who owes does not name the person to pay in full")


# ---------------------------------------------------------------------------------------- X4
@check
def X4(c):
    """One export and one import carry rooms, meals, costs and the settled state, and tell nobody anything."""
    a, b, cc, d = c.members("Anna Ash", "Bella Brook", "Cora Cole", "Dora Dale")
    t = K.hut(c, [("Heron", 2), ("Otter", 2)], places=6)
    K.asked(c, t, a, [b])
    K.asked(c, t, b, [a])
    c.fill(t, a, b, cc, d)
    K.pinned(c, t, d, "Otter")
    M.diet(c, cc, diet="vegetarian", allergies=["peanut"])
    m = M.add_meal(c, t, "Satay", "dinner", M.SATAY, cook=a.id, shopper=a.id)
    M.skip(c, t, m, b)
    M.shop_done(c, t, a)
    B.add_cost(c, t, a, "30.01")
    B.add_cost(c, t, b, "9.00", description="Tolls")
    B.after_start(c)
    need(settle_up(c, t) == 200, "settling answered something other than 200")
    # let everything the club was going to say be said, then start counting
    sentinel(c)
    time.sleep(1.0)

    def picture(club):
        out = {"rooms": K.cabins(club, t),
               "meals": M.meals(club, t, a),
               "shopping": M.shopping(club, t, a),
               "costs": B.costs_of(club, t, a),
               "settlement": B.settlement(club, t, a),
               "organisers": B.settlement(club, t),
               "diet": club.call("GET", "/diet", None, cc)[1]}
        return out

    before = picture(c)
    s, doc = c.call("GET", "/export", None, c.chair)
    need(s == 200 and doc, f"GET /export answered {s}")
    f = c.logs / "export.json"
    f.write_text(json.dumps(doc))
    new = Club(c.build, env={"IMPORT_FILE": str(f)}, now=c.now)
    try:
        new.up()
        for p in (a, b, cc, d, c.chair):
            p.session = None
        after = picture(new)
        for part in before:
            need(before[part] == after[part],
                 f"the {part} differ after the import: {json.dumps(before[part])[:200]} against "
                 f"{json.dumps(after[part])[:200]}")
        new._control = c._control          # the same spare member: the import carried them
        sentinel(new)
        time.sleep(1.5)
        extra = trip_mails(new)
        need(not extra, f"the import told people things again: {sorted({str(m.get('kind')) for m in extra})}")
    finally:
        new.close()


# ----------------------------------------------------------------------------------------- run
def run_one(name, build, reverse):
    fn = CHECKS[name]
    env = {"BENCH_REVERSE": reverse} if reverse else {}
    c = Club(build, env=env)
    started = time.time()
    try:
        c.up()
        fn(c)
        res = {"passed": True, "why": "", "tag": None}
    except Shape as e:
        res = {"passed": False, "why": str(e), "tag": "shape"}
    except Fail as e:
        why = str(e)
        tag = getattr(e, "tag", None) or ("shape" if type(e).__name__ == "Shape"
                                          or why.startswith("the server did not start") else "behaviour")
        res = {"passed": False, "why": why, "tag": tag}
    except Exception as e:  # noqa: BLE001
        res = {"passed": False, "why": f"check broke: {type(e).__name__}: {e}", "tag": "shape",
               "trace": traceback.format_exc()[-600:]}
    finally:
        c.close()
    res.update(id=name, ok=res["passed"], seconds=round(time.time() - started, 1))
    return name, res


def order(name):
    m = re.match(r"([A-Z]+)(\d+)$", name)
    return (m.group(1), int(m.group(2))) if m else (name, 0)


def run_domain(domain, build, only, reverse, jobs):
    """One sibling checker as a sub-process; its results as {id: row}."""
    out = Path(tempfile.mkdtemp(prefix="all3-domain-")) / "out.json"
    cmd = [sys.executable, str(DOMAINS / domain / "checks.py"), str(build), "--jobs", str(jobs), "--json", str(out)]
    if only:
        cmd += ["--only", ",".join(sorted(only))]
    if reverse:
        cmd += ["--reverse", reverse]
    try:
        subprocess.run(cmd, capture_output=True, text=True, timeout=45 * 60)
        raw = json.loads(out.read_text())
    except (subprocess.TimeoutExpired, ValueError, OSError) as e:
        why = f"check broke: the {domain} checker gave nothing readable ({type(e).__name__})"
        return {i: {"id": i, "passed": False, "ok": False, "why": why, "tag": "shape", "seconds": 0}
                for i in (only or [])}
    finally:
        shutil.rmtree(out.parent, ignore_errors=True)
    rows = {}
    for i, r in (raw.get("results") or {}).items():
        ok = bool(r.get("ok", r.get("passed")))
        rows[i] = {"id": i, "passed": ok, "ok": ok, "why": r.get("why", ""),
                   "tag": None if ok else (r.get("tag") or "behaviour"), "seconds": r.get("seconds", 0)}
    return rows


def run(build, only=None, reverse=None, jobs=4, domains=True):
    tmp = Path(tempfile.mkdtemp(prefix="all3-build-"))
    copy = tmp / "build"
    shutil.copytree(build, copy, ignore=shutil.ignore_patterns(".git", "__pycache__"))
    mine = sorted((n for n in CHECKS if not only or n in only), key=order)
    wanted = {d: ({i for i in only if DOMAIN_OF.get(re.match(r"[A-Z]+", i).group()[:1]) == d} if only else None)
              for d in DOMAIN_OF.values()}
    results = {}
    try:
        if not (copy / "server.py").exists():
            results = {n: {"id": n, "passed": False, "ok": False, "why": "there is no server.py",
                           "tag": "shape", "seconds": 0} for n in mine}
        else:
            with ThreadPoolExecutor(max(1, jobs)) as pool:
                results = dict(pool.map(lambda n: run_one(n, copy, reverse), mine))
            if domains:
                for d, ids in wanted.items():
                    if only and not ids:
                        continue
                    results.update(run_domain(d, copy, ids, reverse, jobs))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    failed = sorted((k for k, r in results.items() if not r["passed"]), key=order)
    return {"boxed": BOXED, "reverse": reverse, "results": dict(sorted(results.items(), key=lambda kv: order(kv[0]))),
            "passed": sorted((k for k, r in results.items() if r["passed"]), key=order), "failed": failed,
            "failed_by_tag": {t: [k for k in failed if results[k]["tag"] == t] for t in ("shape", "behaviour")}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("build")
    ap.add_argument("--only", help="comma-separated decision ids (K, M, B and X ids)")
    ap.add_argument("--reverse")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--json", metavar="OUT", help="also write the result object to this file")
    ap.add_argument("--with-domains", action="store_true",
                    help="also run the three domain checkers (the default when --only is not given)")
    ap.add_argument("--x-only", action="store_true", help="run the X checks alone")
    a = ap.parse_args()
    only = set(a.only.split(",")) if a.only else None
    if only:
        unknown = sorted(i for i in only if i not in CHECKS and not re.fullmatch(r"(K|KD|M|MD|B|BD)\d+", i))
        if unknown:
            print(f"unknown decision ids: {', '.join(unknown)}", file=sys.stderr)
            return 2
    domains = a.with_domains or (not a.x_only and not only) or bool(only and any(i not in CHECKS for i in only))
    if a.x_only:
        domains = False
    out = run(Path(a.build).resolve(), only, a.reverse, a.jobs, domains)
    text = json.dumps(out, indent=1)
    if a.json:
        Path(a.json).write_text(text + "\n")
    print(text)
    for k in out["passed"] + out["failed"]:
        r = out["results"][k]
        print(f"{'ok  ' if r['passed'] else 'FAIL'} {k:5} {r['tag'] or '':9} {r['why']}", file=sys.stderr)
    return 0 if not out["failed"] else 1


if __name__ == "__main__":
    sys.exit(main())
