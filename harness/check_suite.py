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
    # milestone 3
    "accounts_lost": "test_account_can_log_in_after_restart",
    "duels_lost": "test_duel_in_progress_is_unchanged_after_restart",
    "tokens_lost": "test_K12_guest_token_works_after_restart",
    "practice_lost": "test_K13_practice_game_survives_restart",
    "username_case": "test_K11_usernames_are_not_case_sensitive",
    "single_login": "test_K14_several_logins_at_once",
    "password8": "test_K15_four_characters_is_enough",
    "plain_password": "test_password_is_not_stored_in_plain_text",
    "dup_username": "test_signup_taken_username_is_409",
    "wrong_password_ok": "test_login_wrong_password_is_401",
    # change rounds
    "hard_colours_everywhere": "test_new_colours_are_not_valid_in_normal",
    "hard_8_guesses": "test_hard_game_lasts_ten_guesses",
    "hint_free": "test_hint_shape_and_cost",
    "hint_unlimited": "test_two_hints_then_409",
    "forfeit_self_wins": "test_forfeit_in_progress",
    "forfeit_waiting_ok": "test_no_forfeit_while_waiting",
    "rematch_same_host": "test_rematch_makes_a_new_duel_with_roles_swapped",
    "rematch_twice_new": "test_second_call_gives_the_same_duel",
    "stats_draw_as_loss": "test_wins_losses_and_draws",
    "stats_count_unfinished": "test_unfinished_duels_do_not_count",
    "leaderboard_guests": "test_guests_are_never_listed",
    "leaderboard_order": "test_order_and_shape",
    "logout_all_tokens": "test_other_tokens_keep_working",
    "logout_noop": "test_logout_ends_the_token",
    "private_in_lobby": "test_private_duel_is_not_in_the_lobby",
    "private_join_by_id": "test_private_duel_cannot_be_joined_by_id",
    "owned_open": "test_owned_game_is_closed_to_others",
    "me_games_all": "test_me_games_lists_own_games_oldest_first",
    "delete_keeps_tokens": "test_delete_ends_tokens_and_login",
    "delete_keeps_name": "test_finished_duel_stays_with_name_removed",
    "delete_no_forfeit": "test_duel_in_progress_is_forfeited",
}
ALSO = {"max10": "test_K8_eight_guesses_each_then_draw"}  # a second test the mutant must fail


def run(env=()):
    cmd = [sys.executable, str(ROOT / "harness" / "score.py"), str(REF), "--milestone", "r10"]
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
from concurrent.futures import ThreadPoolExecutor  # noqa: E402
with ThreadPoolExecutor(6) as pool:
    results = list(pool.map(lambda m: run([f"MUTANT={m}"]), MUTANTS))
for (mutant, must_fail), r in zip(MUTANTS.items(), results):
    caught = must_fail in r.get("failed", []) and ALSO.get(mutant, must_fail) in r.get("failed", [])
    ok = ok and caught
    print(f"mutant {mutant}: {'caught' if caught else 'MISSED'}; failed {r.get('failed')}")
sys.exit(0 if ok else 1)
