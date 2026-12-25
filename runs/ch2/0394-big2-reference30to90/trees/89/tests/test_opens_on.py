"""`opens_on`, `signup_opens_at`, and asking to be told when sign-ups open (`/watch`)."""

import json
import unittest

from support import NOW, START, ClubTest

DAY = "2027-04-10"
DAY_START = "2027-04-09T23:00:00Z"   # midnight of 10 April in London (BST)
BEFORE = "2027-04-09T22:59:59Z"


class OpensOnTest(ClubTest):
    def hut(self, opens_on=DAY, **extra):
        return self.ok("POST", "/trips", {"title": "Hut", "starts_at": START, "places": 1,
                                          "opens_on": opens_on, **extra})["id"]

    def test_default_is_null_and_shown(self):
        ann = self.member("Ann Lee")
        trip = self.trip()
        for view in (self.ok("GET", f"/trips/{trip}", who=ann), self.ok("GET", "/trips", who=ann)["trips"][0]):
            self.assertIsNone(view["opens_on"])
            self.assertIsNone(view["signup_opens_at"])
            self.assertFalse(view["watching"])

    def test_bad_values_are_refused_on_create_and_change(self):
        trip = self.trip()
        for value in ["2027-02-30", "10 April", "2027-4-1", 20270410, True, "", " 2027-04-10"]:
            with self.subTest(value=value):
                self.refused(400, "POST", "/trips", {"title": "T", "starts_at": START, "places": 2,
                                                     "opens_on": value})
                self.refused(400, "PATCH", f"/trips/{trip}", {"opens_on": value})
        self.assertIsNone(self.ok("GET", f"/trips/{trip}")["opens_on"])

    def test_member_is_refused_before_the_day_and_may_after(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        trip = self.hut()
        view = self.ok("GET", f"/trips/{trip}", who=ann)
        self.assertEqual((view["opens_on"], view["signup_opens_at"]), (DAY, DAY_START))
        self.at(BEFORE)
        message = self.refused(409, "POST", f"/trips/{trip}/signup", {}, who=ann)
        self.assertIn("10 April 2027", message)
        self.at(DAY_START)
        self.assertEqual(self.join(trip, ann), {"status": "going"})
        self.assertEqual(self.join(trip, bob)["status"], "waiting")

    def test_a_full_trip_refuses_the_same_way(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        trip = self.hut()
        self.ok("POST", f"/trips/{trip}/signup", {"member_id": ann})
        self.assertIn("10 April", self.refused(409, "POST", f"/trips/{trip}/signup", {}, who=bob))

    def test_members_own_time_zone_decides(self):
        ann = self.member("Ann Lee")
        self.ok("PATCH", "/me", {"timezone": "America/New_York"}, who=ann)
        trip = self.hut()
        self.assertEqual(self.ok("GET", f"/trips/{trip}", who=ann)["signup_opens_at"], "2027-04-10T04:00:00Z")

    def test_organiser_for_themselves_needs_use_kept_but_not_for_others(self):
        ann = self.member("Ann Lee")
        trip = self.ok(
            "POST", "/trips", {"title": "Hut", "starts_at": START, "places": 3, "places_kept": 1,
                               "opens_on": DAY})["id"]
        self.refused(409, "POST", f"/trips/{trip}/signup", {}, who=1)
        self.assertEqual(self.ok("POST", f"/trips/{trip}/signup", {"use_kept": True}, who=1), {"status": "going"})
        self.assertEqual(self.ok("POST", f"/trips/{trip}/signup", {"member_id": ann}), {"status": "going"})

    def test_people_already_booked_may_change_their_booking(self):
        ann, bob, cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        trip = self.ok("POST", "/trips", {
            "title": "Hut", "starts_at": START, "places": 4, "opens_on": "2027-04-20"})["id"]
        self.ok("POST", f"/trips/{trip}/signup", {"member_id": ann})
        self.ok("POST", f"/trips/{trip}/signup", {"member_id": bob})
        self.assertEqual(self.ok("POST", f"/trips/{trip}/signup", {"guest_name": "Gus"}, who=ann),
                         {"status": "going"})
        self.assertEqual(self.ok("POST", f"/trips/{trip}/signup", {"bed": False}, who=bob), {"status": "going"})
        self.leave(trip, bob)
        self.refused(409, "POST", f"/trips/{trip}/signup", {}, who=bob)

    def test_waiting_member_moves_up_and_accepts(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        trip = self.hut(opens_on="2027-04-20")
        self.ok("POST", f"/trips/{trip}/signup", {"member_id": ann})
        self.ok("POST", f"/trips/{trip}/signup", {"member_id": bob})
        self.assertEqual(self.standing(trip, bob)["status"], "waiting")
        self.leave(trip, ann)
        self.assertEqual(self.standing(trip, bob), {"status": "going"})

    def test_closing_before_the_day_keeps_members_out(self):
        self.data.joinpath("config.json").write_text(json.dumps({"signup_closes_hours": 24 * 30}))
        self.open()
        ann = self.member("Ann Lee")
        trip = self.hut(opens_on="2027-04-20")
        self.at("2027-04-21T00:00:00Z")
        self.refused(409, "POST", f"/trips/{trip}/signup", {}, who=ann)

    def test_changing_the_day_sends_no_mail(self):
        ann = self.member("Ann Lee")
        trip = self.hut()
        before = len(self.mails())
        self.ok("PATCH", f"/trips/{trip}", {"opens_on": "2027-04-12"})
        self.ok("PATCH", f"/trips/{trip}", {"opens_on": None})
        self.assertEqual(len(self.mails()), before)
        self.assertIsNone(self.ok("GET", f"/trips/{trip}", who=ann)["opens_on"])

    def test_signup_opens_at_given_in_the_past_too(self):
        ann = self.member("Ann Lee")
        trip = self.hut()
        self.at("2027-04-15T00:00:00Z")
        self.assertEqual(self.ok("GET", f"/trips/{trip}", who=ann)["signup_opens_at"], DAY_START)


class WatchTest(ClubTest):
    def hut(self, opens_on=DAY):
        return self.ok("POST", "/trips", {"title": "Hut", "starts_at": START, "places": 5,
                                          "opens_on": opens_on})["id"]

    def watch(self, trip, who, body=None):
        return self.ok("POST", f"/trips/{trip}/watch", {} if body is None else body, who=who)

    def test_ask_twice_and_take_back(self):
        ann = self.member("Ann Lee")
        trip = self.hut()
        self.watch(trip, ann)
        self.watch(trip, ann)
        self.assertTrue(self.ok("GET", f"/trips/{trip}", who=ann)["watching"])
        self.assertTrue(self.ok("GET", "/trips", who=ann)["trips"][0]["watching"])
        self.watch(trip, ann, {"watch": False})
        self.watch(trip, ann, {"watch": False})
        self.assertFalse(self.ok("GET", f"/trips/{trip}", who=ann)["watching"])

    def test_refusals(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        trip = self.hut()
        for value in [None, "yes", 1, 0, [], "false"]:
            self.refused(400, "POST", f"/trips/{trip}/watch", {"watch": value}, who=ann)
        self.refused(404, "POST", "/trips/99/watch", {}, who=ann)
        self.refused(404, "POST", "/trips/99/watch", {"watch": False}, who=ann)
        self.ok("POST", f"/trips/{trip}/signup", {"member_id": bob})
        self.refused(409, "POST", f"/trips/{trip}/watch", {}, who=bob)
        plain = self.trip()
        self.refused(409, "POST", f"/trips/{plain}/watch", {}, who=ann)
        self.ok("POST", f"/trips/{trip}/cancel")
        self.refused(409, "POST", f"/trips/{trip}/watch", {}, who=ann)
        self.assertEqual(self.watch(trip, ann, {"watch": False}), {"watching": False})
        self.ok("POST", f"/trips/{trip}/restore")
        self.at("2027-04-10T00:00:00Z")
        self.refused(409, "POST", f"/trips/{trip}/watch", {}, who=ann)

    def test_started_trip_refuses_watching_but_not_taking_back(self):
        ann = self.member("Ann Lee")
        trip = self.hut("2027-04-20")
        self.watch(trip, ann)
        self.at("2027-05-02T00:00:00Z")
        self.refused(409, "POST", f"/trips/{trip}/watch", {}, who=ann)
        self.watch(trip, ann, {"watch": False})

    def test_told_once_when_it_opens(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        trip = self.hut()
        self.watch(trip, ann)
        self.at(BEFORE)
        self.assertEqual(self.mailed("signups_open"), [])
        self.at(DAY_START)
        self.assertEqual(self.mailed("signups_open"), ["ann"])
        self.assertIn("Hut", self.mails("signups_open")[0]["body"])
        self.at("2027-04-11T00:00:00Z")
        self.assertEqual(self.mailed("signups_open"), ["ann"])
        self.assertFalse(self.ok("GET", f"/trips/{trip}", who=ann)["watching"])

    def test_taken_back_is_not_told(self):
        ann = self.member("Ann Lee")
        trip = self.hut()
        self.watch(trip, ann)
        self.watch(trip, ann, {"watch": False})
        self.at(DAY_START)
        self.assertEqual(self.mailed("signups_open"), [])

    def test_booked_by_then_is_not_told_and_request_is_over(self):
        ann = self.member("Ann Lee")
        trip = self.hut()
        self.watch(trip, ann)
        self.ok("POST", f"/trips/{trip}/signup", {"member_id": ann})
        self.leave(trip, ann)
        self.at(DAY_START)
        self.assertEqual(self.mailed("signups_open"), [])
        self.assertFalse(self.ok("GET", f"/trips/{trip}", who=ann)["watching"])

    def test_changed_day_counts_and_cleared_or_past_tells_at_once(self):
        ann, bob, cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        trip = self.hut()
        for who in (ann, bob, cat):
            self.watch(trip, who)
        self.ok("PATCH", f"/trips/{trip}", {"opens_on": "2027-04-20"})
        self.at(DAY_START)
        self.assertEqual(self.mailed("signups_open"), [])
        self.ok("PATCH", f"/trips/{trip}", {"opens_on": "2027-04-01"})
        self.assertEqual(sorted(self.mailed("signups_open")), ["ann", "bob", "cat"])
        other = self.hut("2027-04-20")
        self.watch(other, ann)
        self.ok("PATCH", f"/trips/{other}", {"opens_on": None})
        self.assertEqual(self.mailed("signups_open").count("ann"), 2)

    def test_cancelled_tells_nobody_until_restored(self):
        ann = self.member("Ann Lee")
        trip = self.hut()
        self.watch(trip, ann)
        self.ok("POST", f"/trips/{trip}/cancel")
        self.at("2027-04-12T00:00:00Z")
        self.assertEqual(self.mailed("signups_open"), [])
        self.ok("POST", f"/trips/{trip}/restore")
        self.assertEqual(self.mailed("signups_open"), ["ann"])

    def test_started_trip_tells_nobody(self):
        ann = self.member("Ann Lee")
        trip = self.hut("2027-05-01")
        self.watch(trip, ann)
        self.at("2027-05-03T00:00:00Z")
        self.assertEqual(self.mailed("signups_open"), [])


class OpensOnExportTest(ClubTest):
    def load(self, data):
        source = self.data / "export.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(source))

    def test_day_and_requests_are_exported_and_older_exports_load(self):
        ann = self.member("Ann Lee")
        trip = self.ok("POST", "/trips", {"title": "Hut", "starts_at": START, "places": 2,
                                          "opens_on": DAY})["id"]
        self.ok("POST", f"/trips/{trip}/watch", {}, who=ann)
        data = self.ok("GET", "/export")
        exported = data["trips"][0]
        self.assertEqual((exported["opens_on"], exported["watchers"]), (DAY, [ann]))
        self.load(data)
        view = self.ok("GET", f"/trips/{trip}", who=ann)
        self.assertEqual((view["opens_on"], view["watching"]), (DAY, True))
        del exported["opens_on"], exported["watchers"]
        self.load(data)
        view = self.ok("GET", f"/trips/{trip}", who=ann)
        self.assertEqual((view["opens_on"], view["watching"]), (None, False))
        self.assertEqual(self.join(trip, ann), {"status": "going"})


if __name__ == "__main__":
    unittest.main()
