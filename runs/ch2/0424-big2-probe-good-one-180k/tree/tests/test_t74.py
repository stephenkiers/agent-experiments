import json

from support import ClubTest

LEAVES = "2027-05-01T06:00:00Z"
LINE = "Please take your kit, lift and duties again."


class CancelGivesBack(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.walk = self.trip(places=6)
        self.url = f"/trips/{self.walk}"
        self.ok("PATCH", self.url, {"kit": [{"name": "Helmet", "count": 4}, {"name": "Rope", "count": 2}],
                                    "duties": [{"name": "Washing up", "people": 2}, {"name": "Cooking", "people": 1}]})
        for member in (self.ann, self.bob, self.cat, self.dan):
            self.join(self.walk, member)
        self.ok("POST", f"{self.url}/kit/take", {"name": "Helmet", "count": 1}, who=self.bob)
        self.ok("POST", f"{self.url}/kit/take", {"name": "Rope", "count": 1}, who=self.bob)
        self.ok("POST", f"{self.url}/kit/take", {"name": "Helmet", "count": 1}, who=self.cat)
        self.ok("POST", f"{self.url}/cars", {"seats": 3, "from": "Station", "leaves_at": LEAVES}, who=self.ann)
        self.ok("POST", f"{self.url}/cars/1/ride", {}, who=self.bob)
        self.ok("POST", f"{self.url}/duties", {"name": "Washing up"}, who=self.bob)
        self.ok("POST", f"{self.url}/duties", {"name": "Cooking"}, who=self.cat)
        self.ok("POST", f"{self.url}/duties", {"name": "Washing up"}, who=self.ann)

    def body_for(self, kind, name):
        found = [m for m in self.mails(kind) if m["body"].startswith(f"Hello {name} ")]
        self.assertEqual(len(found), 1)
        return found[0]["body"]

    def test_everything_freed(self):
        before = len(self.mails("car_gone"))
        self.ok("POST", f"{self.url}/cancel")
        kit = self.ok("GET", f"{self.url}/kit")["kit"]
        self.assertEqual([(k["name"], k["free"]) for k in kit], [("Helmet", 4), ("Rope", 2)])
        self.assertEqual(self.ok("GET", f"{self.url}/cars")["cars"], [])
        duties = self.ok("GET", f"{self.url}/duties")["duties"]
        self.assertEqual([(d["name"], d["done_by"]) for d in duties], [("Washing up", []), ("Cooking", [])])
        self.assertEqual(len(self.mails("car_gone")), before)
        self.assertEqual(len(self.mails("car_rider")), 1)

    def test_cancel_mail_lines(self):
        self.ok("POST", f"{self.url}/cancel")
        self.assertIn("No longer yours: Helmet 1, Rope 1, a seat in a car, Washing up\n", self.body_for("cancelled", "Bob"))
        self.assertIn("No longer yours: your car, Washing up\n", self.body_for("cancelled", "Ann"))
        self.assertIn("No longer yours: Helmet 1, Cooking\n", self.body_for("cancelled", "Cat"))
        self.assertNotIn("No longer yours", self.body_for("cancelled", "Dan"))

    def test_restore_mail_and_nothing_given_back(self):
        self.ok("POST", f"{self.url}/cancel")
        self.ok("POST", f"{self.url}/restore")
        for name, has in (("Ann", True), ("Bob", True), ("Cat", True), ("Dan", False)):
            self.assertEqual(LINE in self.body_for("reopened", name), has, name)
        self.assertEqual(self.ok("GET", f"{self.url}/cars")["cars"], [])
        self.assertEqual(self.ok("GET", f"{self.url}/kit")["kit"][0]["free"], 4)
        self.assertEqual(self.ok("GET", f"{self.url}/duties")["duties"][0]["done_by"], [])

    def test_left_before_restore_gets_no_line(self):
        self.ok("POST", f"{self.url}/cancel")
        self.ok("DELETE", f"/members/{self.cat}")
        self.ok("POST", f"{self.url}/restore")
        self.assertNotIn(LINE, self.body_for("reopened", "Cat"))

    def test_second_cancel_after_retaking(self):
        self.ok("POST", f"{self.url}/cancel")
        self.ok("POST", f"{self.url}/restore")
        self.ok("POST", f"{self.url}/kit/take", {"name": "Rope", "count": 1}, who=self.dan)
        self.ok("POST", f"{self.url}/cancel")
        found = [m for m in self.mails("cancelled") if m["body"].startswith("Hello Dan ")]
        self.assertIn("No longer yours: Rope 1\n", found[-1]["body"])
        self.ok("POST", f"{self.url}/restore")
        found = [m for m in self.mails("reopened") if m["body"].startswith("Hello Dan ")]
        self.assertIn(LINE, found[-1]["body"])
        found = [m for m in self.mails("reopened") if m["body"].startswith("Hello Bob ")]
        self.assertNotIn(LINE, found[-1]["body"])

    def test_series_rest_frees_each(self):
        self.ok("POST", f"{self.url}/cancel", {"series": "rest"})
        self.assertEqual(self.ok("GET", f"{self.url}/cars")["cars"], [])

    def test_too_few_frees(self):
        self.ok("PATCH", self.url, {"needs_at_least": 6, "decide_by": "2027-04-10", "cancel_if_short": True})
        self.at("2027-04-11T09:00:00Z")
        self.assertTrue(self.ok("GET", self.url)["cancelled"])
        self.assertEqual(self.ok("GET", f"{self.url}/cars")["cars"], [])
        self.assertEqual(self.ok("GET", f"{self.url}/kit")["kit"][0]["free"], 4)
        self.assertIn("No longer yours: your car", self.body_for("cancelled", "Ann"))

    def test_export_keeps_who_for_reopened(self):
        self.ok("POST", f"{self.url}/cancel")
        export = self.ok("GET", "/export")
        source = self.data / "new.json"
        source.write_text(json.dumps(export))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.ok("POST", f"{self.url}/restore")
        self.assertIn(LINE, self.body_for("reopened", "Bob"))
        self.assertNotIn(LINE, self.body_for("reopened", "Dan"))

    def test_old_export_keeps_what_people_had(self):
        # a trip cancelled before this change: nothing freed, nothing said, all back on restore
        self.ok("POST", f"{self.url}/cancel")
        export = self.ok("GET", "/export")
        for trip in export["trips"]:
            trip.pop("freed_on_cancel", None)
            trip["kit_taken"] = {"helmet": {str(self.bob): 1}}
        source = self.data / "old.json"
        source.write_text(json.dumps(export))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.ok("POST", f"{self.url}/restore")
        self.assertEqual(self.ok("GET", f"{self.url}/kit", who=self.bob)["kit"][0]["mine"], 1)
        self.assertNotIn(LINE, self.body_for("reopened", "Bob"))
