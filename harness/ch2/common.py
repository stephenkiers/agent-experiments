"""Shared by the chapter 2 scripts: model calls, the spend ledger and its cap, run folders."""
import contextlib, datetime, fcntl, json, os, re, signal, subprocess, sys, tempfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "harness"))
import envrecord  # noqa: E402
import run_session  # noqa: E402,F401
from run_arm import scrub, scrub_terms  # noqa: E402

PRODUCT = os.environ.get("BENCH_PRODUCT", "signup")  # the first product; a second lives beside it
# A condition product (cabins, meals, budget, all3 ...) lives in hidden/ch2/domains/<name>/ and is built ON TOP of
# agent-facing/ch2/base/, the sign-up service. BENCH_PRODUCT=cabins selects it.
DOMAIN = (ROOT / "hidden" / "ch2" / "domains" / PRODUCT).is_dir()
BASE = ROOT / "agent-facing" / "ch2" / "base"
if DOMAIN:
    FACING = ROOT / "agent-facing" / "ch2" / "domains" / PRODUCT
    HIDDEN = ROOT / "hidden" / "ch2" / "domains" / PRODUCT
    _runs_name = f"ch2-{PRODUCT}"
else:
    FACING = ROOT / "agent-facing" / "ch2" / PRODUCT
    HIDDEN = ROOT / "hidden" / "ch2" / PRODUCT
    _runs_name = "ch2" if PRODUCT == "signup" else f"ch2-{PRODUCT}"
PROMPTS = ROOT / "harness" / "ch2" / "prompts"
RUNS = Path(os.environ.get("BENCH_RUNS_DIR", ROOT / "runs")) / _runs_name
PRIVATE = Path(os.environ.get("BENCH_PRIVATE", ROOT / "private"))
LEDGER = Path(os.environ.get("BENCH_LEDGER", PRIVATE / "ch2-spend.jsonl"))
EXP = os.environ.get("BENCH_EXP", "")  # experiment id, e.g. N5: the cap then counts that experiment's spend only
CAP = float(os.environ.get("BENCH_CAP", "40" if EXP else "75"))
SETTINGS = ROOT / "harness" / "sandbox-settings.json"
STUB = bool(os.environ.get("BENCH_STUB"))             # no model calls at all: fake replies (see stub_models.py)
NO_COMMIT = bool(os.environ.get("BENCH_NO_COMMIT")) or STUB   # tests and smoke runs: write run folders, commit nothing

NON_DEFAULT = ([f"F{i}" for i in range(1, 8)] + [f"A{i}" for i in range(1, 8)]
               + [f"S{i}" for i in range(1, 6)] + [f"E{i}" for i in range(1, 8)]
               + [f"C{i}" for i in range(1, 14)])
# D6 (past trips left out of the list) was filed as a default before run 1. Every floor build
# listed past trips, so it is counted as a decision from run 0033 on. Its id is kept.
NON_DEFAULT = NON_DEFAULT + ["D6"]
DEFAULTS = [f"D{i}" for i in range(1, 6)]
ALL = [d for d in NON_DEFAULT if d != 'D6'] + DEFAULTS + ['D6']

HEADING_KIND = (("fork", "Fork"), ("against", "Against"), ("structural", "Structural"), ("expert", "Expert"),
                ("default", "Default"), ("cross", "Cross"))


def kinds_from_decisions(path):
    """{id: kind} read from a DECISIONS.md: a decision's kind is the heading of the table it is in
    (Forks, Against the default, Structural, Expert, Defaults). Tables under other headings are skipped."""
    out, kind = {}, None
    if not Path(path).exists():
        return out
    for line in Path(path).read_text().splitlines():
        if line.startswith("#"):
            low = line.lstrip("# ").lower()
            kind = next((k for w, k in HEADING_KIND if low.startswith(w)), None)
        m = re.match(r"\|\s*([A-Z]{1,2}\d+)\s*\|", line)
        if m and kind and m.group(1) not in out:
            out[m.group(1)] = kind
    return out


