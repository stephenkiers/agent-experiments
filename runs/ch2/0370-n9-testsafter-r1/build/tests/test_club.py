import os
import unittest

from support import CHIEF, LATE, TRIP_STARTS, ServerTest


class Reminders(ServerTest):
    def test_sent_two_days_before_at_nine_club_time_and_only_once(self):
        ann = self.member("Ann Ash")
        trip = self.trip()
        self.signup(trip, ann)
        self.clock("2027-05-08T07:59:00Z")  # 08:59 in London
        self.assertEqual(self.status(trip, ann), "going")
        self.assertEqual(self.mail("reminder"), [])
        self.clock("2027-05-08T08:00:00Z")  # no request needed
        message = self.wait_for_mail("reminder", ann[2])[0]
        self.assertIn("Monday 10 May 2027 at 09:00", message["body"])
        self.assertEqual(message["reply_to"], [CHIEF])
        self.stop()
        self.start()
        self.drop(trip, ann)
        self.signup(trip, ann)
        self.assertEqual(len(self.mail("reminder")), 1)

    def test_late_signup_reminded_at_once_and_again_if_the_date_moves(self):
        ann = self.member("Ann Ash")
        trip = self.trip()
        self.clock(LATE)
        self.signup(trip, ann)
        self.assertEqual(len(self.mail("reminder", ann[2])), 1)
        self.ok("PATCH", f"/trips/{trip}", self.chief, {"starts_at": "2027-05-10T10:00:00Z"})
        self.assertEqual(len(self.mail("trip_changed", ann[2])), 1)
        self.assertEqual(len(self.mail("reminder", ann[2])), 2)

    def test_none_for_a_cancelled_trip(self):
        ann = self.member("Ann Ash")
        trip = self.trip()
        self.signup(trip, ann)
        self.ok("POST", f"/trips/{trip}/cancel", self.chief, {"reason": "Storm"})
        self.assertIn("Storm", self.mail("trip_cancelled", ann[2])[0]["body"])
        self.clock(LATE)
        self.assertTrue(self.ok("GET", "/trips", ann[1])["trips"][0]["cancelled"])
        self.assertEqual(self.mail("reminder"), [])


class Privacy(ServerTest):
    def test_members_see_short_names_and_no_phones(self):
        ann = self.member("Ann Ash")
        bob = self.member("Mary Jane Oak")
        cat = self.member("Cat Cole")
        trip = self.trip(places=3)
        self.signup(trip, ann)
        self.signup(trip, bob, guest="Gus")
        seen = self.view(trip, ann)
        self.assertEqual(seen["going"], [{"name": "Mary O. + guest"}])
        self.assertNotIn("waiting_count", seen)
        outsider = self.view(trip, cat)
        self.assertNotIn("going", outsider)
        self.assertNotIn("waiting", outsider)
        self.assertEqual(outsider["places_taken"], 3)
        self.assertEqual(self.view(trip, (0, self.chief))["going"][1]["phone"], "07700 900000")

    def test_login_reply_is_the_same_for_strangers_and_links_are_limited(self):
        for _ in range(5):
            self.assertEqual(self.call("POST", "/login/request",
                                       body={"email": "nobody@example.org"}), (200, {}))
            self.assertEqual(self.call("POST", "/login/request",
                                       body={"email": " CHIEF@example.org "}), (200, {}))
        self.assertEqual(self.mail("login", "nobody@example.org"), [])
        self.assertEqual(len(self.mail("login", CHIEF)), 3)  # setUp's one included

    def test_link_works_twice_and_expires_after_seven_days(self):
        token = self.token(CHIEF)
        for _ in range(2):
            self.ok("POST", "/login", body={"token": token})
        self.clock("2027-05-08T12:00:00Z")
        self.assertEqual(self.call("POST", "/login", body={"token": token})[0], 401)

    def test_erasing_leaves_an_unnamed_entry(self):
        ann = self.member("Ann Ash")
        trip = self.trip()
        self.signup(trip, ann)
        self.clock("2027-05-11T00:00:00Z")
        self.ok("POST", f"/members/{ann[0]}/erase", self.chief)
        going = self.view(trip, (0, self.chief))["going"]
        self.assertEqual((going[0]["name"], going[0]["phone"]), ("Former member", ""))
        self.assertNotIn(ann[2], str(self.ok("GET", "/log", self.chief)))


class Organising(ServerTest):
    def test_refusals(self):
        ann = self.member("Ann Ash")
        self.assertEqual(self.call("POST", "/members", self.chief,
                                   {"email": "ANN@example.org", "name": "Other"})[0], 409)
        self.assertEqual(self.call("DELETE", "/members/1", self.chief)[0], 409)
        self.assertEqual(self.call("POST", "/trips", ann[1], {})[0], 403)
        self.assertEqual(self.call("GET", "/log", ann[1])[0], 403)
        for bad in ({"starts_at": "2020-01-01T00:00:00Z"}, {"places": 0}, {"title": " "}):
            body = {"title": "Walk", "starts_at": TRIP_STARTS, "places": 5, **bad}
            self.assertEqual(self.call("POST", "/trips", self.chief, body)[0], 400, bad)

    def test_acting_for_a_member_is_logged_and_emailed(self):
        ann = self.member("Ann Ash")
        trip = self.trip()
        self.ok("POST", f"/trips/{trip}/signup", self.chief, {"member_id": ann[0]})
        self.assertEqual(len(self.mail("signed_up", ann[2])), 1)
        entry = self.ok("GET", "/log", self.chief)["log"][-1]
        self.assertEqual((entry["by"], entry["member"], entry["action"], entry["trip_id"]),
                         (CHIEF, ann[2], "signup", trip))

    def test_a_mistake_in_the_settings_while_running_stops_nothing(self):
        with open(os.path.join(self.data, "config.json"), "w") as handle:
            handle.write("{ oops")
        self.member("Ann Ash")
        with open(os.path.join(self.data, "errors.log")) as handle:
            self.assertIn("config.json", handle.read())


if __name__ == "__main__":
    unittest.main()
