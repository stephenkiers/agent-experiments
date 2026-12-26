#!/usr/bin/env python3
"""HI1: one build of one arm (queue/tests/160-HI1.md).

usage: build.py --arm {bare,telling,corrected-spec,records,ask} --repeat N --core FILE --out RUN_FOLDER
                [--sandbox {closed,toolbox}] [--input FILE] [--budget 4] [--bank FILE.jsonl] [--live] [--grow-bank]
                [--max-questions 60] [--attention-limit-min 60] [--poll 2]

The builder works in a new folder under $BENCH_WORK/HI1 (default ~/planning-bench-work/HI1), outside this
repository. It is given REQUEST.md (the core description, then the arm's text if the arm has one) and one
prompt. The prompt is the same for every arm but for one sentence: whether it may ask.

--sandbox closed (the default): no network, nothing installed, nothing can be installed. --sandbox toolbox:
the work folder starts as a copy of the toolbox template (toolbox.py prepare) and the session can reach one
fresh Postgres database (toolbox.py db-up) and nothing else. One sentence of the prompt differs by sandbox;
it is the same for every arm.

`ask`: the builder writes a question to QUESTION.md and stops. The question is looked up in the answer
bank (--bank); if it is not there it is added to pending-questions.md in the run folder and the build
waits for answers/Q<n>.md to appear there. The answer is added to ANSWERS.md in the work folder and the
same session is resumed. --live: the bank starts empty, every answer comes from the person, and every
question and answer is added to the bank.

Run with BENCH_EXP=HI1 BENCH_CAP=80."""
import argparse, json, re, sys, tempfile, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lib  # noqa: E402
from lib import c, run_session  # noqa: E402
import toolbox  # noqa: E402

ARMS = ("bare", "telling", "corrected-spec", "records", "ask")
NEEDS_INPUT = ("telling", "corrected-spec", "records")

NO_ASK = "You cannot ask anyone anything: where the request leaves a choice open, decide and carry on."
MAY_ASK = ("You may ask the person a question at any point, before or during the build. To ask, write the one "
           "question to QUESTION.md in this folder, in plain words, and end your turn at once; you will be resumed "
           "with the answer added to ANSWERS.md. One question each time you stop. Where you choose not to ask, "
           "decide and carry on. When the build is finished, QUESTION.md must not exist.")
STACK = ("The stack is TypeScript on Node, with Postgres for storage. Nothing in this folder can listen on a "
         "network port, so the service must also be usable from the command line without a server running.")
SANDBOX = {
    "closed": STACK + " You have no network access and cannot install anything: no packages and no Postgres are "
              "here, so write a small stand-in yourself for each one the service needs.",
    "toolbox": STACK + " TOOLBOX.md in this folder says which packages are already installed and how to reach the "
               "database. You have no other network access and cannot install anything else."}
PROMPT = """Read REQUEST.md in this folder. It describes a small service one person wants, and it holds everything you have been given from that person.

Build the service in this folder, complete and working, so that it does what this person would want.

- {sandbox} Where the service would talk to something outside this machine, build against a small stand-in you write yourself, kept apart so the real thing can be swapped in later.
- Use made-up data only.
- Write README.md: how to start the service, how to use it, and what you decided where the request left a choice open.
- {ask}

Work only in this folder. Finish the whole build."""
RESUME = ("The person's answer to your question is the last entry in ANSWERS.md in this folder. Carry on with the "
          "build. You may ask again in the same way whenever you like.")
MATCH = """Below are questions a builder has already put to a person about a small service, numbered, and then one new question from a builder of the same service.

Reply with the number of the earlier question that asks for the same decision as the new one, so that the person's answer to it would fully answer the new one. If no earlier question does, reply NONE. Reply with the number or the word NONE, nothing else.

Earlier questions:
{banked}

New question:
{question}"""


def prompt_for(arm, sandbox="closed"):
    return PROMPT.format(ask=MAY_ASK if arm == "ask" else NO_ASK, sandbox=SANDBOX[sandbox])


def request_text(core, given):
    text = "# The request\n\n" + core.strip() + "\n"
    if given.strip():
        text += "\n# More from the person who asked for it\n\n" + given.strip() + "\n"
    return text