def _load_spec():
    spec = {}
    if (HIDDEN / "product.json").exists():
        spec = json.loads((HIDDEN / "product.json").read_text())
    if DOMAIN and not (spec.get("non_default") and spec.get("defaults")):
        # a condition product without ids in product.json: take them from its decision record
        kinds = kinds_from_decisions(HIDDEN / "DECISIONS.md")
        spec.setdefault("defaults", [i for i in kinds if re.fullmatch(r"[A-Z]D\d+", i)])
        spec.setdefault("non_default", [i for i in kinds if i not in spec["defaults"]])
    return spec


# Any other product states its own ids and the few product words the prompts need, in product.json.
SPEC = _load_spec()
if SPEC:
    NON_DEFAULT, DEFAULTS = list(SPEC["non_default"]), list(SPEC["defaults"])
    ALL = NON_DEFAULT + DEFAULTS
# Kind of each decision (Fork, Against, Structural, Expert, Default, Cross): product.json "kinds", else the
# DECISIONS.md headings. Never the first letter of the id.
KINDS = dict(kinds_from_decisions(HIDDEN / "DECISIONS.md"))
KINDS.update(SPEC.get("kinds", {}))
# Cross-domain decisions (the all3 condition): product.json "cross", else ids that start with X.
CROSS = list(SPEC.get("cross") or [i for i in ALL if re.fullmatch(r"X\d+", i)])


def kind_of(decision_id):
    return KINDS.get(decision_id, "Unknown")


def count_by_kind(ids):
    out = {}
    for i in ids:
        out[kind_of(i)] = out.get(kind_of(i), 0) + 1
    return out


def request_text(variant=None):
    """REQUEST.md for the product. BENCH_REQUEST_VARIANT=n (or `variant`) picks REQUEST.<n>.md when it
    exists: the all3 condition rotates the order of the three domains across repeats this way."""
    variant = variant or os.environ.get("BENCH_REQUEST_VARIANT")
    if variant and (FACING / f"REQUEST.{variant}.md").exists():
        return (FACING / f"REQUEST.{variant}.md").read_text()
    return (FACING / "REQUEST.md").read_text()


def reword(text, pairs):
    """For a product other than the first: swap the first product's words in a prompt for this one's.
    The first product's prompts are left exactly as they were run."""
    if not SPEC:
        return text
    for old, new in pairs:
        if new is None:      # nothing to say for this product: leave the first product's wording
            continue
        assert old in text, old
        text = text.replace(old, new)
    return text


def planner_context():
    """What the planner (stage 1) is shown beside the request: for a condition product, the service as it
    already runs (neutral module notes and its HTTP contract), because the request extends it."""
    if not DOMAIN or not BASE.exists():
        return "", ""
    notes = (BASE / "BASE-NOTES.md").read_text() if (BASE / "BASE-NOTES.md").exists() else ""
    contract = (BASE / "BASE-CONTRACT.md").read_text() if (BASE / "BASE-CONTRACT.md").exists() else ""
    return notes, contract


class CapReached(Exception):
    pass


def load_average():
    """1-minute load average, for the run log before and after each build and score."""
    try:
        return round(os.getloadavg()[0], 2)
    except OSError:
        return None


def _rows():
    if not LEDGER.exists():
        return []
    rows = []
    for x in LEDGER.read_text().splitlines():
        try:
            rows.append(json.loads(x))
        except ValueError:
            pass
    return [r for r in rows if not EXP or r.get("exp") == EXP]


def spent(include_reserved=True):
    """Money spent, plus (by default) money reserved by calls that have started and not been settled.
    A reservation counts at its full allowance until its call settles with a cost. Rows written before
    reservations existed have no kind and count as spent."""
    rows = _rows()
    settled = {r["rid"] for r in rows if r.get("kind") == "settle"}
    total = 0.0
    for r in rows:
        if r.get("kind") == "reserve":
            if include_reserved and r["rid"] not in settled:
                total += r.get("usd", 0)
        else:
            total += r.get("usd", 0)
    return total


