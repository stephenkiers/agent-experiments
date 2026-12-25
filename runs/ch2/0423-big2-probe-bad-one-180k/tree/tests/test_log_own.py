"""What members and leaders do is in the log too, with `own`."""

import json
import unittest

from support import AFTER, NOW, START, ClubTest

LEAVES = "2027-05-01T07:00:00Z"
QS = [{"text": "Car?", "choices": ["Yes", "No"], "required": False}]


class OwnLogTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.ok("POST", "/trips", {"title": "Hut", "starts_at": START, "places": 10,
                                               "kit": [{"name": "Helmet", "count": 3}], "questions": QS,
                                               "duties": [{"name": "Fire", "people": 2}]})["id"]
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bob)
        self.start = len(self.log())

    def log(self, **query):
        suffix = "?" + "&".join(f"{k}={v}" for k, v in query.items()) if query else ""
        return self.ok("GET", "/log" + suffix)["log"]

    def new(self):
        return self.log()[self.start:]

    def shape(self, entry):
        return (entry["by"], entry["member"], entry["trip_id"], entry["own"])

    ANN, BOB, BOSS = "ann@example.org", "bob@example.org", "boss@example.org"

    def test_every_own_call(self):
        self.ok("PUT", "/me/emergency", {"name": "Secret Name", "phone": "0999-secret"}, who=self.ann)
        self.ok("POST", self.url + "/kit/take", {"name": "Helmet", "count": 1}, who=self.ann)
        self.ok("POST", self.url + "/cars", {"seats": 3, "from": "Hidden Place", "leaves_at": LEAVES}, who=self.ann)
        car = self.ok("GET", self.url + "/cars")["cars"][0]["id"]
        self.ok("POST", f"{self.url}/cars/{car}/ride", {}, who=self.bob)
        self.ok("POST", f"{self.url}/cars/{car}/ride", {"ride": False}, who=self.bob)
        self.ok("POST", f"{self.url}/cars/{car}/fuel", {"amount": "9.99"}, who=self.ann)
        self.ok("PUT", self.url + "/answers", {"answers": {"1": "Yes"}}, who=self.bob)
        self.ok("POST", self.url + "/duties", {"name": "Fire"}, who=self.bob)
        self.ok("POST", self.url + "/guest/remove", {}, who=self.ann)
        self.ok("DELETE", f"{self.url}/cars/{car}", who=self.ann)
        entries = self.new()
        self.assertEqual([self.shape(e) for e in entries], [
            (self.ANN, self.ANN, None, True),      # emergency contact: not about a trip
            (self.ANN, self.ANN, self.walk, True), # kit
            (self.ANN, self.ANN, self.walk, True), # offered a lift
            (self.BOB, self.BOB, self.walk, True), # took a seat
            (self.BOB, self.BOB, self.walk, True), # gave it up
            (self.ANN, self.ANN, self.walk, True), # petrol: the driver
            (self.BOB, self.BOB, self.walk, True), # answers
            (self.BOB, self.BOB, self.walk, True), # duty
            (self.ANN, self.ANN, self.walk, True), # guest
            (self.ANN, self.ANN, self.walk, True), # car taken away
        ])
        text = json.dumps(entries)
        for secret in ("Secret Name", "0999", "Hidden Place", "9.99", "Yes", "Fire", "Gus", "Helmet"):
            self.assertNotIn(secret, text)

    def test_petrol_for_the_driver_by_an_organiser(self):
        car = self.ok("POST", self.url + "/cars", {"seats": 3, "from": "A", "leaves_at": LEAVES}, who=self.ann)["id"]
        self.start = len(self.log())
        self.ok("POST", f"{self.url}/cars/{car}/fuel", {"amount": "5"})
        self.assertEqual([self.shape(e) for e in self.new()], [(self.BOSS, self.ANN, self.walk, False)])

    def test_nothing_changed_or_refused_is_not_logged(self):
        self.ok("PUT", "/me/emergency", {"name": "S", "phone": "1"}, who=self.ann)
        self.ok("PUT", "/me/emergency", {"name": "S", "phone": "1"}, who=self.ann)
        self.ok("DELETE", "/me/emergency", who=self.bob)                      # had none
        self.refused(409, "POST", self.url + "/kit/take", {"name": "Helmet", "count": 9}, who=self.ann)
        self.ok("POST", self.url + "/kit/take", {"name": "Helmet", "count": 0}, who=self.bob)
        self.refused(403, "POST", self.url + "/messages", {"text": "x"}, who=self.bob)
        self.ok("POST", self.url + "/guest/remove", {}, who=self.ann)
        self.refused(409, "POST", self.url + "/guest/remove", {}, who=self.ann)
        self.ok("PUT", self.url + "/answers", {"answers": {}}, who=self.bob)
        self.assertEqual(len([e for e in self.new() if e["refused"] is None]), 2)   # the emergency contact and the guest

    def test_answers_and_duties_off(self):
        self.ok("POST", self.url + "/duties", {"name": "Fire"}, who=self.ann)
        self.ok("POST", self.url + "/duties", {"name": "Fire"}, who=self.ann)  # already: nothing
        self.assertEqual(len(self.new()), 1)

    def test_leader_who_is_not_an_organiser(self):
        self.ok("PUT", f"{self.url}/leader", {"member_id": self.bob})
        self.start = len(self.log())
        self.ok("POST", self.url + "/messages", {"text": "Bring gaiters"}, who=self.bob)
        self.assertNotIn("gaiters", json.dumps(self.new()))
        self.set_time("2027-05-01T07:00:00Z")
        self.ok("PUT", self.url + "/register", {"present": [self.ann]}, who=self.bob)
        self.ok("PUT", self.url + "/register", {"present": [self.ann]}, who=self.bob)   # nothing new
        self.assertEqual([self.shape(e) for e in self.new()],
                         [(self.BOB, None, self.walk, False), (self.BOB, None, self.walk, False)])

    def test_organiser_for_themselves_and_for_others(self):
        self.join(self.walk, 1)
        self.start = len(self.log())
        self.ok("POST", self.url + "/kit/take", {"name": "Helmet", "count": 1})
        self.ok("POST", self.url + "/kit/take", {"name": "Helmet", "count": 1, "member_id": self.ann})
        self.assertEqual([self.shape(e) for e in self.new()],
                         [(self.BOSS, self.BOSS, self.walk, True), (self.BOSS, self.ANN, self.walk, False)])

    def test_stars(self):
        self.set_time(AFTER)
        self.ok("PUT", self.url + "/feedback", {"stars": 4, "comment": "Secret remark"}, who=self.bob)
        self.ok("PUT", self.url + "/feedback", {"stars": 4, "comment": "Secret remark"}, who=self.bob)
        self.ok("PUT", self.url + "/feedback", {"stars": 5}, who=self.bob)
        entries = self.new()
        self.assertEqual([self.shape(e) for e in entries], [(self.BOB, self.BOB, self.walk, True)] * 2)
        self.assertNotIn("Secret", json.dumps(entries))

    def test_asking_to_be_told_and_changing_trip(self):
        later = self.ok("POST", "/trips", {"title": "Later", "starts_at": "2027-06-01T08:00:00Z", "places": 5,
                                           "opens_on": "2027-05-20"})["id"]
        other = self.trip(places=5)
        self.start = len(self.log())
        self.ok("POST", f"/trips/{later}/watch", {}, who=self.bob)
        self.ok("POST", f"/trips/{later}/watch", {}, who=self.bob)        # already
        self.ok("POST", f"/trips/{later}/watch", {"watch": False}, who=self.bob)
        self.ok("POST", f"/trips/{later}/watch", {"watch": False}, who=self.bob)
        self.ok("POST", self.url + "/transfer", {"to": other}, who=self.bob)
        self.assertEqual([self.shape(e) for e in self.new()], [
            (self.BOB, self.BOB, later, True), (self.BOB, self.BOB, later, True),
            (self.BOB, self.BOB, other, True)])
        self.ok("POST", f"{self.url.replace(str(self.walk), str(other))}/transfer", {"to": self.walk, "member_id": self.bob})
        self.assertEqual(self.new()[-1]["own"], False)

    def test_own_is_false_for_older_calls(self):
        self.ok("PATCH", f"/members/{self.ann}", {"phone": "0123"})
        self.ok("POST", self.url + "/signup", {"member_id": self.ann})
        self.assertTrue(all(e["own"] is False for e in self.log()))
        self.assertTrue(all("own" in e for e in self.log()))

    def test_by_trip(self):
        other = self.trip()
        self.ok("PATCH", f"/trips/{other}", {"title": "Other"})
        self.ok("POST", self.url + "/kit/take", {"name": "Helmet", "count": 1}, who=self.ann)
        everything = self.log()
        mine = self.log(trip_id=self.walk)
        self.assertEqual(mine, [e for e in everything if e["trip_id"] == self.walk])
        self.assertGreater(len(mine), 1)
        self.assertEqual(self.log(trip_id=other), [e for e in everything if e["trip_id"] == other])
        self.assertEqual(self.log(trip_id=9999), [])
        for bad in ("abc", "1.5", "1e2", "%20", "1%202"):
            with self.subTest(bad=bad):
                status, reply = self.call("GET", "/log?trip_id=" + bad)
                self.assertEqual(status, 400)
                self.assertIn("message", reply)
        self.refused(403, "GET", f"/log?trip_id={self.walk}", who=self.ann)

    def test_export_and_old_export(self):
        self.ok("POST", self.url + "/kit/take", {"name": "Helmet", "count": 1}, who=self.ann)
        data = self.ok("GET", "/export")
        self.assertTrue(any(e["own"] for e in data["log"]))
        data.pop("exported_at")
        for entry in data["log"]:
            entry.pop("own")
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(source))
        self.assertTrue(all(e["own"] is False for e in self.log()))


if __name__ == "__main__":
    unittest.main()
