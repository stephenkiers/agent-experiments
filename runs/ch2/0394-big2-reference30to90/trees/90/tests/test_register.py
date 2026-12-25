"""The register: who actually turned up."""

import json
import unittest

from support import ClubTest, START

OPEN = "2027-05-01T06:00:00Z"      # exactly 2 hours before the start
TOO_EARLY = "2027-05-01T05:59:59Z"


class RegisterTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy, self.dee = self.members("Ann Lee", "Bob Ray", "Cy Poe", "Dee Fox")
        self.walk = self.trip(places=3)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        self.join(self.walk, self.dee)  # 4 seats of 3: dee waits
        self.set_time(OPEN)

    def put(self, body, who=1, trip=None):
        return self.call("PUT", f"/trips/{trip or self.walk}/register", body, who=who)

    def get(self, who=1):
        return self.ok("GET", f"/trips/{self.walk}/register", who=who)

    def test_marking_and_guest_rules(self):
        self.assertEqual(self.get(), {"people": [
            {"member_id": self.ann, "name": "Ann Lee", "guest_name": None, "guests": [], "present": None,
             "guest_present": None, "guests_present": []},
            {"member_id": self.bob, "name": "Bob Ray", "guest_name": "Gus", "guests": ["Gus"], "present": None,
             "guest_present": None, "guests_present": [{"name": "Gus", "present": None}]}],
            "present": 0, "absent": 0, "unmarked": 3})
        self.ok("PUT", f"/trips/{self.walk}/register", {"present": [self.ann, self.bob]})
        reg = self.get()
        self.assertEqual([p["guest_present"] for p in reg["people"]], [None, True])
        self.assertEqual((reg["present"], reg["absent"], reg["unmarked"]), (3, 0, 0))
        self.ok("PUT", f"/trips/{self.walk}/register", {"present": [self.bob], "guests_absent": [self.bob]})
        self.assertEqual(self.get()["people"][1]["guest_present"], False)
        self.ok("PUT", f"/trips/{self.walk}/register", {"present": [self.bob]})  # settled afresh
        self.assertEqual(self.get()["people"][1]["guest_present"], True)
        self.ok("PUT", f"/trips/{self.walk}/register", {"absent": [self.bob]})
        reg = self.get()
        self.assertEqual((reg["people"][1]["present"], reg["people"][1]["guest_present"]), (False, False))
        self.assertEqual((reg["present"], reg["absent"], reg["unmarked"]), (1, 2, 0))
        self.ok("PUT", f"/trips/{self.walk}/register", {})  # nothing named keeps the marks
        self.assertEqual(self.get()["absent"], 2)

    def test_who_may(self):
        self.refused(403, "PUT", f"/trips/{self.walk}/register", {"present": [self.ann]}, who=self.ann)
        self.refused(403, "GET", f"/trips/{self.walk}/register", who=self.ann)
        self.ok("PUT", f"/trips/{self.walk}/leader", {"member_id": self.ann})
        self.ok("PUT", f"/trips/{self.walk}/register", {"present": [self.ann]}, who=self.ann)
        self.ok("GET", f"/trips/{self.walk}/register", who=self.ann)
        self.refused(403, "GET", f"/trips/{self.walk}/register", who=self.bob)
        self.refused(404, "GET", "/trips/99/register")
        self.refused(404, "PUT", "/trips/99/register", {})

    def test_bad_requests_mark_nothing(self):
        bad = [{"present": [self.cy]}, {"present": [self.dee]}, {"absent": [999]},
               {"present": [self.ann, self.bob], "absent": [self.bob]},
               {"guests_absent": [self.bob]}, {"absent": [self.bob], "guests_absent": [self.bob]},
               {"present": [self.ann], "guests_absent": [self.ann]},
               {"present": "1"}, {"present": None}, {"absent": [True]}, {"present": ["1"]},
               {"present": [1.5]}, {"present": [self.ann, {"x": 1}]}, {"guests_absent": 3}]
        for body in bad:
            with self.subTest(body=body):
                message = self.refused(400, "PUT", f"/trips/{self.walk}/register",
                                       {"present": [self.ann], **body} if "absent" not in body and "present" not in body
                                       else body)
                self.assertTrue(message)
        self.refused(400, "PUT", f"/trips/{self.walk}/register", raw=b"[1]")
        self.assertEqual(self.get()["unmarked"], 3)

    def test_timing(self):
        self.set_time(TOO_EARLY)
        self.refused(409, "PUT", f"/trips/{self.walk}/register", {"present": [self.ann]})
        self.assertEqual(self.get()["unmarked"], 3)
        self.set_time(OPEN)
        self.ok("PUT", f"/trips/{self.walk}/register", {"present": [self.ann]})
        self.set_time("2028-01-01T00:00:00Z")  # no last day
        self.ok("PUT", f"/trips/{self.walk}/register", {"absent": [self.ann]})

    def test_cancelled(self):
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.refused(409, "PUT", f"/trips/{self.walk}/register", {"present": [self.ann]})
        self.assertEqual(self.get()["unmarked"], 3)

    def test_dropping_out_loses_the_mark(self):
        self.walk = self.trip(places=10)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.ok("PUT", f"/trips/{self.walk}/register", {"present": [self.ann, self.bob]})
        self.leave(self.walk, self.bob)
        self.assertEqual([p["member_id"] for p in self.get()["people"]], [self.ann])
        self.join(self.walk, self.bob)  # back, as someone new
        people = {p["member_id"]: p for p in self.get()["people"]}
        self.assertEqual((people[self.ann]["present"], people[self.bob]["present"]), (True, None))

    def test_guest_added_later_follows_the_member(self):
        self.walk = self.trip(places=10)
        self.join(self.walk, self.ann)
        self.ok("PUT", f"/trips/{self.walk}/register", {"present": [self.ann]})
        self.ok("POST", f"/trips/{self.walk}/signup", {"guest_name": "Gil"}, who=self.ann)
        self.assertEqual(self.get()["people"][0]["guest_present"], True)

    def test_costs_unchanged_and_stats(self):
        stats = lambda: self.ok("GET", "/stats")["no_shows"]
        self.assertEqual(stats(), 0)
        self.ok("PUT", f"/trips/{self.walk}/register", {"absent": [self.bob, self.ann]})
        self.assertEqual(stats(), 0)  # not started yet
        self.set_time(START)
        self.assertEqual(stats(), 3)
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.assertEqual(stats(), 0)  # cancelled trips do not count

    def test_export_import_and_copy(self):
        self.ok("PUT", f"/trips/{self.walk}/register", {"present": [self.bob], "guests_absent": [self.bob],
                                                         "absent": [self.ann]})
        exported = self.ok("GET", "/export")
        copy = self.ok("POST", f"/trips/{self.walk}/copy", {"starts_at": "2027-06-01T08:00:00Z"})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{copy}/register")["unmarked"], 0)
        self.open()
        self.assertEqual(self.get()["people"][1]["guest_present"], False)  # survives a restart
        old = json.loads(json.dumps(exported))
        for trip in old["trips"]:
            for booking in trip["going"] + trip["waiting"]:
                booking.pop("present", None)
                booking.pop("guest_present", None)
        source = self.data / "old.json"
        source.write_text(json.dumps(old))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(OPEN)
        self.open(IMPORT_FILE=str(source))  # an old export loads, nobody marked
        self.assertEqual(self.get()["unmarked"], 3)


if __name__ == "__main__":
    unittest.main()