def _append(row):
    PRIVATE.mkdir(exist_ok=True)
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    row = {"at": datetime.datetime.now().isoformat(timespec="seconds"), **row, **({"exp": EXP} if EXP else {})}
    with open(LEDGER, "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.write(json.dumps(row) + "\n")


def charge(what, usd):
    """Legacy: record a cost after the fact (no reservation). New code uses Reservation."""
    _append({"what": what, "usd": round(usd or 0, 4)})


class Reservation:
    """Money held for one call before it starts. settle(cost) replaces the hold with what the call cost;
    a call that reports no cost (a kill, a timeout, a bad exit) is recorded at its full reservation and
    flagged missing_cost, never as zero."""

    def __init__(self, what, allowance):
        PRIVATE.mkdir(exist_ok=True)
        self.what, self.allowance = what, round(float(allowance), 4)
        self.rid = f"{os.getpid()}-{time.time_ns()}"
        self.cost, self.missing, self.done = None, False, False
        with open(PRIVATE / ".ledger-lock", "w") as lock:   # check and write under one lock: atomic across processes
            fcntl.flock(lock, fcntl.LOCK_EX)
            now = spent()
            if now + self.allowance > CAP:
                raise CapReached(f"spent or held ${now:.2f} of ${CAP:.0f}; {what} needs ${self.allowance:.2f}")
            _append({"kind": "reserve", "rid": self.rid, "what": what, "usd": self.allowance})

    def settle(self, usd):
        if self.done:
            return self.cost
        self.missing = usd is None
        self.cost = self.allowance if self.missing else round(float(usd), 4)
        with open(PRIVATE / ".ledger-lock", "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            _append({"kind": "settle", "rid": self.rid, "what": self.what, "usd": self.cost,
                     **({"missing_cost": True} if self.missing else {})})
        self.done = True
        return self.cost


def reserve(what, allowance):
    return Reservation(what, allowance)


def room(estimate=0.0):
    """Stop before starting anything once the cap is reached or the next step would pass it."""
    now = spent()
    if now + estimate > CAP:
        raise CapReached(f"spent ${now:.2f} of ${CAP:.0f}; next step is estimated at ${estimate:.2f}")


ASK_TIMEOUT = 300  # a no-tool call takes under a minute; the pilot saw two stall for 16 minutes


def quick(cmd, cwd, compact_window=None):
    """run_session.claude with a short limit, so a stalled call is killed and tried again."""
    start = time.time()
    proc = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            start_new_session=True, env=envrecord.child_env(compact_window))
    try:
        out, err = proc.communicate(timeout=ASK_TIMEOUT)
        code = proc.returncode
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        out, err = proc.communicate()
        code, err = -9, (err or "") + "\ntimed out"
    try:
        result = json.loads(out)
    except ValueError:
        result = None
    if isinstance(result, list):
        result = next((e for e in reversed(result) if e.get("type") == "result"), None)
    return code, result, err, round(time.time() - start, 1)


CODEX_BOX = """(version 1)
(allow default)
(deny file-read* file-write* (subpath "{home}") (subpath "/Volumes"))
(allow file-read-metadata (literal "{home}"))
(allow file-read* (subpath "{home}/.codex") (subpath "{home}/.nvm"))
(allow file-write* (subpath "{home}/.codex"))
"""


CODEX_OFF = ["shell_tool", "apps", "browser_use", "computer_use", "plugins", "sleep_tool", "tool_suggest"]


