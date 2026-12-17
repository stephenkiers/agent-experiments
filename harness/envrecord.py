"""What a model call ran under: the `environment` block saved with every run and call.

Nothing here may carry a token, key, email, account name or home path. Environment variables are
listed by name; a value is kept only for the names in VALUES. Session transcripts name the
experimenter, so only derived fields (counts, sizes, hashes, ids) are taken from them.

The fields are described in CONTRIBUTING.md, "What each run records"."""
import datetime, hashlib, json, os, platform, subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SANDBOX_SETTINGS = REPO / "harness" / "sandbox-settings.json"
PREFIXES = ("CLAUDE", "ANTHROPIC_", "BENCH_")
WINDOW_VAR = "CLAUDE_CODE_AUTO_COMPACT_WINDOW"
# Set on every session: the CLI offers its advisor tool even under --restricted. Documented at
# https://code.claude.com/docs/en/advisor
NO_ADVISOR_VAR = "CLAUDE_CODE_DISABLE_ADVISOR_TOOL"
# Also change how a session behaves, without the prefixes.
BEHAVIOUR = ("DISABLE_AUTO_COMPACT", "DISABLE_COMPACT", "MAX_THINKING_TOKENS", "DISABLE_INTERLEAVED_THINKING",
             "DISABLE_PROMPT_CACHING", "MAX_MCP_OUTPUT_TOKENS", "BASH_DEFAULT_TIMEOUT_MS", "BASH_MAX_TIMEOUT_MS")
# Needed to sign in or reach the model: passed through to the session. Their values are never recorded.
AUTH = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL", "ANTHROPIC_CUSTOM_HEADERS",
        "CLAUDE_CODE_OAUTH_TOKEN", "CLAUDE_CODE_OAUTH_REFRESH_TOKEN", "CLAUDE_CONFIG_DIR",
        "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY",
        "CLAUDE_CODE_SKIP_BEDROCK_AUTH", "CLAUDE_CODE_SKIP_VERTEX_AUTH", "CLAUDE_CODE_SKIP_FOUNDRY_AUTH",
        "CLAUDE_CODE_CLIENT_CERT", "CLAUDE_CODE_CLIENT_KEY", "CLAUDE_CODE_CLIENT_KEY_PASSPHRASE",
        "CLAUDE_CODE_API_KEY_HELPER_TTL_MS", "CLAUDE_CODE_TMPDIR")
AUTH_PREFIXES = ("ANTHROPIC_BEDROCK_", "ANTHROPIC_VERTEX_", "ANTHROPIC_FOUNDRY_")
# The only variables whose values are recorded.
VALUES = (WINDOW_VAR, NO_ADVISOR_VAR, "CLAUDE_EFFORT", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_MAX_OUTPUT_TOKENS",
          "CLAUDE_CODE_SUBAGENT_MODEL", "ANTHROPIC_MODEL", "ANTHROPIC_SMALL_FAST_MODEL",
          "ANTHROPIC_DEFAULT_OPUS_MODEL", "ANTHROPIC_DEFAULT_SONNET_MODEL", "ANTHROPIC_DEFAULT_HAIKU_MODEL",
          "BENCH_EFFORT", "BENCH_EXP", "BENCH_CAP", "BENCH_PRODUCT", "BENCH_CODEX_MODEL",
          "BENCH_COMPACT_WINDOW", "BENCH_REQUEST_VARIANT", "BENCH_STUB", "BENCH_NO_COMMIT") + BEHAVIOUR


def window(compact_window=None):
    """The auto-compact window pinned for a call: the argument, else BENCH_COMPACT_WINDOW, else none."""
    value = compact_window or os.environ.get("BENCH_COMPACT_WINDOW")
    return int(value) if value else None


def _auth(name):
    return name in AUTH or name.startswith(AUTH_PREFIXES)


def _removed(name):
    if name.startswith("BENCH_") or _auth(name):
        return False
    return name.startswith(PREFIXES) or name in BEHAVIOUR


