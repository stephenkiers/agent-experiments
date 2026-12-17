#!/usr/bin/env python3
"""Free tests for harness/envrecord.py: no model is called. python3 harness/test_envrecord.py"""
import json, os, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import envrecord, run_session  # noqa: E402

SHELL = {"PATH": "/usr/bin", "ANTHROPIC_API_KEY": "sk-secret-1", "CLAUDE_CODE_OAUTH_TOKEN": "tok-secret-2",
         "ANTHROPIC_MODEL": "claude-other", "CLAUDE_CODE_AUTO_COMPACT_WINDOW": "100000", "CLAUDE_EFFORT": "max",
         "CLAUDECODE": "1", "DISABLE_AUTO_COMPACT": "1", "BENCH_EXP": "T1", "BENCH_LEDGER": "/somewhere/x",
         "CLAUDE_CODE_MESSAGING_TOKEN": "tok-secret-3"}


class Env(unittest.TestCase):
    def setUp(self):
        patch = mock.patch.dict(os.environ, SHELL, clear=True)
        patch.start()
        self.addCleanup(patch.stop)

    def test_child_env_keeps_sign_in_and_drops_the_rest(self):
        env = envrecord.child_env()
        self.assertEqual(sorted(env), ["ANTHROPIC_API_KEY", "BENCH_EXP", "BENCH_LEDGER", "CLAUDE_CODE_OAUTH_TOKEN", "PATH"])

    def test_window_is_passed_only_when_pinned(self):
        self.assertEqual(envrecord.child_env(200000)[envrecord.WINDOW_VAR], "200000")
        os.environ["BENCH_COMPACT_WINDOW"] = "300000"
        self.assertEqual(envrecord.child_env()[envrecord.WINDOW_VAR], "300000")

    def test_block_holds_no_secret_or_home_path(self):
        cmd = ["claude", "-p", "PROMPT-TEXT", "--model", "sonnet", "--system-prompt", "SYSTEM-TEXT", "--effort", "medium",
               "--settings", str(envrecord.SANDBOX_SETTINGS)]
        with mock.patch.object(envrecord, "_version", return_value="x"):
            block = envrecord.claude_block(cmd, {"modelUsage": {"m": {"contextWindow": 1000000}}}, 200000)
        text = json.dumps(block)
        for bad in ("secret", "PROMPT-TEXT", "SYSTEM-TEXT", str(Path.home()), "/Users/"):
            self.assertNotIn(bad, text)
        self.assertEqual(block["context_window"], {"m": 1000000})
        self.assertEqual(block["auto_compact_window_pinned"], 200000)
        self.assertEqual(block["env_session"]["CLAUDE_CODE_AUTO_COMPACT_WINDOW"], "200000")
        self.assertIsNone(block["env_session"]["ANTHROPIC_API_KEY"])
        self.assertIn("ANTHROPIC_MODEL", block["env_removed"])
        self.assertEqual(block["settings"]["file"], "harness/sandbox-settings.json")
        self.assertIn("sandbox", block["settings"]["contents"])

    def test_session_is_started_with_the_child_env(self):
        out = run_session.claude([sys.executable, "-c",
                                  "import os,json;print(json.dumps({'type':'result','env':sorted(os.environ)}))"],
                                 ".", compact_window=200000)[1]["env"]
        self.assertIn(envrecord.WINDOW_VAR, out)
        self.assertNotIn("ANTHROPIC_MODEL", out)


class Transcript(unittest.TestCase):
    def test_facts(self):
        def reply(i, tokens):
            return {"type": "assistant", "version": "9.9", "effort": "medium", "requestId": i,
                    "message": {"id": i, "model": "m1", "usage": {"input_tokens": 1, "cache_read_input_tokens": tokens}}}
        rows = [{"type": "session-owner", "accountUuid": "ACCOUNT"},
                {"type": "api-request-shape", "shape": {"system": [{"text": "s"}], "tools": [{"name": "Read"}]}},
                reply("a", 10), reply("a", 10), reply("b", 500),
                {"type": "system", "subtype": "compact_boundary",
                 "compactMetadata": {"trigger": "auto", "preTokens": 501, "postTokens": 20}},
                reply("c", 30)]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "s.jsonl"
            path.write_text("\n".join(map(json.dumps, rows)))
            got = envrecord.facts([path])
        self.assertEqual((got["peak_context_tokens"], got["compaction_count"], got["api_calls"]), (501, 1, 3))
        self.assertEqual((got["models"], got["effort"], got["tools"]), (["m1"], ["medium"], ["Read"]))
        self.assertEqual(got["system_prompt_sha256"], [envrecord.sha("s")])
        self.assertNotIn("ACCOUNT", json.dumps(got))


if __name__ == "__main__":
    unittest.main()
