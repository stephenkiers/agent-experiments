"""A last day for paying a trip's deposit, and the mail when it passes."""

import json
import unittest

from support import AFTER, START, ClubTest

DAY = "2027-04-10"
ON_THE_DAY = "2027-04-10T22:30:00Z"   # 23:30 in London
OVER = "2027-04-10T23:30:00Z"         # 00:30 the next day in London


class DepositByTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy = self.members("Ann Lee", "Bob Ray", "Cy Poe")
        self.walk = self.trip(places=2)
        self.url = f"/trips/{self.walk}"
        self.ok("PATCH", self.url, {"deposit": "10.00", "deposit_by": DAY})
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cy)  # waiting

    def paid(self, member, amount=None):
        body = {"member_id": member, "held_by": 1}
        if amount is not None:
            body["amount"] = amount
        self.ok("POST", f"{self.url}/deposits", body)

    def test_field_is_kept_and_listed(self):
        self.assertEqual(self.ok("GET", self.url)["deposit_by"], DAY)
        self.assertEqual(self.ok("GET", "/trips")["trips"][0]["deposit_by"], DAY)
        other = self.trip()
        self.assertIsNone(self.ok("GET", f"/trips/{other}")["deposit_by"])
        made = self.ok("POST", "/trips", {"title": "T", "starts_at": START, "places": 4, "deposit_by": DAY})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{made}")["deposit_by"], DAY)
        self.ok("PATCH", f"/trips/{made}", {"title": "U"})
        self.assertEqual(self.ok("GET", f"/trips/{made}")["deposit_by"], DAY)
        self.ok("PATCH", f"/trips/{made}", {"deposit_by": None})
        self.assertIsNone(self.ok("GET", f"/trips/{made}")["deposit_by"])

    def test_bad_days_are_refused(self):
        for bad in ["", "10/04/2027", "20270410", "2027-02-30", "2027-04-10T00:00:00Z", " 2027-04-10", 5, [], True]:
            with self.subTest(bad=bad):
                self.assertTrue(self.refused(400, "PATCH", self.url, {"deposit_by": bad}))
                self.assertTrue(self.refused(400, "POST", "/trips",
                                             {"title": "T", "starts_at": START, "places": 4, "deposit_by": bad}))
        self.assertEqual(self.ok("GET", self.url)["deposit_by"], DAY)

    def test_mails_go_once_after_the_day_to_those_going_and_short(self):
        self.paid(self.bob, "4.00")
        self.at(ON_THE_DAY)
        self.assertEqual(self.mails("deposit_late"), [])
        self.at(OVER)
        self.assertEqual(self.mailed("deposit_late"), ["ann", "bob"])  # not cy, who only waits
        by_name = {m["to"]: m["body"] for m in self.mails("deposit_late")}
        self.assertIn("£10.00", by_name["ann@example.org"])
        self.assertIn("£6.00", by_name["bob@example.org"])
        self.assertIn("Saturday 10 April 2027", by_name["ann@example.org"])
        contacts = self.mails("deposit_late_contacts")
        self.assertEqual(len(contacts), 2)
        self.assertEqual({m["to"] for m in contacts}, {"boss@example.org"})
        self.assertIn("Ann Lee", contacts[0]["body"])
        self.assertIn("£10.00", contacts[0]["body"])
        self.assertIn("Bob Ray", contacts[1]["body"])
        self.at("2027-04-20T00:00:00Z")
        self.open()
        self.at("2027-04-25T00:00:00Z")
        self.assertEqual(len(self.mails("deposit_late")), 2)
        self.assertEqual(len(self.mails("deposit_late_contacts")), 2)

    def test_full_deposit_gets_nothing_and_guest_doubles_the_due(self):
        self.leave(self.walk, self.cy)
        self.ok("PATCH", self.url, {"places": 3})
        self.paid(self.ann)
        self.ok("POST", f"{self.url}/signup", {"guest_name": "Gus"}, who=self.bob)
        self.paid(self.bob, "10.00")
        self.at(OVER)
        self.assertEqual(self.mailed("deposit_late"), ["bob"])
        self.assertIn("£10.00", self.mails("deposit_late")[0]["body"])

    def test_once_even_if_the_deposit_goes_up(self):
        self.paid(self.ann, "5.00")
        self.at(OVER)
        self.ok("PATCH", self.url, {"deposit": "20.00"})
        self.at("2027-04-12T00:00:00Z")
        self.assertEqual(self.mailed("deposit_late"), ["ann", "bob"])

    def test_a_new_day_starts_afresh(self):
        self.paid(self.ann)
        self.at(OVER)
        self.assertEqual(self.mailed("deposit_late"), ["bob"])
        self.ok("PATCH", self.url, {"title": "Same day", "deposit_by": DAY})  # the same day: nothing new
        self.at("2027-04-12T00:00:00Z")
        self.assertEqual(self.mailed("deposit_late"), ["bob"])
        self.ok("PATCH", self.url, {"deposit_by": "2027-04-14"})
        self.at("2027-04-14T22:00:00Z")
        self.assertEqual(self.mailed("deposit_late"), ["bob"])
        self.at("2027-04-14T23:30:00Z")
        self.assertEqual(self.mailed("deposit_late"), ["bob", "bob"])
        self.assertEqual(len(self.mails("deposit_late_contacts")), 2)

    def test_a_place_after_the_day_is_mailed_at_once_unless_paid(self):
        self.at(OVER)
        self.assertEqual(self.mailed("deposit_late"), ["ann", "bob"])
        self.paid(self.cy)  # waiting, deposit in full
        self.leave(self.walk, self.ann)  # cy moves up
        self.assertEqual(self.standing(self.walk, self.cy)["status"], "going")
        self.assertEqual(self.mailed("deposit_late"), ["ann", "bob"])
        self.leave(self.walk, self.bob)
        dee = self.member("Dee Fox")
        self.join(self.walk, dee)  # takes bob's place
        self.assertEqual(self.mailed("deposit_late"), ["ann", "bob", "dee"])
        self.assertEqual(self.mailed("deposit_late_contacts"), ["boss"] * 3)

    def test_someone_who_left_and_came_back_is_not_written_twice(self):
        self.at(OVER)
        self.leave(self.walk, self.ann)
        self.join(self.walk, self.ann)  # cy took the place; ann waits
        self.leave(self.walk, self.cy)
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "going")
        self.assertEqual(self.mailed("deposit_late"), ["ann", "bob", "cy"])

    def test_no_deposit_no_day_nothing(self):
        self.ok("PATCH", self.url, {"deposit": None})
        self.at(OVER)
        self.assertEqual(self.mails("deposit_late"), [])
        self.ok("PATCH", self.url, {"deposit": "10.00", "deposit_by": None})
        self.at("2027-04-20T00:00:00Z")
        self.assertEqual(self.mails("deposit_late"), [])

    def test_the_day_is_over_in_the_members_own_zone(self):
        self.ok("PATCH", "/me", {"timezone": "Pacific/Auckland"}, who=self.bob)
        self.at("2027-04-10T11:30:00Z")   # 23:30 on the 10th in Auckland (NZST), 12:30 in London
        self.assertEqual(self.mails("deposit_late"), [])
        self.at("2027-04-10T12:30:00Z")   # 00:30 on the 11th in Auckland
        self.assertEqual(self.mailed("deposit_late"), ["bob"])

    def test_cancelled_waits_until_restored(self):
        self.ok("POST", f"{self.url}/cancel", {})
        self.at(OVER)
        self.assertEqual(self.mails("deposit_late"), [])
        self.ok("POST", f"{self.url}/restore", {})
        self.assertEqual(self.mailed("deposit_late"), ["ann", "bob"])

    def test_started_trip_sends_nothing(self):
        self.at(AFTER)
        self.assertEqual(self.mails("deposit_late"), [])

    def test_late_in_deposits_listing(self):
        self.paid(self.ann)
        self.paid(self.cy)
        late = lambda reply: {d["member_id"]: d["late"] for d in reply["deposits"]}
        self.assertEqual(late(self.ok("GET", f"{self.url}/deposits")),
                         {self.ann: False, self.bob: False, self.cy: False})
        self.at(OVER)
        self.assertEqual(late(self.ok("GET", f"{self.url}/deposits")),
                         {self.ann: False, self.bob: True, self.cy: False})  # cy waits, so not late
        mine = self.ok("GET", f"{self.url}/deposits", who=self.bob)
        self.assertEqual((mine["late"], mine["deposit_by"]), (True, DAY))
        mine = self.ok("GET", f"{self.url}/deposits", who=self.ann)
        self.assertEqual((mine["late"], mine["deposit_by"]), (False, DAY))
        self.paid(self.bob)
        self.assertFalse(self.ok("GET", f"{self.url}/deposits", who=self.bob)["late"])

    def test_missing_in_my_trips(self):
        self.paid(self.ann, "4.00")
        self.paid(self.bob)
        missing = lambda member: self.ok("GET", "/me/trips", who=member)["trips"][0]["deposit_missing_pence"]
        self.assertEqual((missing(self.ann), missing(self.bob), missing(self.cy)), (600, 0, 0))
        self.paid(self.ann, "12.00")
        self.assertEqual(missing(self.ann), 0)
        self.ok("PATCH", self.url, {"deposit": None})
        self.assertEqual(missing(self.bob), 0)

    def test_export_carries_the_day_and_who_was_told(self):
        self.at(OVER)
        data = self.ok("GET", "/export")
        trip = data["trips"][0]
        self.assertEqual((trip["deposit_by"], sorted(trip["deposit_told"])), (DAY, [self.ann, self.bob]))
        data.pop("exported_at")
        source = self.data / "export.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-20T00:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertEqual(self.ok("GET", self.url)["deposit_by"], DAY)
        self.office.tick()
        self.assertEqual(self.mails("deposit_late"), [])

    def test_an_old_export_still_loads(self):
        data = self.ok("GET", "/export")
        data.pop("exported_at")
        for trip in data["trips"]:
            del trip["deposit_by"], trip["deposit_told"]
        source = self.data / "export.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-20T00:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertIsNone(self.ok("GET", self.url)["deposit_by"])
        self.office.tick()
        self.assertEqual(self.mails("deposit_late"), [])


if __name__ == "__main__":
    unittest.main()