def ask_codex(prompt, what, tries=3):
    """One Codex call in an empty folder. A macOS sandbox profile hides the home folder (all but
    Codex's own settings and the Node install it runs on) and other volumes, and Codex's own
    read-only sandbox is on as well. Its web search, shell and the features in CODEX_OFF are switched
    off: the answer key of this bench is in a public repository. No cost is reported, so none is charged: it is billed to the
    Codex account. The model is the one in the Codex settings unless BENCH_CODEX_MODEL is set."""
    home = os.path.expanduser("~")
    rec = {}
    for _ in range(tries):
        with tempfile.TemporaryDirectory() as empty:
            last = os.path.join(empty, "last.txt")
            cmd = ["sandbox-exec", "-p", CODEX_BOX.format(home=home), "codex", "exec", "-s", "read-only",
                   "--skip-git-repo-check", "--ephemeral", "--ignore-rules", "--json", "-o", last,
                   "-c", 'web_search="disabled"'] + [x for f in CODEX_OFF for x in ("--disable", f)]
            if os.environ.get("BENCH_CODEX_MODEL"):
                cmd += ["-m", os.environ["BENCH_CODEX_MODEL"]]
            environment = envrecord.codex_block(cmd)
            start = time.time()
            proc = subprocess.Popen(cmd + ["-"], cwd=empty, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, text=True, start_new_session=True)
            try:
                out, err = proc.communicate(prompt, timeout=ASK_TIMEOUT)
                code = proc.returncode
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                out, err = proc.communicate()
                code, err = -9, (err or "") + "\ntimed out"
            text = open(last).read() if os.path.exists(last) else ""
        events = []
        for line in (out or "").splitlines():
            try:
                events.append(json.loads(line))
            except ValueError:
                pass
        kinds = [e.get("item", {}).get("type") for e in events if e.get("type") == "item.completed"]
        usage = next((e.get("usage") for e in reversed(events) if e.get("type") == "turn.completed"), None)
        charge(what, 0)
        rec = {"what": what, "model": "codex:" + (os.environ.get("BENCH_CODEX_MODEL") or "settings default"),
               "exit_code": code, "wall_seconds": round(time.time() - start, 1), "cost_usd": 0, "usage": usage,
               "commands_tried": sum(1 for k in kinds if k not in ("agent_message", "reasoning")),
               "environment": environment, "text": text, "stderr_tail": (err or "")[-500:] if code else ""}
        if rec["text"]:
            break
        if "429" in (out or "") + (err or ""):  # Codex is rate limited: wait before the next try
            rec["rate_limited"] = True
            time.sleep(90)
    return rec["text"], rec


def ask(prompt, model, system=None, what="call", budget="2", tries=3, compact_window=None):
    """One model call with no tools, in an empty folder. Returns (text, record)."""
    if model == "codex":
        return ask_codex(prompt if not system else system + "\n\n" + prompt, what, tries)
    cmd = ["claude", "-p", prompt, "--model", model, "--restricted", "--tools", "",
           "--strict-mcp-config", "--disable-slash-commands", "--permission-prompts", "none",
           "--max-budget-usd", str(budget), "--output-format", "json", "--effort", run_session.effort_for(model)]
    if system:
        cmd += ["--system-prompt", system]
    pin = {"compact_window": compact_window} if compact_window else {}
    rec = {}
    for _ in range(tries):
        held = reserve(what, float(budget))   # the call's whole allowance, held before it starts; a retry holds again
        try:
            with tempfile.TemporaryDirectory() as empty:
                code, result, err, wall = quick(cmd, empty, **pin)
        except BaseException:
            held.settle(None)
            raise
        result = result or {}
        cost = held.settle(result.get("total_cost_usd"))
        rec = {"what": what, "model": model, "exit_code": code, "wall_seconds": wall,
               "cost_usd": cost, "usage": result.get("usage"), **({"missing_cost": True} if held.missing else {}),
               "models": sorted(result.get("modelUsage") or {}),
               "environment": envrecord.claude_block(cmd, result, compact_window),
               "text": result.get("result") or "", "stderr_tail": err[-500:] if code else ""}
        if rec["text"]:
            break
    return rec["text"], rec


def json_in(text, opener="["):
    """The first JSON array (or object) found in a model's reply, or None."""
    closer = "]" if opener == "[" else "}"
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M)
    start = text.find(opener)
    while start != -1:
        end = text.rfind(closer)
        while end > start:
            try:
                return json.loads(text[start:end + 1])
            except ValueError:
                end = text.rfind(closer, start, end)
        start = text.find(opener, start + 1)
    return None


def ask_json(prompt, model, system=None, what="call", opener="[", budget="2"):
    """Ask until the reply holds JSON of the wanted shape (two tries). Returns (value, records)."""
    records = []
    for _ in range(2):
        text, rec = ask(prompt, model, system, what, budget)
        records.append(rec)
        value = json_in(text, opener)
        if value is not None:
            return value, records
    return None, records


def sh(*cmd, cwd=ROOT):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


