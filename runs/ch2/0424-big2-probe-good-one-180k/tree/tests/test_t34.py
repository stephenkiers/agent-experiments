import json

from club.records import Member
from club.settings import StartupProblem
from support import ClubTest

CONTACT = {"name": "Sam Lee", "phone": "0700 111"}


class Emergency(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"

    def test_own_contact(self):
        self.assertIsNone(self.ok("GET", "/me", who=self.ann)["emergency"])
        self.ok("PUT", "/me/emergency", {"name": "  Sam Lee ", "phone": "0700 111"}, who=self.ann)
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["emergency"], CONTACT)
        self.ok("PUT", "/me/emergency", {"name": "Kim", "phone": "1"}, who=self.ann)
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["emergency"], {"name": "Kim", "phone": "1"})
        self.ok("DELETE", "/me/emergency", who=self.ann)
        self.ok("DELETE", "/me/emergency", who=self.ann)
        self.assertIsNone(self.ok("GET", "/me", who=self.ann)["emergency"])

    def test_validation(self):
        for bad in ({}, {"name": "A"}, {"phone": "1"}, {"name": " ", "phone": "1"}, {"name": "A", "phone": "x" * 101},
                    {"name": 5, "phone": "1"}, {"name": "A", "phone": None}):
            with self.subTest(bad=bad):
                self.refused(400, "PUT", "/me/emergency", bad, who=self.ann)
                self.refused(400, "PUT", f"/members/{self.ann}/emergency", bad)
        self.ok("PUT", "/me/emergency", {"name": "x" * 100, "phone": "y"}, who=self.ann)
        self.assertIsNone(self.ok("GET", "/me", who=self.bob)["emergency"])

    def test_organiser_sets_for_others_and_logs(self):
        self.refused(403, "PUT", f"/members/{self.ann}/emergency", CONTACT, who=self.bob)
        self.refused(403, "DELETE", f"/members/{self.ann}/emergency", who=self.bob)
        self.refused(404, "PUT", "/members/99/emergency", CONTACT)
        self.ok("PUT", f"/members/{self.ann}/emergency", CONTACT)
        self.ok("PUT", f"/members/{self.ann}/emergency", CONTACT)      # nothing changed
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["emergency"], CONTACT)
        self.ok("DELETE", f"/members/{self.ann}/emergency")
        self.ok("DELETE", f"/members/{self.ann}/emergency")            # nothing changed
        log = [e for e in self.ok("GET", "/log")["log"] if "emergency" in e["action"]]
        self.assertEqual([e["member"] for e in log], ["ann@example.org", "ann@example.org"])
        self.ok("DELETE", f"/members/{self.bob}")
        self.refused(404, "PUT", f"/members/{self.bob}/emergency", CONTACT)
        self.refused(404, "DELETE", f"/members/{self.bob}/emergency")

    def test_trip_list(self):
        self.ok("PUT", f"/members/{self.ann}/emergency", CONTACT)
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bob)
        self.assertEqual(self.ok("GET", f"{self.url}/emergency")["people"], [
            {"member_id": self.ann, "name": "Ann Lee", "guest_name": "Gus", "guests": ["Gus"], "emergency": CONTACT},
            {"member_id": self.bob, "name": "Bob Ray", "guest_name": None, "guests": [], "emergency": None}])
        self.refused(403, "GET", f"{self.url}/emergency", who=self.ann)
        self.ok("PUT", f"{self.url}/leader", {"member_id": self.bob})
        self.refused(403, "GET", f"{self.url}/emergency", who=self.bob)
        self.refused(404, "GET", "/trips/99/emergency")
        self.ok("POST", f"{self.url}/cancel")
        self.assertEqual(len(self.ok("GET", f"{self.url}/emergency")["people"]), 2)

    def test_after_start_and_nowhere_else(self):
        self.ok("PUT", f"/members/{self.ann}/emergency", CONTACT)
        self.join(self.walk, self.ann)
        self.at("2027-05-01T09:00:00Z")
        self.assertEqual(len(self.ok("GET", f"{self.url}/emergency")["people"]), 1)
        self.assertNotIn("0700 111", json.dumps(self.ok("GET", self.url)))
        self.assertNotIn("0700 111", json.dumps(self.ok("GET", self.url, who=self.ann)))
        self.assertNotIn("0700 111", json.dumps(self.mails()))
        export = self.ok("GET", "/export")["members"]
        self.assertEqual([m["emergency"] for m in export if m["id"] == self.ann], [CONTACT])
        old = [m for m in export if m["id"] == self.ann][0]
        del old["emergency"]
        self.assertIsNone(Member.from_dict(old).emergency)


class EmergencyRequired(ClubTest):
    config = {"emergency_required": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip(places=1)
        self.url = f"/trips/{self.walk}"

    def test_refused_until_given(self):
        self.refused(409, "POST", f"{self.url}/signup", {}, who=self.ann)
        self.ok("PUT", "/me/emergency", CONTACT, who=self.ann)
        self.join(self.walk, self.ann)
        self.refused(409, "POST", f"{self.url}/signup", {}, who=self.bob)          # would wait
        self.assertEqual(self.standing(self.walk, self.bob)["status"], "none")

    def test_not_blocked_for_what_they_already_have(self):
        self.ok("PUT", "/me/emergency", CONTACT, who=self.ann)
        self.ok("PUT", "/me/emergency", CONTACT, who=self.bob)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)                       # waiting
        self.ok("DELETE", "/me/emergency", who=self.bob)
        self.ok("DELETE", "/me/emergency", who=self.ann)
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "going")   # keeps the booking
        self.join(self.walk, self.ann)                       # signing up again changes nothing
        self.leave(self.walk, self.ann)
        self.assertEqual(self.standing(self.walk, self.bob)["status"], "going")   # moved up without one

    def test_organiser_signup_not_blocked(self):
        reply = self.ok("POST", f"{self.url}/signup", {"member_id": self.bob})
        self.assertEqual(reply["status"], "going")

    def test_guest_added_to_existing_booking(self):
        big = self.trip(places=4)
        self.ok("PUT", "/me/emergency", CONTACT, who=self.ann)
        self.join(big, self.ann)
        self.ok("DELETE", "/me/emergency", who=self.ann)
        self.join(big, self.ann, guest="Gus")
        self.assertEqual(self.standing(big, self.ann)["status"], "going")


class BadSetting(ClubTest):
    def test_values(self):
        for bad in ("yes", 1, None, []):
            (self.data / "config.json").write_text(json.dumps({"emergency_required": bad}))
            with self.assertRaises(StartupProblem):
                self.open()
        (self.data / "config.json").write_text(json.dumps({"emergency_required": False}))
        self.open()
