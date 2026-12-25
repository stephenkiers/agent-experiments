"""A notice board for each trip."""

import json
import unittest

from support import AFTER, NOW, ClubTest


class BoardTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.walk = self.trip(places=2)
        for who in (self.ann, self.bob, self.cat):     # cat waits
            self.join(self.walk, who)
        self.url = f"/trips/{self.walk}/board"

    def put_up(self, text, who=1, **more):
        return self.ok("POST", self.url, {"text": text, **more}, who=who)["id"]

    def notices(self, who=1):
        return self.ok("GET", self.url, who=who)["notices"]

    def test_who_may_use_it(self):
        number = self.put_up("Spare crampons, size 39?", who=self.ann)
        self.assertEqual(number, 1)
        for who in (1, self.ann, self.cat):
            self.ok("GET", self.url, who=who)
        self.refused(403, "GET", self.url, who=self.dan)
        self.refused(403, "POST", self.url, {"text": "hi"}, who=self.dan)
        self.refused(404, "GET", "/trips/99/board")
        self.refused(404, "POST", "/trips/99/board", {"text": "hi"})

    def test_text_and_reply_checks(self):
        for bad in ("", "   ", "x" * 1001, None, 5):
            self.refused(400, "POST", self.url, {"text": bad}, who=self.ann)
        self.refused(400, "POST", self.url, {}, who=self.ann)
        self.put_up("  " + "x" * 1000 + "  ", who=self.ann)
        for bad in (99, "1", True, 1.5):
            self.refused(400, "POST", self.url, {"text": "a", "reply_to": bad}, who=self.ann)
        self.put_up("fine", who=self.ann, reply_to=None)
        self.put_up("a reply", who=self.bob, reply_to=1)
        other = self.trip(places=2)
        self.refused(400, "POST", f"/trips/{other}/board", {"text": "a", "reply_to": 1})

    def test_view(self):
        first = self.put_up("Hello", who=self.ann)
        second = self.put_up("Reply", who=self.bob, reply_to=first)
        view = self.notices(self.bob)
        self.assertEqual([(n["id"], n["name"], n["text"], n["reply_to"], n["mine"]) for n in view],
                         [(first, "Ann L.", "Hello", None, False), (second, "Bob Ray", "Reply", first, True)])
        self.assertEqual(self.notices(1)[0]["name"], "Ann Lee")
        self.assertTrue(all(n["at"] for n in view))
        self.assertFalse(self.ok("GET", self.url, who=self.bob)["tell"])

    def test_take_down(self):
        first = self.put_up("one", who=self.ann)
        second = self.put_up("two", who=self.ann, reply_to=first)
        third = self.put_up("three", who=self.bob)
        self.refused(403, "DELETE", f"{self.url}/{third}", who=self.ann)
        self.refused(404, "DELETE", f"{self.url}/99")
        self.ok("DELETE", f"{self.url}/{third}", who=self.bob)
        self.assertEqual([n["id"] for n in self.notices()], [first, second])
        self.ok("DELETE", f"{self.url}/{first}", who=self.ann)       # replied to: stays, empty
        view = self.notices()
        self.assertEqual((view[0]["id"], view[0]["text"], view[0]["name"], view[0]["mine"]), (first, None, None, False))
        self.assertEqual(view[1]["reply_to"], first)
        self.refused(404, "DELETE", f"{self.url}/{first}")
        self.refused(400, "POST", self.url, {"text": "late", "reply_to": first}, who=self.bob)
        self.ok("DELETE", f"{self.url}/{second}")                    # an organiser may
        self.assertEqual(self.notices(), [])                         # the empty one goes with its last reply
        self.assertEqual(self.put_up("again"), third + 1)            # numbers are not reused

    def test_tell_and_mail(self):
        self.ok("PUT", self.url + "/tell", {"tell": True}, who=self.bob)
        self.ok("PUT", self.url + "/tell", {"tell": True}, who=self.cat)
        self.assertTrue(self.ok("GET", self.url, who=self.bob)["tell"])
        self.put_up("Crampons?", who=self.ann)
        self.assertEqual(sorted(self.mailed("board")), ["bob", "cat"])
        mail = self.mails("board")[0]
        self.assertIn(self.ok("GET", f"/trips/{self.walk}")["title"], mail["subject"])
        self.assertIn("Ann L.", mail["body"])
        self.assertIn("Crampons?", mail["body"])
        self.assertNotIn("ann@example.org", mail["body"])

    def test_nobody_mailed_unless_asked_or_replied_to_and_never_twice(self):
        first = self.put_up("one", who=self.ann)
        self.assertEqual(self.mails("board"), [])
        self.put_up("reply", who=self.bob, reply_to=first)
        self.assertEqual(self.mailed("board"), ["ann"])
        self.ok("PUT", self.url + "/tell", {"tell": True}, who=self.ann)
        self.put_up("again", who=self.bob, reply_to=first)
        self.assertEqual(self.mailed("board"), ["ann", "ann"])       # one each, not two for the same notice
        self.put_up("own", who=self.ann, reply_to=first)             # a reader gets a copy of their own
        self.assertEqual(self.mailed("board"), ["ann", "ann", "ann"])

    def test_reply_mail_needs_a_booking_or_organiser(self):
        first = self.put_up("one", who=self.ann)
        self.ok("POST", f"/trips/{self.walk}/dropout", {}, who=self.ann)
        self.put_up("reply", who=self.bob, reply_to=first)
        self.assertEqual(self.mails("board"), [])
        self.assertEqual(self.notices()[0]["name"], "Ann Lee")       # what they wrote stays
        boss_notice = self.put_up("from the boss")
        self.put_up("to the boss", who=self.bob, reply_to=boss_notice)
        self.assertEqual(self.mailed("board"), ["boss"])

    def test_tell_checks_and_ends_with_the_booking(self):
        self.refused(400, "PUT", self.url + "/tell", {"tell": "yes"}, who=self.bob)
        self.refused(400, "PUT", self.url + "/tell", {}, who=self.bob)
        self.refused(409, "PUT", self.url + "/tell", {"tell": True}, who=self.dan)
        self.refused(409, "PUT", self.url + "/tell", {"tell": True})            # an organiser, not booked
        self.ok("PUT", self.url + "/tell", {"tell": True}, who=self.bob)
        self.ok("POST", f"/trips/{self.walk}/dropout", {}, who=self.bob)
        self.join(self.walk, self.bob)
        self.assertFalse(self.ok("GET", self.url, who=self.bob)["tell"])
        self.put_up("hello", who=self.ann)
        self.assertEqual(self.mails("board"), [])
        self.ok("PUT", self.url + "/tell", {"tell": True}, who=self.bob)
        self.ok("PUT", self.url + "/tell", {"tell": False}, who=self.bob)
        self.put_up("hello", who=self.ann)
        self.assertEqual(self.mails("board"), [])

    def test_works_when_cancelled_and_after_the_trip(self):
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.put_up("cancelled", who=self.ann)
        self.at(AFTER)
        self.put_up("after", who=self.ann)
        self.assertEqual(len(self.notices(self.bob)), 2)

    def test_log(self):
        before = len(self.ok("GET", "/log")["log"])
        number = self.put_up("hi", who=self.ann)
        self.ok("PUT", self.url + "/tell", {"tell": True}, who=self.ann)
        self.ok("PUT", self.url + "/tell", {"tell": True}, who=self.ann)
        self.ok("DELETE", f"{self.url}/{number}", who=self.ann)
        new = self.ok("GET", "/log")["log"][before:]
        self.assertEqual([e["action"] for e in new],
                         ["put up a notice", "asked for notices by mail", "took down a notice"])
        self.assertNotIn("hi", json.dumps(new))
        before = len(self.ok("GET", "/log")["log"])
        self.refused(409, "PUT", self.url + "/tell", {"tell": True}, who=self.dan)
        new = self.ok("GET", "/log")["log"][before:]
        self.assertEqual([(e["action"], e["refused"] is not None) for e in new],
                         [("asked for notices by mail", True)])

    def test_export_and_old_export(self):
        first = self.put_up("one", who=self.ann)
        self.put_up("two", who=self.bob, reply_to=first)
        self.ok("PUT", self.url + "/tell", {"tell": True}, who=self.bob)
        data = self.ok("GET", "/export")
        data.pop("exported_at")
        trip = next(t for t in data["trips"] if t["id"] == self.walk)
        self.assertEqual(len(trip["board"]), 2)
        self.assertEqual(trip["board_tell"], [self.bob])
        path = self.data / "new.json"
        path.write_text(json.dumps(data))
        for t in data["trips"]:
            for key in ("board", "board_tell", "next_notice_id"):
                t.pop(key)
        old = self.data / "old.json"
        old.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        self.assertEqual(len(self.notices()), 2)
        self.assertEqual(self.put_up("three"), 3)
        self.data = self.data / "older"
        self.data.mkdir()
        self.open(IMPORT_FILE=str(old))
        self.assertEqual(self.notices(), [])
        self.assertFalse(self.ok("GET", self.url, who=self.bob)["tell"])

    def test_not_copied_with_the_trip(self):
        self.put_up("one", who=self.ann)
        copy = self.ok("POST", f"/trips/{self.walk}/copy", {"starts_at": "2027-06-01T08:00:00Z"})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{copy}/board")["notices"], [])


if __name__ == "__main__":
    unittest.main()