def child_env(compact_window=None):
    """The environment a Claude session is started with: the launching shell's, less any CLAUDE_* or
    ANTHROPIC_* variable not needed to sign in, with the advisor tool off, plus the pinned window if there is one."""
    env = {k: v for k, v in os.environ.items() if not _removed(k)}
    env[NO_ADVISOR_VAR] = "1"
    if window(compact_window):
        env[WINDOW_VAR] = str(window(compact_window))
    return env


def _named(env):
    return {k: (env[k] if k in VALUES else None) for k in sorted(env) if k.startswith(PREFIXES) or k in BEHAVIOUR}


def _version(cmd):
    if os.environ.get("BENCH_STUB"):
        return "stub"
    try:
        return subprocess.run([cmd, "--version"], capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception:
        return "unknown"


def host():
    """The machine and the launching shell."""
    return {"os": f"{platform.system()} {platform.release()} {platform.machine()}",
            "macos": platform.mac_ver()[0] or None, "python": platform.python_version(),
            "cpus": os.cpu_count(), "load_average": [round(x, 2) for x in os.getloadavg()],
            "date": datetime.datetime.now().astimezone().isoformat(timespec="seconds")}


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def projects_dir():
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"


def facts(paths):
    """Derived fields from a session's transcript files (the main one and any subagents')."""
    versions, models, efforts, advisors, tools, systems, shapes, snapshots = (set() for _ in range(8))
    compactions, params, peak, calls, cost, first, advisor_calls = [], {}, 0, set(), None, None, 0
    for path in paths:
        side = "subagents" in Path(path).parts
        for line in Path(path).read_text(errors="replace").splitlines():
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if not isinstance(d, dict):
                continue
            kind = d.get("type")
            if d.get("version"):
                versions.add(d["version"])
            if d.get("timestamp") and (first is None or d["timestamp"] < first):
                first = d["timestamp"]
            if kind == "system" and d.get("subtype") == "compact_boundary":
                m = d.get("compactMetadata") or {}
                compactions.append({"trigger": m.get("trigger"), "pre_tokens": m.get("preTokens"),
                                    "post_tokens": m.get("postTokens")})
            elif kind == "cost-state":
                cost = d.get("totalCostUSD")
            elif kind == "api-request":
                p = d.get("params") or {}
                for key in ("max_tokens", "thinking", "context_management", "betas"):
                    if key in p:
                        params[key] = p[key]
            elif kind == "api-request-shape":
                shape = d.get("shape") or {}
                system = "\n".join(b.get("text", "") for b in shape.get("system") or [])
                if system:
                    systems.add(sha(system))
                if shape.get("tools") is not None:
                    tools.update(t.get("name") or t.get("type") for t in shape["tools"])
                    shapes.add(sha(json.dumps(shape["tools"], sort_keys=True)))
            elif kind == "attachment" and (d.get("attachment") or {}).get("type") == "prompt_snapshot":
                a = d["attachment"]
                if a.get("systemPrompt"):
                    snapshots.add(sha("\n".join(map(str, a["systemPrompt"]))))
                for t in a.get("tools") or []:
                    snapshots_tool = t.get("name") if isinstance(t, dict) else t
                    tools.add(snapshots_tool)
            elif kind == "assistant":
                m = d.get("message") or {}
                if m.get("model") in (None, "<synthetic>"):
                    continue
                models.add(m["model"])
                if d.get("effort"):
                    efforts.add(d["effort"])
                if d.get("advisorModel"):
                    advisors.add(d["advisorModel"])
                for b in m.get("content") or []:
                    if isinstance(b, dict) and b.get("name") == "advisor":
                        advisor_calls += 1
                u = m.get("usage") or {}
                calls.add((m.get("id"), d.get("requestId")))
                if not side:
                    peak = max(peak, sum(u.get(k) or 0 for k in
                                         ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")))
    out = {"cli_version": sorted(versions), "models": sorted(models), "effort": sorted(efforts),
           "peak_context_tokens": peak or None, "compaction_count": len(compactions), "compactions": compactions,
           "api_calls": len(calls), "tools": sorted(t for t in tools if t),
           "advisor_model": sorted(advisors), "advisor_calls": advisor_calls, "started": first,
           "session_cost_usd": cost, "request_params": params}
    if systems:
        out["system_prompt_sha256"], out["tools_sha256"] = sorted(systems), sorted(shapes)
    elif snapshots:  # older CLI versions keep only this copy of the prompt; its hashes are not comparable
        out["system_snapshot_sha256"] = sorted(snapshots)
    return out


def session_files(session_id):
    main = sorted(projects_dir().glob(f"*/{session_id}.jsonl"))
    return main + sorted(q for p in main for q in (p.parent / session_id).rglob("*.jsonl"))


def _settings(cmd):
    if "--settings" not in cmd:
        return None
    path = Path(cmd[cmd.index("--settings") + 1])
    if not path.is_file():
        return {"file": path.name, "sha256": None}
    text = path.read_text()
    own = path.resolve() == SANDBOX_SETTINGS
    out = {"file": str(path.resolve().relative_to(REPO)) if own else path.name, "sha256": sha(text)}
    if own:
        out["contents"] = json.loads(text)
    return out


def _flags(cmd):
    """The command line without the prompt, with the system prompt as a hash and no paths."""
    out, hide = [], None
    for part in cmd[1:]:
        if hide == "-p":
            part = "<prompt>"
        elif hide == "--system-prompt":
            part = "sha256:" + sha(part)
        elif hide == "--settings":
            part = Path(part).name
        out.append(part)
        hide = part if part in ("-p", "--system-prompt", "--settings") else None
    return out


def claude_block(cmd, result=None, compact_window=None):
    """The environment block for one `claude` call. result is the CLI's result event, if it gave one."""
    result = result or {}
    env = child_env(compact_window)
    usage = result.get("modelUsage") or {}
    block = {"runner": "claude", "cli_version": _version(cmd[0]), **host(),
             "model_requested": cmd[cmd.index("--model") + 1] if "--model" in cmd else None,
             "models": sorted(usage),
             "effort_passed": cmd[cmd.index("--effort") + 1] if "--effort" in cmd else None,
             "context_window": {m: u.get("contextWindow") for m, u in usage.items()},
             "auto_compact_window_pinned": window(compact_window),
             "advisor_tool_disabled": env.get(NO_ADVISOR_VAR) == "1",
             "flags": _flags(cmd), "settings": _settings(cmd),
             "env_launch_shell": sorted(_named(os.environ)),
             "env_removed": sorted(k for k in os.environ if _removed(k) and env.get(k) != os.environ[k]),
             "env_session": _named(env), "transcript": None}
    try:
        files = session_files(result["session_id"]) if result.get("session_id") else []
        if files:
            block["transcript"] = facts(files)  # a resumed session: includes its earlier turns
    except Exception as e:  # recording must never lose a paid call
        block["transcript_error"] = type(e).__name__
    return block


def codex_block(cmd):
    """Model and reasoning effort for a Codex call: from the flags, else the two keys of the Codex
    settings file that set them. Nothing else in that file is read into the record."""
    own = {}
    try:
        import tomllib
        own = tomllib.loads((Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "config.toml").read_text())
        own = dict(own, **own.get("profiles", {}).get(own.get("profile"), {}))
    except Exception:
        own = {}
    flag = cmd[cmd.index("-m") + 1] if "-m" in cmd else None
    return {"runner": "codex", "cli_version": _version("codex"), **host(),
            "model": flag or own.get("model"), "model_from": "flag" if flag else "codex settings file",
            "reasoning_effort": own.get("model_reasoning_effort"),
            "env_launch_shell": sorted(_named(os.environ))}
