"""Rules from ANSWERS.md and CONTRACT.md that the worked examples do not reach."""
import json
import os
import unittest

from support import JO, ClubTest, Person


class Rules(ClubTest):
    def test_login_link_replies_are_the_same_and_limited(self):
        ann = self.add("Ann", "ann@example.org", login=False)
        replies = [self.ok("POST", "/login/request", {"email": address})
                   for address in ["ANN@example.org "] * 5 + ["stranger@example.org"]]
        self.assertEqual(len({json.dumps(r) for r in replies}), 1)
        self.assertEqual(len(self.mails(ann, "login")), 3)
        self.assertEqual(self.mails("stranger@example.org"), [])

    def test_a_second_free_place_completes_the_pair_holding_an_offer(self):
        trip = self.trip(3)
        going = self.fill(trip, 3)
        priya, tom = self.add("Priya"), self.add("Tom")
        self.signup(priya, trip, "Sam")
        self.signup(tom, trip, "Kim")
        self.now("2027-05-10T14:00:00Z")
        self.dropout(going[0], trip)
        self.now("2027-05-11T14:00:00Z")
        self.wait_mail(tom, "offer")  # Priya's has lapsed
        self.now("2027-05-12T08:00:00Z")
        self.dropout(going[1], trip)
        self.wait_mail(tom, "promoted")
        self.assertEqual(self.view(trip)["places_taken"], 3)
        self.assertEqual(self.ids(trip, "waiting"), [priya.id])

    def test_members_cannot_do_organisers_work(self):
        ann, bob = self.add("Ann"), self.add("Bob")
        trip = self.trip()
        for method, path, body in [
                ("POST", "/members", {}), ("GET", "/log", None), ("GET", "/mail/failures", None),
                ("POST", "/trips", {}), ("PATCH", "/trips/%s" % trip, {"places": 1}),
                ("POST", "/trips/%s/signup" % trip, {"member_id": bob.id})]:
            self.assertEqual(self.call(method, path, body, ann)[0], 403, path)
        self.assertEqual(self.call("GET", "/trips")[0], 401)

    def test_duplicate_address_and_last_organiser_are_refused(self):
        self.add("Ann", "ann@example.org", login=False)
        self.refused("POST", "/members", {"email": " Ann@Example.org", "name": "A"}, self.jo)
        self.refused("DELETE", "/members/%s" % self.jo.id, who=self.jo)
        self.refused("PATCH", "/members/%s" % self.jo.id, {"organiser": False}, self.jo)

    def test_phone_numbers_stay_with_organisers(self):
        trip = self.trip()
        ann, bob = self.add("Ann Smith"), self.add("Bob")
        self.signup(ann, trip, "Gus")
        self.assertNotIn("going", self.view(trip, bob))
        self.signup(bob, trip)
        seen = self.view(trip, bob)
        self.assertEqual(seen["going"], [{"name": "Ann S. + guest"}, {"name": "Bob"}])
        self.assertNotIn("07700", json.dumps(seen))

    def test_cancelled_trip_stays_listed_and_everyone_is_told(self):
        trip = self.trip(1)
        ann, bob = self.add("Ann"), self.add("Bob")
        self.signup(ann, trip)
        self.signup(bob, trip)
        self.ok("POST", "/trips/%s/cancel" % trip, {}, self.jo)
        for person in (ann, bob):
            self.wait_mail(person, "cancelled")
        listed = self.ok("GET", "/trips", who=ann)["trips"]
        self.assertTrue(listed[0]["cancelled"])
        self.refused("POST", "/trips/%s/dropout" % trip, {}, ann)

    def test_replies_go_to_contacts_or_else_the_club(self):
        trip = self.trip()
        ann = self.add("Ann")
        self.signup(ann, trip)
        self.assertEqual(self.mails(ann, "confirmed")[0]["reply_to"], [JO])
        other = self.add("Olive", "olive@example.org", organiser=True, login=False)
        self.patch(trip, contacts=[other.id])
        self.dropout(ann, trip)
        self.assertEqual(self.mails(ann, "dropped_out")[0]["reply_to"], ["olive@example.org"])

    def test_returning_member_keeps_their_old_record(self):
        ann = self.add("Ann", "ann@example.org")
        self.ok("DELETE", "/members/%s" % ann.id, who=self.jo)
        self.assertEqual(self.call("GET", "/trips", who=ann)[0], 401)
        again = self.ok("POST", "/members", {"email": ann.email, "name": "Ann B"}, self.jo)
        self.assertEqual(again["id"], ann.id)

    def test_signing_out_everywhere_ends_every_login(self):
        ann = self.add("Ann", "ann@example.org")
        phone = self.login(ann.email)
        self.ok("POST", "/logout", {}, phone)
        self.assertEqual(self.call("GET", "/trips", who=phone)[0], 401)
        self.ok("POST", "/logout/all", {}, ann)
        self.assertEqual(self.call("GET", "/trips", who=Person(0, "", ann.session))[0], 401)

    def test_nonsense_setting_stops_the_service_and_is_named(self):
        from club.app import App
        from club.config import ConfigError

        self.stop()
        with open(os.path.join(self.data, "config.json"), "w") as handle:
            json.dump({"reminder_hour": 25}, handle)
        with self.assertRaisesRegex(ConfigError, "reminder_hour"):
            App(self.data, {"ORGANISER_EMAIL": JO})


if __name__ == "__main__":
    unittest.main()