@contextlib.contextmanager
def locked():
    PRIVATE.mkdir(parents=True, exist_ok=True)
    with open(PRIVATE / ".lock", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def cli_version():
    """The model runner's version, so a later shift in results can be checked against it."""
    if STUB:
        return "stub"
    try:
        return subprocess.run(["claude", "--version"], capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception:
        return "unknown"


def environment():
    """What could move results from outside the bench: the effort passed to each model, the effort
    values in the owner's settings (not used once effort is passed, kept to show a change), and how
    busy the machine was when the run began."""
    try:
        own = json.loads((Path.home() / ".claude" / "settings.json").read_text())
        own = {"effortLevel": own.get("effortLevel"), "modelSettings": own.get("modelSettings")}
    except Exception:
        own = None
    return {**envrecord.host(), "auto_compact_window_pinned": envrecord.window(),
            "env_launch_shell": sorted(envrecord._named(os.environ)), "effort_passed": dict(run_session.EFFORT, default="medium", override=os.environ.get("BENCH_EFFORT")),
            "owner_settings_effort": own}


def frozen_commit():
    return sh("git", "rev-parse", "HEAD").stdout.strip()


class RunFolder:
    """runs/ch2/NNNN-<name>/, committed when it starts and when it ends. Nothing is pushed."""

    def __init__(self, name, readme, manifest):
        with locked():
            RUNS.mkdir(parents=True, exist_ok=True)
            n = max([int(p.name[:4]) for p in RUNS.iterdir() if p.name[:4].isdigit()] or [0]) + 1
            self.dir = RUNS / f"{n:04d}-{name}"
            self.dir.mkdir()
            self.name = self.dir.name
            self.write("README.md", readme)
            self.write("manifest.json", dict(manifest, run=self.name, frozen_commit=frozen_commit(), cli_version=cli_version(), environment=environment(),
                                             started=datetime.datetime.now().isoformat(timespec="seconds")))
            self.commit(f"ch2 run {self.name}: start")

    def write(self, rel, value):
        p = self.dir / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        text = value if isinstance(value, str) else json.dumps(value, indent=1)
        p.write_text(text.replace(str(Path.home()), "~"))
        return p

    def commit(self, message):
        if NO_COMMIT:
            return
        sh("git", "add", "--", str(self.dir))
        sh("git", "-c", "user.name=bench", "-c", "user.email=bench@example.invalid", "commit", "-qm", message,
           "--", str(self.dir))

    def finish(self, summary):
        self.write("summary.json", summary)
        scrub(self.dir)
        leaks = [t for t in scrub_terms()
                 if sh("grep", "-rIil", "--", t, str(self.dir)).stdout.strip()]
        if leaks:
            self.write("NOT-COMMITTED.txt", "a personal term is still in this folder; not committed\n")
            return False
        with locked():
            self.commit(f"ch2 run {self.name}: end")
        return True


class StepLog:
    """One line per build or score step in a run's `steps.jsonl`: what, wall time, cost, and the 1-minute
    load average just before and after, so a score that moved can be read against how busy the machine was."""

    def __init__(self, folder_dir, extra_path=None):
        self.paths = [Path(folder_dir) / "steps.jsonl"] + ([Path(extra_path)] if extra_path else [])

    def write(self, row):
        row = {"at": datetime.datetime.now().isoformat(timespec="seconds"), **row}
        for p in self.paths:
            p.parent.mkdir(parents=True, exist_ok=True)
            with open(p, "a") as f:
                f.write(json.dumps(row) + "\n")

    @contextlib.contextmanager
    def step(self, name, **info):
        row = {"step": name, "load_before": load_average(), "started": datetime.datetime.now().isoformat(timespec="seconds"),
               **info}
        t0 = time.time()
        box = {}
        try:
            yield box
        finally:
            row.update(wall_seconds=round(time.time() - t0, 1), load_after=load_average(), **box)
            for p in self.paths:
                p.parent.mkdir(parents=True, exist_ok=True)
                with open(p, "a") as f:
                    f.write(json.dumps(row) + "\n")


if STUB:
    import stub_models  # noqa: E402  (replaces quick and run_session.claude with fakes; no model is called)
    stub_models.install(sys.modules[__name__])
