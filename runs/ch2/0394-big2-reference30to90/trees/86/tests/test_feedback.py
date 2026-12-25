"""Feedback: how the trip was."""

import json
import unittest

from support import ClubTest, START

AFTER = "2027-05-01T09:00:00Z"        # the trip has started
LAST_OK = "2027-05-15T22:59:59Z"      # still the 15th... 14 days after 1 May, club (BST) time
CLOSED = "2027-05-15T23:00:00Z"       # 16 May 00:00 in London


class FeedbackTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy, self.dee, self.eve = self.members("Ann Lee", "Bob Ray", "Cy Poe", "Dee Fox", "Eve Ng")
        self.org = self.member("Olly Boss", organiser=True)
        self.walk = self.trip()
        for who in (self.ann, self.bob, self.cy, self.dee):
            self.join(self.walk, who)
        self.ok("PUT", f"/trips/{self.walk}/leader", {"member_id": self.ann})
        self.set_time(AFTER)

    def put(self, who, stars=4, comment=None, trip=None, **extra):
        body = {"stars": stars, **({"comment": comment} if comment is not None else {}), **extra}
        return self.call("PUT", f"/trips/{trip or self.walk}/feedback", body, who=who)

    def send(self, who, stars=4, comment=None):
        status, reply = self.put(who, stars, comment)
        self.assertEqual(status, 200, reply)
        return reply

    def get(self, who):
        return self.ok("GET", f"/trips/{self.walk}/feedback", who=who)

    def test_send_replace_and_mine(self):
        self.assertEqual(self.get(self.bob)["mine"], None)
        self.send(self.bob, 4, "Lovely")
        self.assertEqual(self.get(self.bob)["mine"], {"stars": 4, "comment": "Lovely"})
        self.send(self.bob, 5)  # replaces both: the comment goes
        self.assertEqual(self.get(self.bob)["mine"], {"stars": 5, "comment": ""})
        self.assertEqual(self.get(self.bob)["count"], 1)

    def test_bad_values(self):
        for stars in (0, 6, 4.5, "4", None, True, [4]):
            self.assertEqual(self.put(self.bob, stars)[0], 400, stars)
        self.assertEqual(self.put(self.bob, 3, comment=5)[0], 400)
        self.assertEqual(self.put(self.bob, 3, comment="x" * 1001)[0], 400)
        self.assertEqual(self.call("PUT", f"/trips/{self.walk}/feedback", {}, who=self.bob)[0], 400)
        self.assertEqual(self.put(self.bob, 3, comment="x" * 1000)[0], 200)
        self.assertEqual(self.get(self.bob)["count"], 1)

    def test_who_may_send(self):
        self.assertEqual(self.put(self.eve)[0], 403)      # not going
        self.assertEqual(self.put(self.org)[0], 403)      # an organiser not going
        self.assertEqual(self.call("GET", f"/trips/{self.walk}/feedback", who=self.eve)[0], 403)
        self.ok("PUT", f"/trips/{self.walk}/register", {"absent": [self.bob]})
        self.assertEqual(self.put(self.bob)[0], 403)
        self.assertEqual(self.call("GET", f"/trips/{self.walk}/feedback", who=self.bob)[0], 403)
        self.assertEqual(self.put(self.ann, trip=99)[0], 404)
        self.assertEqual(self.call("GET", "/trips/99/feedback", who=self.ann)[0], 404)

    def test_when(self):
        self.set_time("2027-05-01T07:59:59Z")
        self.assertEqual(self.put(self.bob)[0], 409)
        self.set_time(START)
        self.assertEqual(self.put(self.bob)[0], 200)
        self.set_time(LAST_OK)
        self.assertEqual(self.put(self.bob, 3)[0], 200)
        self.set_time(CLOSED)
        status, reply = self.put(self.bob, 2)
        self.assertEqual(status, 409)
        self.assertTrue(reply["message"])
        self.assertEqual(self.get(self.bob)["mine"]["stars"], 3)  # still readable

    def test_cancelled(self):
        self.set_time("2027-04-01T08:00:00Z")
        other = self.trip(starts_at="2027-04-10T08:00:00Z")
        self.join(other, self.bob)
        self.ok("POST", f"/trips/{other}/cancel", {})
        self.set_time("2027-04-10T09:00:00Z")
        self.assertEqual(self.put(self.bob, trip=other)[0], 409)

    def test_cancelled_after_going(self):
        self.send(self.bob)
        self.ok("POST", f"/trips/{self.walk}/cancel", {})
        self.assertEqual(self.put(self.cy)[0], 409)

    def test_organiser_view(self):
        self.send(self.cy, 3, "ok")
        self.set_time("2027-05-01T10:00:00Z")
        self.send(self.bob, 5)
        self.set_time("2027-05-01T11:00:00Z")
        self.send(self.cy, 4, "better")  # replaced: now the newest
        reply = self.get(self.org)
        self.assertEqual((reply["count"], reply["average"]), (2, 4.5))
        self.assertEqual(reply["entries"], [
            {"member_id": self.bob, "name": "Bob Ray", "stars": 5, "comment": "", "at": "2027-05-01T10:00:00Z"},
            {"member_id": self.cy, "name": "Cy Poe", "stars": 4, "comment": "better", "at": "2027-05-01T11:00:00Z"}])
        self.assertNotIn("mine", reply)

    def test_leader_view_is_anonymous_and_hidden_below_three(self):
        self.send(self.cy, 3, "b")
        self.send(self.bob, 3, "a")
        reply = self.get(self.ann)
        self.assertEqual((reply["count"], reply["average"], reply["entries"], reply["mine"]), (2, None, [], None))
        self.send(self.dee, 5, "z")
        self.send(self.ann, 3, "A")
        reply = self.get(self.ann)
        self.assertEqual(reply["average"], 3.5)
        self.assertEqual(reply["entries"], [{"stars": 5, "comment": "z"}, {"stars": 3, "comment": "A"},
                                            {"stars": 3, "comment": "a"}, {"stars": 3, "comment": "b"}])
        self.assertEqual(reply["mine"], {"stars": 3, "comment": "A"})

    def test_member_view(self):
        self.send(self.bob, 4, "x")
        self.send(self.cy, 4)
        reply = self.get(self.bob)
        self.assertEqual(reply, {"count": 2, "average": None, "mine": {"stars": 4, "comment": "x"}})
        self.send(self.dee, 5)
        self.assertEqual(self.get(self.bob)["average"], 4.3)  # 13/3 = 4.33
        self.assertNotIn("entries", self.get(self.bob))

    def test_average_rounds_half_up(self):
        for who, stars in ((self.ann, 4), (self.bob, 4), (self.cy, 4), (self.dee, 5)):
            self.send(who, stars)
        self.assertEqual(self.get(self.org)["average"], 4.3)  # 4.25
        self.assertEqual(self.get(self.org)["count"], 4)

    def test_organiser_sees_average_with_few_and_null_with_none(self):
        self.assertEqual(self.get(self.org), {"count": 0, "average": None, "entries": []})
        self.send(self.bob, 2)
        self.assertEqual(self.get(self.org)["average"], 2)

    def test_absent_hides_and_comes_back(self):
        for who in (self.ann, self.bob, self.cy):
            self.send(who, 5)
        self.ok("PUT", f"/trips/{self.walk}/register", {"absent": [self.cy]})
        reply = self.get(self.org)
        self.assertEqual([e["member_id"] for e in reply["entries"]], [self.ann, self.bob])
        self.assertEqual(self.get(self.bob)["average"], None)  # only two count now
        self.ok("PUT", f"/trips/{self.walk}/register", {"present": [self.cy]})
        self.assertEqual(self.get(self.org)["count"], 3)
        self.assertEqual(self.get(self.cy)["mine"]["stars"], 5)

    def test_low_stars_mail(self):
        self.ok("PATCH", f"/trips/{self.walk}", {"contacts": [self.org]})
        self.send(self.bob, 5)
        self.assertEqual(self.mails("low_stars"), [])
        self.send(self.bob, 2, "Too wet")
        mails = self.mails("low_stars")
        self.assertEqual(len(mails), 1)
        self.assertIn("Stars: 2", mails[0]["body"])
        self.assertIn("Too wet", mails[0]["body"])
        self.assertIn("Peak walk", mails[0]["body"])
        self.assertNotIn("Bob", mails[0]["body"] + mails[0]["subject"])
        self.send(self.bob, 1, "Worse")  # already low: no more mail
        self.send(self.bob, 2)
        self.assertEqual(len(self.mails("low_stars")), 1)
        self.send(self.bob, 3)
        self.send(self.bob, 1)  # low again after a better answer
        self.assertEqual(len(self.mails("low_stars")), 2)
        self.send(self.cy, 3)
        self.assertEqual(len(self.mails("low_stars")), 2)

    def test_history_stars(self):
        self.send(self.bob, 4)
        self.assertEqual(self.ok("GET", "/me/history", who=self.bob)["trips"][0]["stars"], 4)
        self.assertIsNone(self.ok("GET", "/me/history", who=self.cy)["trips"][0]["stars"])
        self.ok("PUT", f"/trips/{self.walk}/register", {"absent": [self.bob]})
        self.assertIsNone(self.ok("GET", "/me/history", who=self.bob)["trips"][0]["stars"])

    def test_export_and_restart(self):
        self.send(self.bob, 4, "Nice")
        exported = self.ok("GET", "/export")
        trip = next(t for t in exported["trips"] if t["id"] == self.walk)
        self.assertEqual(trip["feedback"][0]["stars"], 4)
        self.open()
        self.assertEqual(self.get(self.bob)["mine"], {"stars": 4, "comment": "Nice"})
        source = self.data / "old.json"
        for t in exported["trips"]:
            del t["feedback"]  # an export from before this change
        source.write_text(json.dumps(exported))
        self.open(DATA_DIR=str(self.data / "new"), IMPORT_FILE=str(source))
        self.assertEqual(self.get(self.bob)["mine"], None)


if __name__ == "__main__":
    unittest.main()
