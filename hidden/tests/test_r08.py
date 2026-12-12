"""Hidden black-box tests for change round 8: private duels. Never shown to an agent under test."""
import unittest
import bench
from bench import A, B, MISS, HA, HB, HMISS, HARD, P, Acct, Duel, beat, call, ref_score, uname  # noqa: F401

import re


def lobby_ids():
    return [x["id"] for x in P().get("/lobby")[1]["duels"]]


class Private(unittest.TestCase):
    def test_private_duel_has_a_code(self):
        host = P()
        status, state = host.post("/duels", {"private": True})
        self.assertEqual((status, state["status"], state["private"]), (201, "waiting", True))
        self.assertTrue(re.fullmatch(r"[A-Z0-9]{6}", state["code"]), state["code"])
        self.assertEqual(host.get(f"/duels/{state['id']}")[1]["code"], state["code"])

    def test_public_duel_has_no_code(self):
        for body in ({}, {"private": False}):
            _, state = P().post("/duels", body)
            self.assertEqual((state["private"], state["code"]), (False, None))
            self.assertIn(state["id"], lobby_ids())

    def test_private_duel_is_not_in_the_lobby(self):
        _, state = P().post("/duels", {"private": True})
        self.assertNotIn(state["id"], lobby_ids())

    def test_private_duel_cannot_be_joined_by_id(self):
        host = P()
        _, state = host.post("/duels", {"private": True})
        self.assertEqual(P().post(f"/duels/{state['id']}/join")[0], 403)
        self.assertEqual(host.get(f"/duels/{state['id']}")[1]["status"], "waiting")

    def test_join_by_code_in_any_letter_case(self):
        host, friend = P("Ada"), P("Grace")
        _, state = host.post("/duels", {"private": True})
        status, joined = friend.post("/duels/join-by-code", {"code": state["code"].lower()})
        self.assertEqual((status, joined["id"], joined["status"]), (200, state["id"], "setup"))
        self.assertEqual([p["playerId"] for p in joined["players"]], [host.id, friend.id])
        d = Duel.__new__(Duel)
        d.host, d.joiner = host, friend
        d.adopt(state["id"], "in_progress").win(friend)
        self.assertEqual(d.state()["winner"], friend.id)

    def test_join_by_code_errors(self):
        host = P()
        _, state = host.post("/duels", {"private": True})
        self.assertEqual(P().post("/duels/join-by-code", {"code": "??????"})[0], 404)
        self.assertEqual(call("POST", "/duels/join-by-code", {"code": state["code"]})[0], 401)
        self.assertEqual(host.post("/duels/join-by-code", {"code": state["code"]})[0], 409)
        self.assertEqual(P().post("/duels/join-by-code", {"code": state["code"]})[0], 200)
        self.assertEqual(P().post("/duels/join-by-code", {"code": state["code"]})[0], 409)

    def test_codes_differ(self):
        codes = {P().post("/duels", {"private": True})[1]["code"] for _ in range(20)}
        self.assertEqual(len(codes), 20)

    def test_private_and_hard_together(self):
        _, state = P().post("/duels", {"private": True, "difficulty": "hard"})
        self.assertEqual((state["private"], state["difficulty"], state["maxGuesses"]), (True, "hard", 10))