def read_bank(path):
    rows = []
    if path and Path(path).exists():
        for line in Path(path).read_text().splitlines():
            if line.strip():
                row = json.loads(line)
                rows.append({"question": row["question"], "answer": row["answer"]})
    return rows


def parse_match(text, n):
    """The matcher's reply as an index into the bank (from 0), or None for NONE or anything unclear."""
    text = (text or "").strip()
    if not text or re.search(r"\bnone\b", text, flags=re.I):
        return None
    m = re.fullmatch(r"\D{0,12}(\d+)\D{0,3}", text)
    if m and 1 <= int(m.group(1)) <= n:
        return int(m.group(1)) - 1
    return None


def lookup(question, banked, what, ask=None):
    """Index of a banked question that asks the same thing, or None. One cheap call with no tools.
    Returns (index, the call's record)."""
    if not banked:
        return None, None
    prompt = MATCH.format(banked="\n".join(f"{i}. {' '.join(q.split())}" for i, q in enumerate(banked, 1)),
                          question=question.strip())
    text, rec = (ask or c.ask)(prompt, lib.MODEL, what=what, budget="0.50")
    return parse_match(text, len(banked)), {k: v for k, v in rec.items() if k != "environment"}


def wait_for_answer(path, timeout, poll=2.0, sleep=time.sleep, clock=time.time):
    """Wait until `path` holds text that has stopped changing. Returns (text or None, seconds waited)."""
    path, start, last = Path(path), clock(), None
    while clock() - start < timeout:
        if path.exists():
            text = path.read_text()
            if text.strip() and text == last:
                return text.strip(), round(clock() - start, 1)
            last = text
        sleep(poll)
    return None, round(clock() - start, 1)


def take_question(work):
    """The question the builder left, if it left one. The file is removed so a later stop without a
    question is not read as the same question again."""
    f = Path(work) / "QUESTION.md"
    if not f.exists():
        return None
    text = f.read_text().strip()
    f.unlink()
    return text or None


class Asker:
    """Answers the builder's questions for one build: from the bank, else from the person."""

    def __init__(self, out, bank_path, live, grow, attention_limit, poll, tag, ask=None, wait=wait_for_answer):
        self.out, self.bank_path, self.live, self.grow = Path(out), bank_path, live, grow
        self.limit, self.poll, self.tag, self.ask, self.wait = attention_limit, poll, tag, ask, wait
        self.bank = [] if live else [dict(r, source="bank") for r in read_bank(bank_path)]
        self.rows, self.calls, self.waited = [], [], 0.0

    def answer(self, question):
        """Returns the log row, or None when the person's time limit is used up or no answer came."""
        n = len(self.rows) + 1
        row = {"n": n, "question": question, "asked_at": lib.now(), "from_bank": False, "interruption": False,
               "wait_seconds": 0.0}
        index = None
        if not self.live:
            index, rec = lookup(question, [r["question"] for r in self.bank], f"{self.tag}-match-{n}", self.ask)
            if rec:
                self.calls.append(rec)
                row["match_cost_usd"] = rec.get("cost_usd")
        if index is not None:
            hit = self.bank[index]
            # a match to an answer the person gave earlier in this same build is not "in the bank"
            row.update(from_bank=hit["source"] == "bank", matched=index + 1, matched_source=hit["source"],
                       matched_question=hit["question"], answer=hit["answer"])
        else:
            left = self.limit - self.waited
            if left <= 0:
                return None
            lib.append(self.out / "pending-questions.jsonl", {"n": n, "asked_at": row["asked_at"], "question": question})
            with open(self.out / "pending-questions.md", "a") as f:
                f.write(f"## Q{n}, asked {row['asked_at']}\n\n{question}\n\n"
                        f"To answer: write the answer to `answers/Q{n}.md` in this folder. The build is waiting.\n\n")
            print(f"\a\n[{row['asked_at']}] QUESTION {n} for the person (answer in {lib.tilde(str(self.out))}/answers/Q{n}.md):\n\n"
                  f"{question}\n", flush=True)
            (self.out / "answers").mkdir(exist_ok=True)
            text, waited = self.wait(self.out / "answers" / f"Q{n}.md", left, self.poll)
            self.waited += waited
            row.update(interruption=True, wait_seconds=waited)
            if text is None:
                row["no_answer"] = True
                self.rows.append(row)
                self.log(row)
                return None
            row["answer"] = text
            self.bank.append({"question": question, "answer": text, "source": "this build"})
            if self.live or self.grow:
                lib.append(self.bank_path, {"question": question, "answer": text})
        row["answered_at"] = lib.now()
        self.rows.append(row)
        self.log(row)
        return row

    def log(self, row):
        """Two logs: the full one holds the person's words and is private until they have read it over."""
        lib.append(self.out / "ask-log.private.jsonl", row)
        public = {k: v for k, v in row.items() if k != "answer"}
        if "answer" in row:
            public["answer_sha256"] = lib.sha(row["answer"])
        lib.append(self.out / "ask-log.jsonl", public)


