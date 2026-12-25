"""Emergency contacts: who to ring if something goes wrong."""

import json
import unittest

from support import AFTER, BOSS, ClubTest

CONTACT = {"name": "Sam Hughes", "phone": "07700 900123"}


class EmergencyTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Day")
        self.walk = self.trip()

    def test_set_replace_and_clear_my_own(self):
        self.assertIsNone(self.ok("GET", "/me", who=self.ann)["emergency"])
        self.ok("PUT", "/me/emergency", {"name": "  Sam Hughes ", "phone": " 07700 900123"}, who=self.ann)
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["emergency"], CONTACT)
        self.ok("PUT", "/me/emergency", {"name": "Kim", "phone": "1"}, who=self.ann)
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["emergency"], {"name": "Kim", "phone": "1"})
        self.ok("DELETE", "/me/emergency", who=self.ann)
        self.ok("DELETE", "/me/emergency", who=self.ann)  # none left: still 200
        self.assertIsNone(self.ok("GET", "/me", who=self.ann)["emergency"])

    def test_refused_values(self):
        bad = [{}, {"name": "Sam"}, {"phone": "1"}, {"name": "  ", "phone": "1"}, {"name": "Sam", "phone": ""},
               {"name": "x" * 101, "phone": "1"}, {"name": "Sam", "phone": "9" * 101},
               {"name": 5, "phone": "1"}, {"name": "Sam", "phone": None}, {"name": ["a"], "phone": "1"}]
        for body in bad:
            with self.subTest(body=body):
                self.assertTrue(self.refused(400, "PUT", "/me/emergency", body, who=self.ann))
                self.refused(400, "PUT", f"/members/{self.ann}/emergency", body)
        self.ok("PUT", "/me/emergency", {"name": "x" * 100, "phone": " " + "9" * 100 + " "}, who=self.ann)
        self.assertIsNone(self.ok("GET", "/me", who=self.bob)["emergency"])

    def test_organiser_sets_for_another(self):
        self.ok("PUT", f"/members/{self.ann}/emergency", CONTACT)
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["emergency"], CONTACT)
        self.ok("DELETE", f"/members/{self.ann}/emergency")
        self.assertIsNone(self.ok("GET", "/me", who=self.ann)["emergency"])

    def test_members_cannot_touch_anothers(self):
        self.refused(403, "PUT", f"/members/{self.ann}/emergency", CONTACT, who=self.bob)
        self.refused(403, "DELETE", f"/members/{self.ann}/emergency", who=self.bob)
        self.refused(404, "PUT", "/members/99/emergency", CONTACT)
        self.refused(404, "DELETE", "/members/99/emergency")
        self.ok("DELETE", f"/members/{self.bob}")
        self.refused(404, "PUT", f"/members/{self.bob}/emergency", CONTACT)
        self.refused(404, "DELETE", f"/members/{self.bob}/emergency")

    def test_trip_list_for_organisers(self):
        self.join(self.walk, self.bob, guest="Gus")
        self.join(self.walk, self.ann)
        self.ok("PUT", f"/members/{self.ann}/emergency", CONTACT)
        people = self.ok("GET", f"/trips/{self.walk}/emergency")["people"]
        self.assertEqual(people, [
            {"member_id": self.bob, "name": "Bob Day", "guest_name": "Gus", "guests": ["Gus"],
             "emergency": None},
            {"member_id": self.ann, "name": "Ann Lee", "guest_name": None, "guests": [], "emergency": CONTACT}])
        self.refused(403, "GET", f"/trips/{self.walk}/emergency", who=self.ann)
        self.refused(404, "GET", "/trips/99/emergency")

    def test_leader_is_refused_and_started_or_cancelled_trips_answer(self):
        self.join(self.walk, self.ann)
        self.ok("PUT", f"/trips/{self.walk}/leader", {"member_id": self.ann})
        self.refused(403, "GET", f"/trips/{self.walk}/emergency", who=self.ann)
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.assertEqual(len(self.ok("GET", f"/trips/{self.walk}/emergency")["people"]), 1)
        self.ok("POST", f"/trips/{self.walk}/restore")
        self.at(AFTER)
        self.assertEqual(len(self.ok("GET", f"/trips/{self.walk}/emergency")["people"]), 1)

    def test_shown_nowhere_else(self):
        self.join(self.walk, self.ann)
        self.ok("PUT", f"/members/{self.ann}/emergency", {"name": "Zebedee Quux", "phone": "07700 900123"})
        for path in (f"/trips/{self.walk}", "/trips", "/me/trips", f"/trips/{self.walk}/sheet"):
            for who in (self.ann, self.bob, 1):
                status, reply = self.call("GET", path, who=who)
                self.assertNotIn("Zebedee", json.dumps(reply), path)
                self.assertNotIn("900123", json.dumps(reply), path)
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.assertNotIn("Zebedee", json.dumps(self.mails()))
        self.assertNotIn("900123", json.dumps(self.mails()))

    def test_number_typed_into_a_title_is_not_mailed(self):
        self.ok("PUT", f"/members/{self.ann}/emergency", {"name": "Sam", "phone": "07700 900123"})
        trip = self.trip(title="Walk 07700 900123")
        self.join(trip, self.bob)
        self.ok("POST", f"/trips/{trip}/cancel")
        self.assertTrue(self.mails())
        self.assertNotIn("900123", json.dumps(self.mails()))

    def test_export_and_import(self):
        self.ok("PUT", f"/members/{self.ann}/emergency", CONTACT)
        export = self.ok("GET", "/export")
        by_id = {m["id"]: m for m in export["members"]}
        self.assertEqual(by_id[self.ann]["emergency"], CONTACT)
        self.assertIsNone(by_id[self.bob]["emergency"])
        self.open()  # restart keeps it
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["emergency"], CONTACT)
        # a new club from the export keeps it; one from an old export has none
        for members, expected in ((export["members"], CONTACT),
                                  ([{k: v for k, v in m.items() if k != "emergency"} for m in export["members"]], None)):
            self.setUp()
            (self.data / "state.json").unlink()
            file = self.data / "export.json"
            file.write_text(json.dumps({**export, "members": members}))
            self.open(IMPORT_FILE=str(file))
            self.assertEqual(self.ok("GET", "/me", who=self.ann)["emergency"], expected)


