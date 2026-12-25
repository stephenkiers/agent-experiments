"""A notice board for each trip: who may use it, replies, taking down, mail, and the export."""

import json
import unittest

from support import AFTER, ClubTest


class BoardTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Poe", "Dan Fox")
        self.org = self.member("Olga Boss", organiser=True)
        self.walk = self.trip(places=2)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)  # waiting
        self.path = f"/trips/{self.walk}/board"

    def put(self, text="Spare crampons, size 39?", who=None, **extra):
        return self.call("POST", self.path, {"text": text, **extra}, who=self.ann if who is None else who)

    def notices(self, who=None):
        return self.ok("GET", self.path, who=self.ann if who is None else who)["notices"]

    def tell(self, who, value=True):
        return self.ok("PUT", self.path + "/tell", {"tell": value}, who=who)

    def test_put_up_and_read(self):
        self.assertEqual(self.put(), (201, {"id": 1}))
        self.assertEqual(self.put("  Yes, I have  ", who=self.cat, reply_to=1), (201, {"id": 2}))
        seen = self.notices(self.bob)
        self.assertEqual([n["id"] for n in seen], [1, 2])
        self.assertEqual([n["text"] for n in seen], ["Spare crampons, size 39?", "Yes, I have"])
        self.assertEqual([n["reply_to"] for n in seen], [None, 1])
        self.assertEqual([n["mine"] for n in seen], [False, False])
        self.assertEqual([n["mine"] for n in self.notices(self.ann)], [True, False])
        self.assertEqual(seen[0]["name"], "Ann L.")
        self.assertEqual(self.notices(self.org)[0]["name"], "Ann Lee")
        self.assertIn("at", seen[0])
        self.assertIs(self.ok("GET", self.path)["tell"], False)

    def test_who_may_use_it(self):
        self.assertEqual(self.put(who=self.org)[0], 201)
        for call in (("POST", self.path, {"text": "hi"}), ("GET", self.path, None),
                     ("DELETE", self.path + "/1", None)):
            self.refused(403, *call, who=self.dan)
        self.refused(404, "GET", "/trips/99/board")
        self.refused(404, "POST", "/trips/99/board", {"text": "hi"})
        self.assertEqual(self.put(who=self.cat)[0], 201)  # waiting is booked
        self.assertEqual(self.notices(self.org)[0]["id"], 1)

    def test_bad_values(self):
        for body in ({}, {"text": ""}, {"text": "  "}, {"text": 5}, {"text": None}, {"text": "x" * 1001},
                     {"text": "hi", "reply_to": 7}, {"text": "hi", "reply_to": "1"},
                     {"text": "hi", "reply_to": True}, {"text": "hi", "reply_to": 1.5}):
            with self.subTest(body=body):
                status, reply = self.call("POST", self.path, body, who=self.ann)
                self.assertEqual(status, 400)
                self.assertTrue(reply["message"])
        self.assertEqual(self.put("x" * 1000)[0], 201)
        self.assertEqual(self.put("hi", reply_to=None)[0], 201)
        other = self.trip()
        self.join(other, self.ann)
        other_id = self.ok("POST", f"/trips/{other}/board", {"text": "elsewhere"}, who=self.ann)["id"]
        self.refused(400, "POST", self.path, {"text": "hi", "reply_to": other_id + 5}, who=self.ann)
        self.assertEqual(len(self.notices()), 2)

    def test_reply_to_a_notice_of_another_trip_is_refused(self):
        other = self.trip(title="Other")
        self.join(other, self.ann)
        self.ok("POST", f"/trips/{other}/board", {"text": "one"}, who=self.ann)
        self.ok("POST", f"/trips/{other}/board", {"text": "two"}, who=self.ann)
        self.assertEqual(self.put()[0], 201)
        self.refused(400, "POST", self.path, {"text": "hi", "reply_to": 2}, who=self.ann)

    def test_take_down_without_replies_removes_it(self):
        self.put()
        self.refused(403, "DELETE", self.path + "/1", who=self.bob)
        self.ok("DELETE", self.path + "/1", who=self.ann)
        self.assertEqual(self.notices(), [])
        self.refused(404, "DELETE", self.path + "/1", who=self.ann)
        self.assertEqual(self.put()[1], {"id": 2})  # a number is not used twice

    def test_organiser_takes_down(self):
        self.put()
        self.ok("DELETE", self.path + "/1", who=self.org)
        self.assertEqual(self.notices(), [])

    def test_take_down_with_replies_keeps_its_place(self):
        self.put()
        self.put("I have", who=self.bob, reply_to=1)
        self.ok("DELETE", self.path + "/1", who=self.ann)
        first, second = self.notices()
        self.assertEqual((first["id"], first["text"], first["name"], first["mine"]), (1, None, None, False))
        self.assertEqual((second["reply_to"], second["text"]), (1, "I have"))
        self.refused(400, "POST", self.path, {"text": "hi", "reply_to": 1}, who=self.cat)
        self.refused(404, "DELETE", self.path + "/1", who=self.ann)
        self.ok("DELETE", self.path + "/2", who=self.bob)  # last reply: the one under it goes as well
        self.assertEqual(self.notices(), [])

    def test_unknown_notice_and_trip(self):
        self.refused(404, "DELETE", self.path + "/9")
        self.refused(404, "DELETE", "/trips/99/board/1")

    def test_mail_only_to_those_who_asked(self):
        self.put()
        self.assertEqual(self.mails("board"), [])
        self.tell(self.bob)
        self.tell(self.cat)  # waiting
        self.put("Anyone driving?", who=self.ann)
        self.assertEqual(sorted(self.mailed("board")), ["bob", "cat"])
        mail = self.mails("board")[0]
        self.assertIn("Peak walk", mail["subject"])
        self.assertIn("Anyone driving?", mail["body"])
        self.assertIn("Ann L.", mail["body"])

    def test_writer_who_asked_has_a_copy_of_their_own_notice(self):
        self.tell(self.ann)
        self.put()
        self.assertEqual(self.mailed("board"), ["ann"])

    def test_tell_off_and_reading_it_back(self):
        self.assertEqual(self.tell(self.bob), {"tell": True})
        self.assertIs(self.ok("GET", self.path, who=self.bob)["tell"], True)
        self.assertIs(self.ok("GET", self.path, who=self.ann)["tell"], False)
        self.tell(self.bob, False)
        self.assertIs(self.ok("GET", self.path, who=self.bob)["tell"], False)
        self.put()
        self.assertEqual(self.mails("board"), [])

    def test_tell_needs_a_booking_and_a_true_or_false(self):
        self.refused(409, "PUT", self.path + "/tell", {"tell": True}, who=self.dan)
        self.refused(409, "PUT", self.path + "/tell", {"tell": True}, who=self.org)
        for body in ({}, {"tell": None}, {"tell": "yes"}, {"tell": 1}):
            with self.subTest(body=body):
                self.refused(400, "PUT", self.path + "/tell", body, who=self.bob)
        self.refused(404, "PUT", "/trips/99/board/tell", {"tell": True}, who=self.bob)

    def test_tell_ends_with_the_booking(self):
        self.tell(self.bob)
        self.leave(self.walk, self.bob)
        self.join(self.walk, self.bob)
        self.assertIs(self.ok("GET", self.path, who=self.bob)["tell"], False)
        self.put()
        self.assertEqual(self.mails("board"), [])

    def test_tell_ends_when_taken_off_by_an_organiser(self):
        self.tell(self.cat)
        self.ok("POST", f"/trips/{self.walk}/dropout", {"member_id": self.cat}, who=self.org)
        self.put()
        self.assertEqual(self.mails("board"), [])

    def test_reply_mails_the_writer_who_did_not_ask(self):
        self.put()
        self.put("I have", who=self.bob, reply_to=1)
        self.assertEqual(self.mailed("board"), ["ann"])
        self.assertIn("I have", self.mails("board")[0]["body"])

    def test_nobody_is_mailed_twice_for_a_notice(self):
        self.tell(self.ann)
        self.tell(self.cat)
        self.put()
        self.mails("board")
        before = len(self.mails("board"))
        self.assertEqual(before, 2)  # ann's own copy and cat's
        self.put("Me", who=self.bob, reply_to=1)
        self.assertEqual(sorted(self.mailed("board")[before:]), ["ann", "cat"])

    def test_replying_to_yourself_is_not_mailed(self):
        self.put()
        self.put("Also", reply_to=1)
        self.assertEqual(self.mails("board"), [])

    def test_writer_who_dropped_out_is_not_mailed_of_a_reply(self):
        self.put()
        self.leave(self.walk, self.ann)
        self.put("I have", who=self.bob, reply_to=1)
        self.assertEqual(self.mails("board"), [])

    def test_organiser_writer_gets_replies(self):
        self.put(who=self.org)
        self.put("I have", reply_to=1)
        self.assertEqual(self.mailed("board"), ["olga"])

    def test_no_mail_for_a_notice_taken_down_with_replies(self):
        self.put()
        self.put("I have", who=self.bob, reply_to=1)
        self.ok("DELETE", self.path + "/1", who=self.ann)
        count = len(self.mails("board"))
        self.put("Me too", who=self.cat, reply_to=2)
        self.assertEqual(self.mailed("board")[count:], ["bob"])

    def test_works_after_the_trip_and_when_cancelled(self):
        self.put()
        self.ok("POST", f"/trips/{self.walk}/cancel", {}, who=self.org)
        self.assertEqual(self.put("still here", who=self.bob)[0], 201)
        self.tell(self.cat)
        self.at(AFTER)
        self.assertEqual(self.put("later", who=self.cat)[0], 201)
        self.assertEqual(len(self.notices(self.bob)), 3)
        self.ok("DELETE", self.path + "/3", who=self.cat)

    def test_writing_stays_when_they_drop_out(self):
        self.put()
        self.leave(self.walk, self.ann)
        self.assertEqual(self.notices(self.bob)[0]["name"], "Ann L.")
        self.refused(403, "GET", self.path, who=self.ann)
        self.ok("DELETE", self.path + "/1", who=self.ann)  # its writer can still take it down

    def test_writing_stays_when_they_leave_the_club(self):
        self.put()
        self.ok("DELETE", f"/members/{self.ann}", who=self.org)
        self.assertEqual(self.notices(self.bob)[0]["text"], "Spare crampons, size 39?")

    def test_export_and_import(self):
        self.put()
        self.put("I have", who=self.bob, reply_to=1)
        self.tell(self.cat)
        self.ok("DELETE", self.path + "/1", who=self.ann)
        exported = self.ok("GET", "/export", who=self.org)
        trip = next(t for t in exported["trips"] if t["id"] == self.walk)
        self.assertEqual(trip["board_tell"], [self.cat])
        self.assertEqual([n["id"] for n in trip["board"]], [1, 2])
        self.assertNotIn("Spare crampons", json.dumps(trip["board"]))
        (self.data / "import.json").write_text(json.dumps(exported))
        self.open(IMPORT_FILE=str(self.data / "import.json"))
        self.assertEqual([n["id"] for n in self.notices(self.bob)], [1, 2])
        self.assertIs(self.ok("GET", self.path, who=self.cat)["tell"], True)

    def test_older_export_loads_with_no_board(self):
        exported = self.ok("GET", "/export", who=self.org)
        for trip in exported["trips"]:
            for key in ("board", "next_board_id", "board_tell"):
                trip.pop(key)
        (self.data / "import.json").write_text(json.dumps(exported))
        self.open(IMPORT_FILE=str(self.data / "import.json"))
        self.assertEqual(self.notices(self.bob), [])
        self.assertEqual(self.put(who=self.bob), (201, {"id": 1}))

    def test_merge_keeps_writing_and_asking(self):
        double = self.member("Anne Lee2")
        self.join(self.walk, double)
        self.tell(double)
        self.ok("POST", self.path, {"text": "mine"}, who=double)
        self.ok("POST", f"/members/{double}/merge", {"into": self.ann}, who=self.org)
        self.assertEqual(self.notices(self.ann)[0]["mine"], True)


if __name__ == "__main__":
    unittest.main()
