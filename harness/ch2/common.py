"""Shared by the chapter 2 scripts: model calls, the spend ledger and its cap, run folders."""
import contextlib, datetime, fcntl, json, os, re, signal, subprocess, sys, tempfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "harness"))
import envrecord  # noqa: E402
import run_session  # noqa: E402,F401
from run_arm import scrub, scrub_terms  # noqa: E402

PRODUCT = os.environ.get("BENCH_PRODUCT", "signup")  # the first product; a second lives beside it
FACING = ROOT / "agent-facing" / "ch2" / PRODUCT
HIDDEN = ROOT / "hidden" / "ch2" / PRODUCT
PROMPTS = ROOT / "harness" / "ch2" / "prompts"
RUNS = ROOT / "runs" / ("ch2" if PRODUCT == "signup" else f"ch2-{PRODUCT}")
PRIVATE = ROOT / "private"
LEDGER = Path(os.environ.get("BENCH_LEDGER", PRIVATE / "ch2-spend.jsonl"))
EXP = os.environ.get("BENCH_EXP", "")  # experiment id, e.g. N5: the cap then counts that experiment's spend only
CAP = float(os.environ.get("BENCH_CAP", "40" if EXP else "75"))
SETTINGS = ROOT / "harness" / "sandbox-settings.json"

NON_DEFAULT = ([f"F{i}" for i in range(1, 8)] + [f"A{i}" for i in range(1, 8)]
               + [f"S{i}" for i in range(1, 6)] + [f"E{i}" for i in range(1, 8)]
               + [f"C{i}" for i in range(1, 14)])
# D6 (past trips left out of the list) was filed as a default before run 1. Every floor build
# listed past trips, so it is counted as a decision from run 0033 on. Its id is kept.
NON_DEFAULT = NON_DEFAULT + ["D6"]
DEFAULTS = [f"D{i}" for i in range(1, 6)]
ALL = [d for d in NON_DEFAULT if d != 'D6'] + DEFAULTS + ['D6']
# Any other product states its own ids and the few product words the prompts need, in product.json.
SPEC = json.loads((HIDDEN / "product.json").read_text()) if (HIDDEN / "product.json").exists() else {}
if SPEC:
    NON_DEFAULT, DEFAULTS = list(SPEC["non_default"]), list(SPEC["defaults"])
    ALL = NON_DEFAULT + DEFAULTS


def reword(text, pairs):
    """For a product other than the first: swap the first product's words in a prompt for this one's.
    The first product's prompts are left exactly as they were run."""
    if not SPEC:
        return text
    for old, new in pairs:
        assert old in text, old
        text = text.replace(old, new)
    return text


class CapReached(Exception):
    pass


def spent():
    if not LEDGER.exists():
        return 0.0
    rows = [json.loads(x) for x in LEDGER.read_text().splitlines() if x.strip()]
    return sum(r.get("usd", 0) for r in rows if not EXP or r.get("exp") == EXP)


def charge(what, usd):
    LEDGER.parent.mkdir(exist_ok=True)
    with open(LEDGER, "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.write(json.dumps({"at": datetime.datetime.now().isoformat(timespec="seconds"),
                            "what": what, "usd": round(usd or 0, 4), **({"exp": EXP} if EXP else {})}) + "\n")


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
    pin = {"compact_window": compact_window} if compact_window else {}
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
    room(0.05)
    cmd = ["claude", "-p", prompt, "--model", model, "--restricted", "--tools", "",
           "--strict-mcp-config", "--disable-slash-commands", "--permission-prompts", "none",
           "--max-budget-usd", str(budget), "--output-format", "json", "--effort", run_session.effort_for(model)]
    if system:
        cmd += ["--system-prompt", system]
    rec = {}
    for _ in range(tries):
        with tempfile.TemporaryDirectory() as empty:
            code, result, err, wall = quick(cmd, empty, **pin)
        result = result or {}
        charge(what, result.get("total_cost_usd"))
        rec = {"what": what, "model": model, "exit_code": code, "wall_seconds": wall,
               "cost_usd": result.get("total_cost_usd") or 0, "usage": result.get("usage"),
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
    PRIVATE.mkdir(exist_ok=True)
    with open(PRIVATE / ".lock", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def cli_version():
    """The model runner's version, so a later shift in results can be checked against it."""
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
