"""Duties on a trip: the list, putting people down, mail, the sheet, the joining note and the export."""

import json
import unittest

from support import ClubTest, START

WASH = {"name": "Washing up", "people": 2}
FIRE = {"name": "fire", "people": 1}


class DutiesTest(ClubTest):
    config = {"trip_sheet_hour": 18}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy = self.members("Ann Lee", "Bo King", "Cy Poe")
        self.walk = self.trip()
        self.ok("PATCH", f"/trips/{self.walk}", {"duties": [WASH, FIRE]})
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)

    def take(self, name, who, **extra):
        return self.call("POST", f"/trips/{self.walk}/duties", {"name": name, **extra}, who=who)

    def listed(self, who=1):
        return self.ok("GET", f"/trips/{self.walk}/duties", who=who)["duties"]

    def who(self, name):
        return [p["member_id"] for d in self.listed() if d["name"] == name for p in d["done_by"]]

    def test_empty_by_default_and_set_on_create(self):
        other = self.trip()
        self.assertEqual(self.ok("GET", f"/trips/{other}/duties")["duties"], [])
        made = self.ok("POST", "/trips", {"title": "X", "starts_at": START, "places": 2, "duties": [WASH]})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{made}/duties")["duties"],
                         [{"name": "Washing up", "people": 2, "free": 2, "done_by": []}])

    def test_bad_lists_are_400(self):
        for duties in ("x", [1], [{"people": 1}], [{"name": "", "people": 1}], [{"name": "a" * 61, "people": 1}],
                       [{"name": "a\nb", "people": 1}], [{"name": " Hat ", "people": 1}, {"name": "hat", "people": 2}],
                       [{"name": "a", "people": 0}], [{"name": "a", "people": 1.5}], [{"name": "a", "people": True}],
                       [{"name": "a", "people": "2"}], [{"name": 5, "people": 2}], [{"name": "a"}]):
            msg = self.refused(400, "PATCH", f"/trips/{self.walk}", {"duties": duties})
            self.assertTrue(msg)
            self.refused(400, "POST", "/trips", {"title": "X", "starts_at": START, "places": 2, "duties": duties})
        self.assertEqual(len(self.listed()), 2)
        self.ok("PATCH", f"/trips/{self.walk}", {"duties": [{"name": "a" * 60, "people": 1}]})

    def test_put_down_take_off_and_repeat(self):
        status, reply = self.take("WASHING UP ", self.ann)
        self.assertEqual(status, 200)
        self.assertEqual(self.take("washing up", self.ann)[0], 200)  # twice changes nothing
        self.assertEqual(self.take("fire", self.ann)[0], 200)  # several duties
        self.assertEqual(self.take("washing up", self.bob)[0], 200)
        self.assertEqual(self.who("Washing up"), [self.ann, self.bob])
        self.assertEqual(self.take("washing up", self.ann, take=False)[0], 200)
        self.assertEqual(self.take("washing up", self.ann, take=False)[0], 200)  # nothing to take off
        self.assertEqual(self.who("Washing up"), [self.bob])
        self.assertEqual(self.who("fire"), [self.ann])
        self.assertEqual(self.take("washing up", self.cy, take=False)[0], 200)

    def test_refusals(self):
        self.assertEqual(self.take("fire", self.cy)[0], 409)  # not going
        self.take("fire", self.ann)
        self.assertEqual(self.take("fire", self.bob)[0], 409)  # full
        self.assertEqual(self.take("fire", self.ann)[0], 200)  # already on it, though full
        self.assertEqual(self.take("rope", self.ann)[0], 404)
        self.assertEqual(self.call("POST", "/trips/999/duties", {"name": "fire"})[0], 404)
        for bad in ("false", 0, None, 1):
            self.assertEqual(self.take("fire", self.bob, take=bad)[0], 400)
        self.assertEqual(self.take(5, self.bob)[0], 400)
        self.assertEqual(self.take("washing up", self.ann, member_id=self.bob)[0], 403)
        self.assertTrue(self.take("fire", self.cy)[1]["message"])
        self.refused(403, "GET", f"/trips/{self.walk}/duties", who=self.cy)
        self.assertEqual(self.who("fire"), [self.ann])

    def test_closed_trip(self):
        self.take("fire", self.ann)
        self.ok("POST", f"/trips/{self.walk}/cancel", {})
        self.assertEqual(self.take("fire", self.ann, take=False)[0], 409)
        self.assertEqual(self.take("washing up", self.bob)[0], 409)
        started = self.trip()
        self.ok("PATCH", f"/trips/{started}", {"duties": [FIRE]})
        self.join(started, self.ann)
        self.set_time("2027-05-01T09:00:00Z")
        self.assertEqual(self.call("POST", f"/trips/{started}/duties", {"name": "fire"}, who=self.ann)[0], 409)

    def test_leaving_frees_duties(self):
        self.take("fire", self.ann)
        self.take("washing up", self.ann)
        self.leave(self.walk, self.ann)
        self.at("2027-04-02T13:00:00Z")
        self.assertEqual(self.who("fire"), [])
        self.assertEqual(self.who("Washing up"), [])

    def test_organiser_acts_for_others_and_mail(self):
        self.assertEqual(self.take("fire", 1, member_id=self.ann)[0], 200)
        self.assertEqual(self.take("fire", 1, member_id=self.cy)[0], 409)
        self.assertEqual(self.take("fire", 1, member_id=999)[0], 404)
        mails = self.mails("duty")
        self.assertEqual(self.mailed("duty"), ["ann"])
        self.assertIn("fire", mails[0]["body"])
        self.assertIn("Peak walk", mails[0]["body"])
        self.assertIn("put you down", mails[0]["body"])
        self.take("fire", 1, member_id=self.ann, take=False)
        self.assertIn("taken you off", self.mails("duty")[1]["body"])
        self.take("fire", self.bob)  # one's own choice: Bo has a copy too (Change 87)
        self.assertEqual(len(self.mails("duty")), 3)
        self.assertEqual(self.mailed("duty")[2], "bo")
        self.assertIn("You have put yourself down for the duty fire", self.mails("duty")[2]["body"])

    def test_patch_trims_and_drops(self):
        self.take("washing up", self.ann)
        self.take("washing up", self.bob)
        self.take("fire", self.ann)
        self.ok("PATCH", f"/trips/{self.walk}", {"duties": [{"name": "WASHING UP", "people": 1}, {"name": "fire", "people": 1}]})
        self.assertEqual(self.who("WASHING UP"), [self.ann])
        self.assertEqual(self.mailed("duty")[3:], ["bo"])  # the first three are their own takings
        self.assertIn("taken you off", self.mails("duty")[3]["body"])
        self.ok("PATCH", f"/trips/{self.walk}", {"duties": [{"name": "washing up", "people": 3}]})
        self.assertEqual(self.mailed("duty")[3:], ["bo", "ann"])  # fire left out
        self.assertEqual([d["name"] for d in self.listed()], ["washing up"])
        self.assertEqual(self.who("washing up"), [self.ann])
        self.ok("PATCH", f"/trips/{self.walk}", {"title": "New"})  # no duties key: unchanged
        self.assertEqual(len(self.listed()), 1)

    def test_who_sees_what_names(self):
        self.take("fire", self.bob)
        self.assertEqual(self.listed(who=self.ann)[1]["done_by"], [{"member_id": self.bob, "name": "Bo K.", "kept_until": None}])
        self.assertEqual(self.listed()[1]["done_by"], [{"member_id": self.bob, "name": "Bo King", "kept_until": None}])

    def test_sheet_and_note(self):
        self.take("washing up", self.ann)
        self.take("washing up", self.bob)
        self.ok("PATCH", f"/trips/{self.walk}", {"kit": [{"name": "Helmet", "count": 2}]})
        self.at("2027-04-30T17:00:00Z")
        sheet = self.mails("trip_sheet")[0]["body"]
        self.assertTrue(sheet.endswith("Kit: none\nWashing up: Ann Lee, Bo King\nfire: nobody\n"), sheet)
        note = self.office_note()
        self.assertTrue(note.endswith("\nDuties: Washing up\n"), note)
        other = self.ok("GET", f"/trips/{self.walk}/note", who=self.bob)["text"]
        self.assertIn("Duties: Washing up", other)
        self.take("fire", self.bob)
        self.assertTrue(self.ok("GET", f"/trips/{self.walk}/note", who=self.bob)["text"].endswith("Duties: Washing up, fire\n"))

    def office_note(self):
        reply = self.ok("GET", f"/trips/{self.walk}/note", who=self.ann)
        return reply["text"]

    def test_no_duty_lines_without_duties(self):
        plain = self.trip()
        self.join(plain, self.ann)
        body = self.ok("GET", f"/trips/{plain}/note", who=self.ann)["text"]
        self.assertNotIn("Duties", body)

    def test_export_and_old_export(self):
        self.take("fire", self.ann)
        data = self.ok("GET", "/export")
        trip = [t for t in data["trips"] if t["id"] == self.walk][0]
        self.assertEqual(trip["duties"][1], {"name": "fire", "people": 1, "done_by": [self.ann]})
        from club.records import ClubRecord
        record = ClubRecord.from_dict(data)
        self.assertEqual(record.trips[self.walk].duties[1].done_by, [self.ann])
        for t in data["trips"]:
            del t["duties"]
        old = ClubRecord.from_dict(data)
        self.assertEqual(old.trips[self.walk].duties, [])

    def test_copy_keeps_duties_without_people(self):
        self.take("fire", self.ann)
        copy = self.ok("POST", f"/trips/{self.walk}/copy", {"starts_at": "2027-06-01T08:00:00Z", "with": ["arrangements"]})["id"]
        listed = self.ok("GET", f"/trips/{copy}/duties")["duties"]
        self.assertEqual([(d["name"], d["people"], d["done_by"]) for d in listed],
                         [("Washing up", 2, []), ("fire", 1, [])])

    def test_cancel_frees_duties_and_restore_does_not_give_them_back(self):
        self.take("fire", self.ann)
        self.ok("POST", f"/trips/{self.walk}/cancel", {})
        self.assertEqual(self.who("fire"), [])
        self.assertEqual([d["name"] for d in self.listed()], ["Washing up", "fire"])
        self.ok("POST", f"/trips/{self.walk}/restore", {})
        self.assertEqual(self.who("fire"), [])


if __name__ == "__main__":
    unittest.main()