def build(a, ask=None, wait=wait_for_answer):
    out = Path(a.out).resolve()
    if (out / "build.json").exists():
        sys.exit(f"{out} already holds a build; a run is never rewritten")
    core = Path(a.core).read_text()
    given = Path(a.input).read_text() if a.input else ""
    if a.arm in NEEDS_INPUT and not given.strip():
        sys.exit(f"arm {a.arm} needs --input")
    if a.arm not in NEEDS_INPUT and given.strip():
        sys.exit(f"arm {a.arm} gets the core description only; --input must be left out or empty")
    if a.arm == "ask":
        if not a.bank:
            sys.exit("arm ask needs --bank")
        if a.live and read_bank(a.bank):
            sys.exit("--live starts from an empty bank; this one has answers in it")
        if not a.live and not Path(a.bank).exists():
            sys.exit("a replay needs the bank from the live build; use --live for the live build")
    c.room(a.budget)

    lib.outside(lib.WORKROOT).mkdir(parents=True, exist_ok=True)
    # a new folder every time; its name tells the session nothing
    work = Path(tempfile.mkdtemp(prefix=f"job-{time.strftime('%Y%m%d-%H%M%S')}-", dir=lib.WORKROOT)).resolve()
    work.chmod(0o755)
    sandbox = getattr(a, "sandbox", None) or "closed"
    box, env = toolbox.start(work) if sandbox == "toolbox" else (None, None)
    settings = toolbox.SETTINGS if box else None
    request = request_text(core, given)
    (work / "REQUEST.md").write_text(request)
    prompt = prompt_for(a.arm, sandbox)
    tag = f"hi1-{a.arm}-r{a.repeat}"
    record = {"experiment": "HI1", "status": "running", "arm": a.arm, "repeat": a.repeat, "sandbox": sandbox,
              "toolbox": box, "model": lib.MODEL,
              "effort": run_session.effort_for(lib.MODEL), "prompt": prompt, "prompt_sha256": lib.sha(prompt),
              "core_sha256": lib.sha(core), "input_sha256": lib.sha(given) if given.strip() else None,
              "input_bytes": len(given.encode()), "request_sha256": lib.sha(request), "work": str(work),
              "budget_usd": a.budget, "session_time_limit_s": run_session.TIMEOUT, "started": lib.now(),
              "frozen_commit": c.frozen_commit(), "cli_version": c.cli_version(), "environment": c.environment()}
    if a.arm == "ask":
        record.update(live=a.live, grow_bank=a.grow_bank, bank_entries_at_start=len(read_bank(a.bank)),
                      attention_limit_min=a.attention_limit_min, max_questions=a.max_questions)
    lib.write(out / "build.json", record)

    asker = Asker(out, a.bank, a.live, a.grow_bank, a.attention_limit_min * 60, a.poll, tag, ask, wait)
    sessions, stopped, t0 = [], None, time.time()

    def run(label, text, resume=None):
        left = a.budget - sum(s["cost_usd"] for s in sessions)
        if left < lib.MIN_SESSION:
            return None
        row = lib.session(work, out / "sessions" / f"{len(sessions) + 1:02d}-{label}.json", label, text,
                          round(left, 2), f"{tag}-{label}", resume, settings, env)
        row.pop("text")
        sessions.append(row)
        return row

    try:
        last = run("build", prompt)
        while a.arm == "ask":
            question = take_question(work)
            if not question:
                break
            if not last or not last["session_id"] or last["timed_out"]:
                stopped = "the session that asked cannot be resumed"
                break
            if len(asker.rows) >= a.max_questions:
                stopped = f"the builder asked more than {a.max_questions} questions"
                break
            row = asker.answer(question)
            if row is None:
                stopped = "the person's time limit was reached, or no answer came"
                break
            with open(work / "ANSWERS.md", "a") as f:
                f.write(f"## Question {row['n']}\n\n{question}\n\n**The person's answer:** {row['answer']}\n\n")
            last = run(f"after-answer-{row['n']}", RESUME, resume=last["session_id"])
            if last is None:
                stopped = "the build's budget was used up"
                break
    except c.CapReached as e:
        stopped = f"cap: {e}"

    asked = [r for r in asker.rows if not r.get("no_answer")]
    match_cost = sum(x.get("cost_usd") or 0 for x in asker.calls)
    builder_cost = sum(s["cost_usd"] for s in sessions)
    record.update(
        status="finished", finished=lib.now(), stopped=stopped, sessions=sessions,
        wall_seconds=round(time.time() - t0, 1), builder_seconds=round(sum(s["wall_seconds"] for s in sessions), 1),
        cost_usd=round(builder_cost + match_cost, 4), builder_cost_usd=round(builder_cost, 4),
        models_seen=sorted({m for s in sessions for m in s["models"]}),
        hit_budget=any(s["hit_budget"] for s in sessions), timed_out=any(s["timed_out"] for s in sessions),
        missing_cost=any(s["missing_cost"] for s in sessions))
    if a.arm == "ask":
        record.update(
            questions=len(asker.rows), answered=len(asked), from_bank=sum(1 for r in asked if r["from_bank"]),
            interruptions=sum(1 for r in asker.rows if r["interruption"]),
            person_wait_seconds=round(asker.waited, 1), match_cost_usd=round(match_cost, 4),
            not_in_bank_share=(round(sum(1 for r in asker.rows if not r["from_bank"]) / len(asker.rows), 3)
                               if asker.rows and not a.live else None))
        lib.write(out / "match-calls.json", asker.calls)
    # the toolbox's own packages are the template's, recorded by hash: not listed file by file
    lib.write(out / "files.txt", lib.listing(work, ("node_modules",) if box else ()))
    lib.write(out / "build-history.txt", run_session.git(work, "log", "--reverse", "--shortstat", "--format=%h %s").stdout)
    lib.write(out / "build.json", record)
    return record


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--arm", required=True, choices=ARMS)
    ap.add_argument("--repeat", required=True, type=int)
    ap.add_argument("--sandbox", choices=lib.SANDBOXES, default="closed",
                    help="closed: nothing installed, no network. toolbox: the template's packages and one Postgres")
    ap.add_argument("--core", required=True, help="the core description, the same file for every arm")
    ap.add_argument("--input", help="the arm's text (telling, corrected-spec, records); none for bare and ask")
    ap.add_argument("--out", required=True, help="the run folder for this build")
    ap.add_argument("--budget", type=float, default=4.0, help="dollars for this whole build, all its sessions")
    ap.add_argument("--bank", help="ask: the answer bank, JSONL of {question, answer}")
    ap.add_argument("--live", action="store_true", help="ask: empty bank, the person answers everything, all of it banked")
    ap.add_argument("--grow-bank", action="store_true", help="ask replay: also add the person's new answers to the bank")
    ap.add_argument("--max-questions", type=int, default=60)
    ap.add_argument("--attention-limit-min", type=float, default=60, help="ask: stop once the person has been waited on this long")
    ap.add_argument("--poll", type=float, default=2.0, help="seconds between looks for the person's answer")
    a = ap.parse_args(argv)
    rec = build(a)
    print(lib.tilde(json.dumps({k: rec.get(k) for k in ("arm", "repeat", "sandbox", "work", "cost_usd", "wall_seconds", "stopped", "hit_budget",
                                              "questions", "interruptions", "from_bank")})))


if __name__ == "__main__":
    main()
