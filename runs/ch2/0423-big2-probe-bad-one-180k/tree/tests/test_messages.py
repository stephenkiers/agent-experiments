"""A message to everyone on a trip."""

import json
import unittest

from support import ClubTest, NOW, START


class MessageTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan, self.eve = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe", "Eve Moss")
        self.walk = self.trip(places=2)
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)   # waiting
        self.join(self.walk, self.dan)   # waiting
        self.ok("PUT", self.url + "/leader", {"member_id": self.ann})

    def write(self, text="Bring gaiters", who=1, **extra):
        return self.ok("POST", self.url + "/messages", {"text": text, **extra}, who=who)

    def test_default_going_and_mail(self):
        got = self.write()
        self.assertEqual(got, {"id": 1})
        self.assertEqual(sorted(self.mailed("message")), ["ann", "bob"])
        mail = self.mails("message")[0]
        self.assertIn("Peak walk", mail["subject"])
        self.assertIn("Bring gaiters", mail["body"])
        self.assertIn("boss writes", mail["body"])
        self.assertNotIn("@", mail["body"])

    def test_targets(self):
        self.write(to="waiting")
        self.assertEqual(sorted(self.mailed("message")), ["cat", "dan"])
        self.write(to="everyone")
        self.assertEqual(sorted(self.mailed("message")), ["ann", "bob", "cat", "cat", "dan", "dan"])

    def test_numbers_run_on(self):
        other = self.trip(title="Other")
        self.write()
        self.assertEqual(self.ok("POST", f"/trips/{other}/messages", {"text": "hi"}), {"id": 2})

    def test_sender_among_the_readers_is_mailed_too(self):
        self.write(who=self.ann)
        self.assertEqual(self.mailed("message"), ["ann", "bob"])

    def test_organiser_going_is_mailed(self):
        trip = self.trip(places=5, title="Mine")
        self.join(trip, 1)
        self.join(trip, self.eve)
        self.ok("POST", f"/trips/{trip}/messages", {"text": "hi"})
        self.assertEqual(self.mailed("message"), ["boss", "eve"])

    def test_sender_name_as_reader_sees_it(self):
        self.write(who=self.ann)
        bob = next(m for m in self.mails("message") if m["to"].startswith("bob"))
        self.assertIn("Ann L.", bob["body"])
        self.assertNotIn("Ann Lee", bob["body"])

    def test_dollar_text_kept(self):
        self.write("Cost is $5 and $name")
        self.assertIn("Cost is $5 and $name", self.mails("message")[0]["body"])

    def test_who_may_write(self):
        self.refused(403, "POST", self.url + "/messages", {"text": "hi"}, who=self.bob)
        self.refused(403, "POST", self.url + "/messages", {"text": "hi"}, who=self.eve)
        self.refused(403, "POST", self.url + "/messages", {"text": "hi", "to": "waiting"}, who=self.ann)
        self.refused(403, "POST", self.url + "/messages", {"text": "hi", "to": "everyone"}, who=self.ann)
        self.write(who=self.ann, to="going")
        self.assertEqual(self.ok("GET", self.url + "/messages")["messages"][0]["to"], "going")
        self.assertEqual(len(self.ok("GET", self.url + "/messages")["messages"]), 1)

    def test_bad_requests_and_missing(self):
        for text in (None, "", "   ", 5, "x" * 2001, ["a"]):
            self.refused(400, "POST", self.url + "/messages", {"text": text})
        for to in ("all", None, 1, "Going", ["going"]):
            self.refused(400, "POST", self.url + "/messages", {"text": "hi", "to": to})
        self.refused(400, "POST", self.url + "/messages", {})
        self.refused(404, "POST", "/trips/999/messages", {"text": "hi"})
        self.refused(404, "GET", "/trips/999/messages")
        self.write("x" * 2000)
        self.write("  y  ")
        self.assertEqual(self.ok("GET", self.url + "/messages")["messages"][1]["text"], "y")
        self.assertEqual(len(self.mails("message")), 4)

    def test_started_and_cancelled_and_empty(self):
        empty = self.trip(title="Empty")
        self.assertEqual(self.ok("POST", f"/trips/{empty}/messages", {"text": "hi", "to": "everyone"}), {"id": 1})
        self.assertEqual(self.mails("message"), [])
        self.assertEqual(len(self.ok("GET", f"/trips/{empty}/messages")["messages"]), 1)
        self.ok("POST", self.url + "/cancel", {})
        self.write()
        self.assertEqual(sorted(self.mailed("message")), ["ann", "bob"])
        self.ok("POST", self.url + "/restore", {})
        self.set_time("2027-05-01T09:00:00Z")
        self.write(to="waiting")
        self.assertEqual(len(self.mails("message")), 4)

    def test_reading(self):
        self.write("one")
        self.write("two", to="waiting")
        self.write("three", to="everyone")
        texts = lambda who: [m["text"] for m in self.ok("GET", self.url + "/messages", who=who)["messages"]]
        self.assertEqual(texts(1), ["one", "two", "three"])
        self.assertEqual(texts(self.bob), ["one", "three"])
        self.assertEqual(texts(self.cat), ["two", "three"])
        self.refused(403, "GET", self.url + "/messages", who=self.eve)
        first = self.ok("GET", self.url + "/messages", who=self.bob)["messages"][0]
        self.assertEqual(set(first), {"id", "at", "from_name", "to", "text"})
        self.assertEqual(first["from_name"], "boss")
        self.assertEqual(first["at"], NOW)

    def test_late_joiner_reads_earlier_ones(self):
        self.write("early")
        self.ok("POST", self.url + "/signup", {}, who=self.eve)
        self.leave(self.walk, self.ann)   # a waiting member moves up
        self.assertEqual([m["text"] for m in self.ok("GET", self.url + "/messages", who=self.cat)["messages"]], ["early"])

    def test_from_name_by_reader(self):
        self.write("hi", who=self.ann)
        self.assertEqual(self.ok("GET", self.url + "/messages", who=self.ann)["messages"][0]["from_name"], "Ann Lee")
        self.assertEqual(self.ok("GET", self.url + "/messages", who=self.bob)["messages"][0]["from_name"], "Ann L.")

    def test_log(self):
        before = len(self.ok("GET", "/log")["log"])
        self.write()
        self.write(who=self.ann)
        self.refused(403, "POST", self.url + "/messages", {"text": "x"}, who=self.bob)
        new = self.ok("GET", "/log")["log"][before:]
        self.assertEqual(len(new), 2)     # the leader's too
        self.assertEqual({n["trip_id"] for n in new}, {self.walk})
        self.assertEqual([n["member"] for n in new], [None, None])

    def test_export_old_import_and_copy(self):
        self.write("keep me")
        data = self.ok("GET", "/export")
        mine = [t for t in data["trips"] if t["id"] == self.walk][0]
        self.assertEqual(mine["messages"][0]["text"], "keep me")
        copy = self.ok("POST", self.url + "/copy", {"starts_at": "2027-06-01T08:00:00Z"})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{copy}/messages")["messages"], [])
        for item in data["trips"]:
            del item["messages"]
        path = self.data / "old.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        self.assertEqual(self.ok("GET", self.url + "/messages")["messages"], [])


if __name__ == "__main__":
    unittest.main()
