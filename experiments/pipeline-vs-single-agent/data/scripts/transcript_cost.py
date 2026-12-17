#!/usr/bin/env python3
"""Price Claude Code session transcripts (for the cowboy arm, which records no cost).

Usage: transcript_cost.py <worktree path> [--since ISO]
Reads <home>/.claude/projects/<encoded worktree>/*.jsonl and subagents/**.jsonl, counts each
assistant message id once, and prices usage per model.

Prices: claude-api skill table cached 2026-11-03, $/1M tokens. Cache writes use the
standard multipliers (5m = 1.25x input, 1h = 2x input); cache read is the listed rate,
or 0.1x input where the table lists none (Haiku). Haiku's >100K-prompt tier is ignored.
"""
import json
import sys
from pathlib import Path

PRICES = {  # input, output, cache read
    "opus-5-5": (4.0, 20.0, 0.20),
    "sonnet-5-5": (2.0, 10.0, 0.10),
    "haiku-5-5": (0.10, 0.50, 0.01),
    "fable-5-2": (8.0, 40.0, 0.20),
}


def rate(model: str):
    for key, p in PRICES.items():
        if key in model:
            return p
    return None


def main() -> int:
    wt = Path(sys.argv[1]).resolve()
    since = sys.argv[sys.argv.index("--since") + 1] if "--since" in sys.argv else ""
    enc = str(wt).replace("/", "-").replace(".", "-")
    root = Path.home() / ".claude" / "projects" / enc
    if not root.is_dir():
        print(json.dumps({"error": f"no transcripts at {root}"}))
        return 1
    seen: set = set()
    per: dict = {}
    unknown: dict = {}
    for f in root.rglob("*.jsonl"):
        for line in f.open(encoding="utf-8", errors="replace"):
            try:
                row = json.loads(line)
            except ValueError:
                continue
            msg = row.get("message") or {}
            usage = msg.get("usage")
            if row.get("type") != "assistant" or not usage:
                continue
            if since and row.get("timestamp", "") < since:
                continue
            mid = msg.get("id") or row.get("uuid")
            if mid in seen:
                continue
            seen.add(mid)
            model = msg.get("model", "?")
            p = rate(model)
            if p is None:
                unknown[model] = unknown.get(model, 0) + 1
                continue
            cc = usage.get("cache_creation") or {}
            w5 = cc.get("ephemeral_5m_input_tokens")
            w1 = cc.get("ephemeral_1h_input_tokens")
            if w5 is None and w1 is None:
                w5, w1 = usage.get("cache_creation_input_tokens", 0), 0
            inp, out, cr = p
            cost = (usage.get("input_tokens", 0) * inp + usage.get("output_tokens", 0) * out
                    + (w5 or 0) * inp * 1.25 + (w1 or 0) * inp * 2
                    + usage.get("cache_read_input_tokens", 0) * cr) / 1e6
            d = per.setdefault(model, {"messages": 0, "usd": 0.0})
            d["messages"] += 1
            d["usd"] += cost
    total = round(sum(d["usd"] for d in per.values()), 2)
    for d in per.values():
        d["usd"] = round(d["usd"], 2)
    print(json.dumps({"usd": total, "by_model": per, "unpriced_models": unknown}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
