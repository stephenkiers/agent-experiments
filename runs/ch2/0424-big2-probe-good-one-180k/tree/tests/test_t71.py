from support import ClubTest


class MenuMail(ClubTest):
    config = {"meal_answers_close_day_before": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy, self.dee = self.members("Ann Lee", "Bob Ray", "Cy Dee", "Dee Fox")
        self.walk = self.trip(places=4)
        self.url = f"/trips/{self.walk}"
        for who in (self.ann, self.bob, self.cy):
            self.join(self.walk, who)
        self.chilli = self.meal(name="Chilli", kind="dinner", date="2027-05-01")
        self.soup = self.meal(name="Soup", kind="lunch")

    def meal(self, **body):
        return self.ok("POST", f"{self.url}/meals", body)["id"]

    def send(self, who=1, **body):
        return self.call("POST", f"{self.url}/menu", body, who=who)

    def menu_mails(self):
        return [m for m in self.mails("menu")]

    def body_for(self, first):
        [m] = [m for m in self.menu_mails() if m["to"] == f"{first.lower()}@example.org"]
        return m["body"]

    def test_sent_to_those_going_with_count_and_subject(self):
        self.assertEqual(self.send(), (200, {"sent": 3}))
        self.assertEqual(sorted(self.mailed("menu")), ["ann", "bob", "cy"])
        self.assertIn("Peak walk", self.menu_mails()[0]["subject"])

    def test_lines_in_order(self):
        self.ok("POST", f"{self.url}/meals/{self.chilli}/volunteer", {"role": "cook"}, who=self.ann)
        self.send()
        body = self.body_for("bob")
        lines = body.splitlines()
        i = lines.index("Saturday 1 May 2027: Chilli (dinner), cook Ann L.")
        self.assertTrue(lines[i + 1].startswith("Answer by "))
        self.assertEqual(lines[i + 2:], ["Soup (lunch), no cook yet", "Allergies: none", "", "boss"])

    def test_text_comes_first_and_is_trimmed(self):
        self.send(text="  Bring a spoon  ")
        body = self.body_for("ann")
        self.assertLess(body.index("Bring a spoon"), body.index("Chilli"))
        self.assertNotIn("  Bring", body)

    def test_not_for_you_and_other_readers_unaffected(self):
        self.ok("POST", f"{self.url}/meals/{self.soup}/attendance", {"eating": False}, who=self.bob)
        self.send()
        self.assertIn("Soup (lunch), no cook yet - not for you", self.body_for("bob"))
        self.assertNotIn("not for you", self.body_for("ann"))

    def test_answer_by_line_only_while_open(self):
        self.send()
        lines = self.body_for("ann").splitlines()
        i = lines.index("Saturday 1 May 2027: Chilli (dinner), no cook yet")
        self.assertEqual(lines[i + 1], "Answer by Saturday 1 May 2027 at 00:00")
        self.assertFalse(lines[lines.index("Soup (lunch), no cook yet") + 1].startswith("Answer by"))
        self.set_time("2027-04-30T23:00:00Z")
        self.send()
        mine = [m for m in self.menu_mails() if m["to"] == "ann@example.org"][-1]["body"]
        self.assertNotIn("Answer by", mine)

    def test_answer_by_in_readers_zone(self):
        self.ok("PATCH", "/me", {"timezone": "America/New_York"}, who=self.ann)
        self.send()
        self.assertIn("Answer by Saturday 1 May 2027 at 00:00 (America/New_York)", self.body_for("ann"))

    def test_allergies_of_going_and_guests_only(self):
        self.ok("PUT", "/diet", {"allergies": ["peanuts", "Eggs"]}, who=self.ann)
        self.ok("PUT", "/diet", {"allergies": ["milk"]}, who=self.dee)
        self.ok("POST", f"{self.url}/signup", {"guest_name": "Gus", "guest_allergies": ["celery"]}, who=self.bob)
        self.join(self.walk, self.dee)                                           # waiting
        self.send()
        self.assertIn("Allergies: celery, eggs, peanuts", self.body_for("cy"))

    def test_who_may_send_and_see(self):
        self.assertEqual(self.send(who=self.ann)[0], 403)
        self.assertEqual(self.call("POST", "/trips/99/menu", {})[0], 404)
        self.ok("PUT", f"{self.url}/leader", {"member_id": self.bob})
        self.assertEqual(self.send(who=self.bob)[0], 200)
        self.assertEqual(self.call("GET", f"{self.url}/menu", who=self.dee)[0], 403)
        self.assertEqual(self.call("GET", f"{self.url}/menu", who=self.ann)[0], 200)
        self.assertEqual(self.call("GET", f"{self.url}/menu")[0], 200)

    def test_bad_text(self):
        for bad in ("", "   ", "x" * 501, 5, None, ["a"]):
            status, reply = self.send(text=bad)
            self.assertEqual(status, 400, bad)
            self.assertTrue(reply["message"])
        self.assertEqual(self.menu_mails(), [])
        self.assertEqual(self.send(text="x" * 500)[0], 200)

    def test_no_meals_and_cancelled(self):
        bare = self.trip()
        for call in (self.call("POST", f"/trips/{bare}/menu", {}), self.call("GET", f"/trips/{bare}/menu")):
            self.assertEqual(call[0], 409)
            self.assertTrue(call[1]["message"])
        self.ok("POST", f"{self.url}/cancel", {})
        status, reply = self.send()
        self.assertEqual(status, 409)
        self.assertTrue(reply["message"])

    def test_again_and_after_start(self):
        self.send()
        self.send()
        self.assertEqual(len(self.menu_mails()), 6)
        self.at("2027-05-01T10:00:00Z")
        self.assertEqual(self.send()[0], 200)

    def test_get_matches_mail_without_text(self):
        self.ok("POST", f"{self.url}/meals/{self.soup}/attendance", {"eating": False}, who=self.bob)
        text = self.ok("GET", f"{self.url}/menu", who=self.bob)["text"]
        self.send(text="Hello all")
        self.assertIn(text, self.body_for("bob"))
        self.assertNotIn("Hello all", text)
        self.assertIn("not for you", text)

    def test_nothing_changed_and_late_joiner_not_sent(self):
        before = self.ok("GET", f"{self.url}/meals", who=self.ann)
        self.send()
        self.assertEqual(self.ok("GET", f"{self.url}/meals", who=self.ann), before)
        self.join(self.walk, self.dee)
        self.assertEqual(sorted(self.mailed("menu")), ["ann", "bob", "cy"])

    def test_log_entry_only_when_sent(self):
        n = len(self.ok("GET", "/log")["log"])
        self.send(text="")
        self.assertEqual(len(self.ok("GET", "/log")["log"]), n)
        self.send()
        self.assertEqual(len(self.ok("GET", "/log")["log"]), n + 1)