class EmergencyRequiredTest(ClubTest):
    config = {"emergency_required": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Day")
        self.walk = self.trip(places=1)

    def signup(self, who, trip=None, body=None):
        return self.call("POST", f"/trips/{trip or self.walk}/signup", body or {}, who=who)

    def test_refused_without_a_contact_whether_place_or_waiting(self):
        self.assertEqual(self.signup(self.ann)[0], 409)
        self.ok("PUT", "/me/emergency", CONTACT, who=self.bob)
        self.assertEqual(self.signup(self.bob)[1]["status"], "going")
        status, reply = self.signup(self.ann)  # would wait
        self.assertEqual(status, 409)
        self.assertTrue(reply["message"])
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "none")
        self.ok("PUT", "/me/emergency", CONTACT, who=self.ann)
        self.assertEqual(self.signup(self.ann)[1]["status"], "waiting")

    def test_organiser_may_sign_up_someone_without(self):
        self.ok("POST", f"/trips/{self.walk}/signup", {"member_id": self.ann})
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "going")

    def test_existing_booking_changes_and_removal_still_work(self):
        trip = self.trip(places=3, title="Other")
        self.ok("PUT", "/me/emergency", CONTACT, who=self.ann)
        self.signup(self.ann, trip)
        self.ok("DELETE", "/me/emergency", who=self.ann)
        self.assertEqual(self.signup(self.ann, trip, {"guest_name": "Gus"})[0], 200)  # a guest is a change
        self.assertEqual(self.standing(trip, self.ann)["status"], "going")  # booking kept
        self.ok("POST", f"/trips/{trip}/dropout", {}, who=self.ann)
        self.assertEqual(self.signup(self.ann, trip)[0], 409)  # a new sign-up needs a contact again

    def test_accepting_an_offer_without_a_contact(self):
        self.ok("PUT", "/me/emergency", CONTACT, who=self.ann)
        self.ok("PUT", "/me/emergency", CONTACT, who=self.bob)
        self.signup(self.ann)
        self.signup(self.bob)
        self.ok("DELETE", "/me/emergency", who=self.bob)
        self.at("2027-04-30T09:00:00Z")  # last hours: places are offered
        self.leave(self.walk, self.ann)
        self.assertEqual(self.standing(self.walk, self.bob)["status"], "offered")
        self.assertEqual(self.ok("POST", f"/trips/{self.walk}/accept", {}, who=self.bob)["status"], "going")


class EmergencySettingTest(ClubTest):
    def test_default_changes_nothing(self):
        ann = self.member("Ann Lee")
        self.assertEqual(self.join(self.trip(), ann)["status"], "going")

    def test_false_is_fine_and_other_values_stop_the_server(self):
        from club.settings import StartupProblem
        (self.data / "config.json").write_text(json.dumps({"emergency_required": False}))
        self.open()
        for bad in ("true", 1, 0, None, []):
            (self.data / "config.json").write_text(json.dumps({"emergency_required": bad}))
            with self.subTest(bad=bad):
                with self.assertRaises(StartupProblem) as caught:
                    self.open()
                self.assertEqual(len(str(caught.exception).splitlines()), 1)


if __name__ == "__main__":
    unittest.main()
