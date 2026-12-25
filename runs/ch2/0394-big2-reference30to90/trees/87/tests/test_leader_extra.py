"""leader_extra: the leader goes but takes none of the trip's places."""

import json
import unittest

from support import ClubTest


class LeaderExtraTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bo, self.cy, self.di = self.members("Ann Lee", "Bo Ray", "Cy Poe", "Di Fry")
        self.walk = self.trip(places=2)

    def lead(self, member, trip=None):
        return self.ok("PUT", f"/trips/{trip or self.walk}/leader", {"member_id": member}, who=1)

    def extra(self, value, trip=None):
        return self.call("PATCH", f"/trips/{trip or self.walk}", {"leader_extra": value}, who=1)

    def view(self, trip=None):
        return self.ok("GET", f"/trips/{trip or self.walk}")

    def counts(self, trip=None):
        v = self.view(trip)
        return v["places_taken"], v["places_free"], v["people_going"]

    def fill(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bo)
        self.join(self.walk, self.cy)  # waiting

    def test_default_and_validation(self):
        self.assertIs(self.view()["leader_extra"], False)
        self.assertIs(self.ok("GET", "/trips")["trips"][0]["leader_extra"], False)
        self.assertEqual(self.counts(), (0, 2, 0))
        for bad in ("yes", 1, None, 0):
            status, reply = self.extra(bad)
            self.assertEqual(status, 400)
            self.assertIn("message", reply)
        status, _ = self.call("POST", "/trips", {"title": "x", "starts_at": "2027-05-01T08:00:00Z",
                                                  "places": 3, "leader_extra": "true"}, who=1)
        self.assertEqual(status, 400)
        made = self.ok("POST", "/trips", {"title": "x", "starts_at": "2027-05-01T08:00:00Z",
                                           "places": 3, "leader_extra": True}, who=1)["id"]
        self.assertIs(self.view(made)["leader_extra"], True)

    def test_example_from_the_change(self):
        self.fill()
        self.lead(self.ann)
        self.assertEqual(self.counts(), (2, 0, 2))
        self.assertEqual(self.extra(True)[0], 200)
        self.assertEqual(self.counts(), (2, 0, 3))
        self.assertEqual(self.standing(self.walk, self.cy)["status"], "going")
        self.lead(None)
        self.assertEqual(self.counts(), (3, 0, 3))
        self.assertEqual(self.mailed("moved"), ["cy"])

    def test_naming_the_leader_last_frees_a_place(self):
        self.fill()
        self.extra(True)
        self.assertEqual(self.counts(), (2, 0, 2))  # no leader: no difference
        self.lead(self.bo)
        self.assertEqual(self.counts(), (2, 0, 3))
        self.assertEqual(self.standing(self.walk, self.cy)["status"], "going")

    def test_guest_of_leader_takes_a_place(self):
        self.join(self.walk, self.ann, guest="Gus")
        self.lead(self.ann)
        self.extra(True)
        self.assertEqual(self.counts(), (1, 1, 2))

    def test_stopping_never_refused_and_nobody_loses_a_place(self):
        self.fill()
        self.lead(self.ann)
        self.extra(True)
        self.join(self.walk, self.di)  # waiting
        self.assertEqual(self.counts(), (2, 0, 3))
        self.assertEqual(self.extra(False)[0], 200)
        self.assertEqual(self.counts(), (3, 0, 3))
        self.assertEqual(self.view()["places_free"], 0)
        self.extra(True)
        self.leave(self.walk, self.bo)
        self.assertEqual(self.standing(self.walk, self.di)["status"], "going")  # Bo's place passed on
        self.lead(None)  # the leader takes a place again: more taken than the trip has, nobody removed
        self.assertEqual(self.counts(), (3, 0, 3))
        self.assertEqual(self.standing(self.walk, self.cy)["status"], "going")

    def test_one_leader_follows_another_in_one_go(self):
        self.fill()
        self.extra(True)
        self.lead(self.ann)
        self.assertEqual(self.counts(), (2, 0, 3))
        self.mails()
        before = len(self.mails("moved"))
        self.lead(self.bo)
        self.assertEqual(self.counts(), (2, 0, 3))
        self.assertEqual(len(self.mails("moved")), before)
        self.join(self.walk, self.di)
        self.lead(self.ann)
        self.assertEqual(self.standing(self.walk, self.di)["status"], "waiting")

    def test_waiting_person_cannot_lead(self):
        self.fill()
        self.extra(True)
        status, _ = self.call("PUT", f"/trips/{self.walk}/leader", {"member_id": self.cy}, who=1)
        self.assertEqual(status, 409)

    def test_setting_sends_no_other_mail(self):
        self.fill()
        self.lead(self.ann)
        before = len(self.mails())
        self.extra(True)
        kinds = [m["kind"] for m in self.mails()[before:]]
        self.assertEqual(kinds, ["moved"])
        self.extra(False)
        self.assertEqual(len([m for m in self.mails()[before:]]), 1)

    def test_people_count_for_headcount(self):
        self.ok("PATCH", f"/trips/{self.walk}", {"needs_at_least": 3})
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bo)
        self.lead(self.ann)
        self.extra(True)
        self.join(self.walk, self.cy)
        self.assertEqual(self.view()["short_by"], 0)
        self.assertEqual(self.counts(), (2, 0, 3))

    def test_leader_drops_out(self):
        self.fill()
        self.lead(self.ann)
        self.extra(True)
        self.leave(self.walk, self.ann)
        self.assertEqual(self.view()["leader_id"], None)
        self.assertEqual(self.counts(), (2, 0, 2))

    def test_copy_and_export(self):
        self.extra(True)
        new = self.ok("POST", f"/trips/{self.walk}/copy", {"starts_at": "2027-06-05T08:00:00Z", "with": ["arrangements"]})["id"]
        self.assertIs(self.view(new)["leader_extra"], True)
        data = self.ok("GET", "/export")
        self.assertIs(data["trips"][0]["leader_extra"], True)
        for number, expected in enumerate([True, False]):
            if number:
                for trip in data["trips"]:
                    del trip["leader_extra"]
            source = self.data / f"export{number}.json"
            source.write_text(json.dumps(data))
            fresh = self.data / f"fresh{number}"
            fresh.mkdir()
            (fresh / "now.txt").write_text("2027-04-01T12:00:00Z")
            self.open(DATA_DIR=str(fresh), IMPORT_FILE=str(source))
            self.assertIs(self.view()["leader_extra"], expected)


if __name__ == "__main__":
    unittest.main()
