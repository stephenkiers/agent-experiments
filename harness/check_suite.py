#!/usr/bin/env python3
"""Check the hidden tests themselves: the reference build must pass everything, repeatedly,
and each known bug (mutant) must fail the tests it is meant to fail."""
import json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REF = ROOT / "hidden" / "reference"
MUTANTS = {  # mutant -> a test that must fail
    "dup_scoring": "test_feedback_matches_secret_over_many_games",
    "max10": "test_K2_player_gets_8_guesses",
    "invalid_consumes": "test_K3_invalid_guess_keeps_the_turn",
    "case_sensitive": "test_K4_input_case_does_not_matter",
    "no_dup_secrets": "test_K1_secret_may_repeat_a_colour",
    "reveal_early": "test_K5_secret_hidden_while_in_progress",
    "no_reveal_on_loss": "test_K5_secret_shown_after_a_loss",
    "guess_after_end": "test_guess_on_finished_game_is_409",
    # milestone 2
    "host_first": "test_K6_joiner_guesses_first",
    "no_equal_turns": "test_K7_second_player_gets_reply_guess",
    "secret_change_allowed": "test_K9_secret_is_locked_during_setup",
    "duel_case_sensitive": "test_K10_letter_case_does_not_matter",
    "invalid_passes_turn": "test_K10_invalid_guess_keeps_the_turn",
    "leak_secret": "test_no_secret_before_finish",
    "turn_not_enforced": "test_guess_out_of_turn_is_409",
    "lobby_shows_full": "test_lobby_lists_only_waiting",
    "no_auth": "test_missing_token_is_401",
}
ALSO = {"max10": "test_K8_eight_guesses_each_then_draw"}  # a second test the mutant must fail


def run(env=()):
    cmd = [sys.executable, str(ROOT / "harness" / "score.py"), str(REF), "--milestone", "m2"]
    for e in env:
        cmd += ["--env", e]
    return json.loads(subprocess.run(cmd, capture_output=True, text=True).stdout)


ok = True
repeats = int(sys.argv[1]) if len(sys.argv) > 1 else 10
for i in range(repeats):
    r = run()
    if r.get("failed") or not r.get("started"):
        ok = False
        print(f"reference run {i + 1}: FAILED {r.get('failed')} {r.get('details')}")
print(f"reference: {repeats} runs, {'all clean' if ok else 'see failures above'}")
for mutant, must_fail in MUTANTS.items():
    r = run([f"MUTANT={mutant}"])
    caught = must_fail in r.get("failed", []) and ALSO.get(mutant, must_fail) in r.get("failed", [])
    ok = ok and caught
    print(f"mutant {mutant}: {'caught' if caught else 'MISSED'}; failed {r.get('failed')}")
sys.exit(0 if ok else 1)
