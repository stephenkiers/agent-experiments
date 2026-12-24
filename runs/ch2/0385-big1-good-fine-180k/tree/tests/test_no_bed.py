"""The no-bed alert: the trip's contacts are told once of anyone going who has no bed."""

import json

from support import ClubTest, BOSS, AFTER


class NoBedTest(ClubTest):
    config = {"no_bed_alert": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Poe")
        self.walk = self.trip()

    def rooms(self, *specs, trip=None):
        self.ok("PUT", f"/trips/{trip or self.walk}/rooms",
                {"rooms": [{"name": n, "beds": b, "accessible": False} for n, b in specs]})

    def alerts(self):
        return self.mails("no_bed")

    def test_default_off_and_bad_values_stop_the_start(self):
        for config in ({}, {"no_bed_alert": False}):
            (self.data / "config.json").write_text(json.dumps(config))
            self.open()
            self.assertFalse(self.office.settings.no_bed_alert)
        for bad in ("yes", 1, None, "true"):
            (self.data / "config.json").write_text(json.dumps({"no_bed_alert": bad}))
            with self.assertRaises(Exception) as caught:
                self.open()
            self.assertIn("no bed alert", str(caught.exception))

    def test_off_sends_nothing(self):
        (self.data / "config.json").write_text("{}")
        self.open()
        self.rooms(("Oak", 1))
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.assertEqual(self.alerts(), [])

    def test_contacts_told_once_naming_person_and_trip(self):
        self.rooms(("Oak", 1))
        self.join(self.walk, self.ann)
        self.assertEqual(self.alerts(), [])
        self.join(self.walk, self.bob)
        (mail,) = self.alerts()
        self.assertEqual(mail["to"], BOSS)
        self.assertIn("Bob Ray", mail["subject"] + mail["body"])
        self.assertIn("Peak walk", mail["subject"] + mail["body"])
        self.join(self.walk, self.cat)
        self.assertEqual(len(self.alerts()), 2)
        self.office.tick()
        self.call("GET", f"/trips/{self.walk}/cabins")
        self.assertEqual(len(self.alerts()), 2)

    def test_told_again_only_after_a_bed_was_had_and_lost(self):
        self.rooms(("Oak", 1))
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)      # no bed
        self.leave(self.walk, self.ann)     # bob gets Oak
        self.assertEqual(len(self.alerts()), 1)
        self.join(self.walk, self.ann)      # ann has no bed
        self.assertEqual(len(self.alerts()), 2)
        self.rooms(("Oak", 2))              # both placed
        self.rooms(("Oak", 1))              # one loses it again
        self.assertEqual(len(self.alerts()), 3)

    def test_no_rooms_cancelled_or_started_send_nothing(self):
        self.join(self.walk, self.ann)
        self.assertEqual(self.alerts(), [])
        self.rooms(("Oak", 1))
        self.join(self.walk, self.ann)
        other = self.trip(title="Other")
        self.rooms(("Oak", 1), trip=other)
        self.join(other, self.ann)
        self.ok("POST", f"/trips/{other}/cancel")
        self.join(self.walk, self.bob)
        self.assertEqual(len(self.alerts()), 1)
        self.at(AFTER)
        self.assertEqual(len(self.alerts()), 1)

    def test_held_rooms_wait_for_release(self):
        self.rooms(("Oak", 1))
        self.ok("POST", f"/trips/{self.walk}/cabins/hold")
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.assertEqual(self.alerts(), [])
        self.ok("POST", f"/trips/{self.walk}/cabins/release")
        self.assertEqual(len(self.alerts()), 1)

    def test_one_mail_each_to_contacts_still_organisers(self):
        second = self.member("Dee Organ", organiser=True)
        gone = self.member("Eve Organ", organiser=True)
        self.ok("PATCH", f"/trips/{self.walk}", {"contacts": [second, gone]})
        self.ok("DELETE", f"/members/{gone}")
        self.rooms(("Oak", 1))
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.assertEqual(self.mailed("no_bed"), ["dee"])

    def test_falls_back_to_club_contact_then_first_organiser(self):
        second = self.member("Dee Organ", organiser=True)
        self.ok("PATCH", f"/trips/{self.walk}", {"contacts": [second]})
        self.ok("DELETE", f"/members/{second}")
        self.rooms(("Oak", 1))
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.assertEqual([m["to"] for m in self.alerts()], [BOSS])
        (self.data / "config.json").write_text(json.dumps({"no_bed_alert": True, "club_contact": "club@example.org"}))
        self.open()
        self.join(self.walk, self.cat)
        self.assertEqual([m["to"] for m in self.alerts()][1:], ["club@example.org"])

    def test_meal_mails_to_contacts_skip_ex_organisers(self):
        from club.meal_watch import _tell
        from club.places import TripPlaces
        second = self.member("Dee Organ", organiser=True)
        gone = self.member("Eve Organ", organiser=True)
        self.ok("PATCH", f"/trips/{self.walk}", {"contacts": [second, gone]})
        self.ok("DELETE", f"/members/{gone}")
        record = self.office.record
        places = TripPlaces(record, self.office.settings, self.office.clock.now(), [])
        _tell(places, record.trips[self.walk], [second, self.ann], "meal_cook_gone",
              {"meal_name": "Dinner", "role": "cook"}, contacts=True)
        letters = self.office.post.write_letters(record, places.notices, places.now)
        self.assertEqual(sorted(m["to"] for m in letters), ["ann@example.org", "dee@example.org"])
