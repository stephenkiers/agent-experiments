from support import ClubTest


class Messages(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan, self.eve = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe", "Eve Moss")
        self.walk = self.trip(places=2)
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bob)   # waiting
        self.join(self.walk, self.cat)   # waiting
        self.ok("PUT", f"{self.url}/leader", {"member_id": self.ann})

    def write(self, text, who=1, **more):
        return self.call("POST", f"{self.url}/messages", {"text": text, **more}, who=who)

    def test_default_goes_to_going(self):
        status, reply = self.write("  Bring gaiters  ")
        self.assertEqual((status, reply), (201, {"id": 1}))
        self.assertEqual(self.mailed("message"), ["ann"])    # one mail, none for the guest
        mail = self.mails("message")[0]
        self.assertIn("Peak walk", mail["subject"])
        self.assertIn("Bring gaiters", mail["body"])
        self.assertIn("boss wrote", mail["body"])

    def test_waiting_and_everyone(self):
        self.write("hello", to="waiting")
        self.assertEqual(sorted(self.mailed("message")), ["bob", "cat"])
        self.write("again", to="everyone")
        self.assertEqual(len(self.mails("message")), 5)

    def test_bad_values(self):
        for body in ({"text": ""}, {"text": "   "}, {"text": "x" * 2001}, {"text": 5}, {}, {"text": "hi", "to": "all"},
                     {"text": "hi", "to": None}):
            status, reply = self.call("POST", f"{self.url}/messages", body)
            self.assertEqual(status, 400, body)
            self.assertTrue(reply["message"])
        self.assertEqual(self.write("x" * 2000)[0], 201)
        self.assertEqual(self.call("POST", "/trips/99/messages", {"text": "hi"})[0], 404)
        self.assertEqual(self.mailed("message"), ["ann"])

    def test_who_may_write(self):
        self.assertEqual(self.write("hi", who=self.bob)[0], 403)
        self.assertEqual(self.write("hi", who=self.dan)[0], 403)
        self.assertEqual(self.write("hi", who=self.ann, to="waiting")[0], 403)
        self.assertEqual(self.write("hi", who=self.ann, to="everyone")[0], 403)
        self.assertEqual(self.mails("message"), [])
        self.assertEqual(self.write("hi", who=self.ann)[0], 201)   # leader, to going: only Ann herself, who has it too (Change 87)
        self.assertEqual(self.mailed("message"), ["ann"])

    def test_sender_is_mailed_too_and_named_as_reader_may_see(self):
        self.ok("PUT", f"{self.url}/leader", {"member_id": None})
        self.ok("POST", f"{self.url}/signup", {"member_id": self.dan}, who=1)
        self.ok("PATCH", f"{self.url}", {"places": 4})
        self.ok("PUT", f"{self.url}/leader", {"member_id": self.bob})
        self.write("from the leader", who=self.bob)
        self.assertEqual(sorted(self.mailed("message")), ["ann", "bob", "cat"])
        mails = {m["to"]: m for m in self.mails("message")}
        self.assertIn("bob@example.org", mails)
        self.assertIn("Bob R.", mails["ann@example.org"]["body"])

    def test_organiser_who_is_going_is_mailed(self):
        self.ok("POST", f"{self.url}/signup", {"member_id": 1}, who=1)   # no room: waits
        self.ok("PATCH", self.url, {"places": 4})
        self.write("hello", to="everyone")
        self.assertIn("boss@example.org", [m["to"] for m in self.mails("message")])
        sender_names = [m["body"] for m in self.mails("message") if m["to"] == "ann@example.org"]
        self.assertIn("boss wrote", sender_names[0])

    def test_nobody_to_read_still_kept(self):
        quiet = self.trip(places=2)
        self.assertEqual(self.call("POST", f"/trips/{quiet}/messages", {"text": "anyone?"})[0], 201)
        self.assertEqual(self.mails("message"), [])
        self.assertEqual(len(self.ok("GET", f"/trips/{quiet}/messages")["messages"]), 1)

    def test_cancelled_and_started_trips(self):
        self.ok("POST", f"{self.url}/cancel")
        self.assertEqual(self.write("sorry", to="everyone")[0], 201)
        self.at("2027-05-02T00:00:00Z")
        self.assertEqual(self.write("late", to="going")[0], 201)

    def test_reading(self):
        self.write("one")
        self.write("two", to="waiting")
        self.write("three", to="everyone")
        names = lambda who: [(m["id"], m["to"], m["text"]) for m in self.ok("GET", f"{self.url}/messages", who=who)["messages"]]
        self.assertEqual(len(names(1)), 3)
        self.assertEqual(names(self.ann), [(1, "going", "one"), (3, "everyone", "three")])
        self.assertEqual(names(self.bob), [(2, "waiting", "two"), (3, "everyone", "three")])
        self.assertEqual(self.call("GET", f"{self.url}/messages", who=self.dan)[0], 403)
        first = self.ok("GET", f"{self.url}/messages", who=self.ann)["messages"][0]
        self.assertEqual(set(first), {"id", "at", "from_name", "to", "text"})
        self.assertEqual(first["from_name"], "boss")
        self.assertEqual(self.ok("GET", f"{self.url}/messages", who=self.ann)["messages"][0]["at"], first["at"])

    def test_later_joiners_read_earlier_messages(self):
        self.write("early")
        self.ok("POST", f"{self.url}/dropout", {}, who=self.ann)    # bob moves up to going
        self.assertEqual([m["text"] for m in self.ok("GET", f"{self.url}/messages", who=self.bob)["messages"]], ["early"])

    def test_log_export_and_copy(self):
        before = len(self.ok("GET", "/log")["log"])
        self.write("logged")
        self.assertEqual(len(self.ok("GET", "/log")["log"]), before + 1)
        exported = [t for t in self.ok("GET", "/export")["trips"] if t["id"] == self.walk][0]
        self.assertEqual(exported["messages"][0]["text"], "logged")
        new = self.ok("POST", f"{self.url}/copy", {"starts_at": "2027-06-01T08:00:00Z", "with": ["arrangements"]})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{new}/messages")["messages"], [])
        from club.records import Trip
        old = {k: v for k, v in exported.items() if k != "messages"}
        self.assertEqual(Trip.from_dict(old).messages, [])
