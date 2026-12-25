"""A message to everyone on a trip: who may send it, who reads it, the mail, and the export."""

import json
import unittest

from support import AFTER, ClubTest


class MessagesTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan, self.eve = self.members(
            "Ann Lee", "Bob Ray", "Cat Poe", "Dan Fox", "Eve Ash")
        self.org = self.member("Olga Boss", organiser=True)
        self.walk = self.trip(places=3)
        for member in (self.ann, self.bob, self.cat):
            self.join(self.walk, member)
        self.join(self.walk, self.dan)  # waiting
        self.path = f"/trips/{self.walk}/messages"

    def send(self, text="Bring gaiters", who=1, **extra):
        return self.call("POST", self.path, {"text": text, **extra}, who=who)

    def test_default_is_going_and_mail_goes_to_those_going(self):
        status, reply = self.send(who=self.org)
        self.assertEqual((status, reply), (201, {"id": 1}))
        self.assertEqual(sorted(self.mailed("message")), ["ann", "bob", "cat"])
        mail = self.mails("message")[0]
        self.assertIn("Peak walk", mail["subject"])
        self.assertIn("Bring gaiters", mail["body"])
        self.assertIn("Olga B.", mail["body"])

    def test_targets(self):
        self.assertEqual(self.send(to="waiting")[0], 201)
        self.assertEqual(self.mailed("message"), ["dan"])
        self.assertEqual(self.send(to="everyone")[0], 201)
        self.assertEqual(sorted(self.mailed("message")), ["ann", "bob", "cat", "dan", "dan"])

    def test_sender_name_as_reader_sees_it(self):
        self.send(who=self.org)
        by_reader = {m["to"].split("@")[0]: m["body"] for m in self.mails("message")}
        self.assertIn("Olga B.", by_reader["ann"])
        self.assertNotIn("Olga Boss", by_reader["ann"])

    def test_bad_values(self):
        for body in ({}, {"text": ""}, {"text": "   "}, {"text": 5}, {"text": None}, {"text": "x" * 2001},
                     {"text": "hi", "to": "all"}, {"text": "hi", "to": None}, {"text": "hi", "to": ["going"]}):
            with self.subTest(body=body):
                status, reply = self.call("POST", self.path, body)
                self.assertEqual(status, 400)
                self.assertTrue(reply["message"])
        self.assertEqual(self.send("x" * 2000)[0], 201)
        self.assertEqual(self.send("  hi  ")[0], 201)
        self.assertEqual(self.ok("GET", self.path)["messages"][-1]["text"], "hi")
        self.assertEqual(self.mails("message")[-1]["body"].count("  hi  "), 0)
        self.refused(404, "POST", "/trips/99/messages", {"text": "hi"})
        self.assertEqual(len(self.ok("GET", self.path)["messages"]), 2)

    def test_leader_goes_to_going_only(self):
        self.ok("PUT", f"/trips/{self.walk}/leader", {"member_id": self.ann})
        self.assertEqual(self.send(who=self.ann)[0], 201)
        self.assertEqual(sorted(self.mailed("message")), ["bob", "cat"])  # not the leader herself
        self.assertEqual(self.send(who=self.ann, to="waiting")[0], 403)
        self.assertEqual(self.send(who=self.ann, to="everyone")[0], 403)
        self.assertEqual(self.send(who=self.bob)[0], 403)
        self.assertEqual(self.send(who=self.eve)[0], 403)
        self.assertEqual(len(self.ok("GET", self.path, who=self.ann)["messages"]), 1)

    def test_sender_is_left_out_even_if_they_are_going(self):
        self.join(self.walk, self.org)
        self.send(who=self.org, to="everyone")
        self.assertNotIn("olga", self.mailed("message"))
        self.assertEqual(sorted(self.mailed("message")), ["ann", "bob", "cat", "dan"])

    def test_reading(self):
        self.send("one")
        self.send("two", to="waiting")
        self.send("three", to="everyone")
        texts = lambda who: [m["text"] for m in self.ok("GET", self.path, who=who)["messages"]]
        self.assertEqual(texts(1), ["one", "two", "three"])
        self.assertEqual(texts(self.ann), ["one", "three"])
        self.assertEqual(texts(self.dan), ["two", "three"])
        first = self.ok("GET", self.path, who=self.ann)["messages"][0]
        self.assertEqual(set(first), {"id", "at", "from_name", "to", "text"})
        self.assertEqual(first["from_name"], "boss")
        self.assertEqual(self.ok("GET", self.path, who=self.org)["messages"][0]["from_name"], "boss")
        self.refused(403, "GET", self.path, who=self.eve)
        self.refused(404, "GET", "/trips/99/messages")

    def test_joiner_reads_earlier_messages(self):
        self.send("early")
        self.join(self.walk, self.dan)  # already waiting; leave and let a place open up
        self.leave(self.walk, self.ann)
        self.assertEqual(self.standing(self.walk, self.dan), {"status": "going"})
        self.assertEqual([m["text"] for m in self.ok("GET", self.path, who=self.dan)["messages"]], ["early"])

    def test_started_and_cancelled_trips_and_nobody_to_read(self):
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.assertEqual(self.send("off")[0], 201)
        self.assertEqual(sorted(self.mailed("message")), ["ann", "bob", "cat"])
        self.ok("POST", f"/trips/{self.walk}/restore")
        self.at(AFTER)
        self.assertEqual(self.send("late")[0], 201)
        empty = self.trip()
        status, reply = self.call("POST", f"/trips/{empty}/messages", {"text": "anyone?", "to": "everyone"})
        self.assertEqual((status, reply), (201, {"id": 1}))
        self.assertEqual(len(self.ok("GET", f"/trips/{empty}/messages")["messages"]), 1)

    def test_export_import_and_copy(self):
        self.send("keep me")
        data = self.ok("GET", "/export")
        self.assertEqual(data["trips"][0]["messages"][0]["text"], "keep me")
        old = json.loads(json.dumps(data))
        for trip in old["trips"]:
            del trip["messages"]
        source = self.data / "old.json"
        source.write_text(json.dumps(old))
        copy = self.ok("POST", f"/trips/{self.walk}/copy", {"starts_at": "2027-06-05T08:00:00Z"})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{copy}/messages")["messages"], [])
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertEqual(self.ok("GET", self.path)["messages"], [])
        self.send("new")
        self.assertEqual(self.ok("GET", "/export")["trips"][0]["messages"][0]["text"], "new")


if __name__ == "__main__":
    unittest.main()
