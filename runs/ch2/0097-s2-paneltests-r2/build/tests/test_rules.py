"""Rules from CONTRACT.md and ANSWERS.md that the worked examples don't reach."""
import json
import os
import shutil
import tempfile
import time
import unittest

from club import config, wording
from tests.support import ClubTest, london


class Rules(ClubTest):
    def test_reminder_goes_out_without_any_request(self):
        trip = self.trip()
        ann = self.add("Ann Ames")
        self.join(ann, trip)
        self.mark()
        self.set_time(london(6, 10, 9), settle=False)
        time.sleep(1.5)
        self.one(ann, "reminder")

    def test_members_see_short_names_and_never_phone_numbers(self):
        trip = self.trip(places=3)
        ann, mary = self.add("Ann Ames"), self.add("Mary O'Brien")
        tom = self.add("Tom Tell")
        self.join(mary, trip, "Gus Guest")
        self.join(ann, trip)
        self.assertEqual(["Mary O. + guest"], self.view(trip, ann)["going"])
        for person in (ann, tom):
            self.assertNotIn("07700", json.dumps(self.view(trip, person)))
        self.assertNotIn("going", self.view(trip, tom))
        self.assertEqual(3, self.view(trip, tom)["places_taken"])

    def test_who_may_do_what(self):
        trip = self.trip()
        ann, tom = self.add("Ann Ames"), self.add("Tom Tell")
        self.refused(ann, "POST", "/members", {"email": "x@club.test", "name": "X"})
        self.refused(ann, "POST", f"/trips/{trip}/signup", {"member_id": tom.id})
        self.refused(ann, "GET", "/log")
        self.refused(self.org, "DELETE", f"/members/{self.org.id}")
        self.refused(self.org, "PATCH", f"/members/{self.org.id}", {"organiser": False})
        self.refused(self.org, "POST", "/members",
                     {"email": " ANN.ames @club.test", "name": "Other"})
        self.assertEqual(401, self.server.request("GET", "/trips")[0])

    def test_started_and_cancelled_trips_do_not_change(self):
        first = self.trip(starts=london(5, 2, 9))
        second = self.trip()
        ann = self.add("Ann Ames")
        self.join(ann, first)
        self.join(ann, second)
        self.mark()
        self.ok(self.org, "POST", f"/trips/{second}/cancel", {"reason": "Flooding"})
        self.assertIn("Flooding", self.one(ann, "cancelled")["body"])
        self.refused(ann, "POST", f"/trips/{second}/dropout", {})
        self.set_time(london(5, 2, 9))
        error = self.refused(ann, "POST", f"/trips/{first}/dropout", {})
        self.assertIn("started", error)
        self.assertEqual([ann.id], self.going(first))
        self.assertEqual([True], [t["cancelled"] for t in self.ok(ann, "GET", "/trips")["trips"]])

    def test_bad_input_is_refused(self):
        for body in ({"title": "", "starts_at": london(6, 1), "places": 1},
                     {"title": "A", "starts_at": "soon", "places": 1},
                     {"title": "A", "starts_at": london(4, 1), "places": 1},
                     {"title": "A", "starts_at": london(6, 1), "places": 0},
                     {"title": "A", "starts_at": london(6, 1), "places": True}):
            self.refused(self.org, "POST", "/trips", body)
        self.assertEqual(400, self.server.request("POST", "/login", ["not", "an object"])[0])

    def test_history_says_who_did_what(self):
        trip = self.trip()
        ann, tom = self.add("Ann Ames"), self.add("Tom Tell")
        self.put(ann, trip)
        self.join(tom, trip)
        self.leave(ann, trip)
        entries = [(e["action"], e["actor_id"], e["member_id"])
                   for e in self.ok(self.org, "GET", "/log")["log"] if e["trip_id"] == trip]
        self.assertEqual([("trip_created", self.org.id, None),
                          ("sign_up", self.org.id, ann.id),
                          ("sign_up", tom.id, tom.id),
                          ("drop_out", ann.id, ann.id),
                          ("moved_up", None, tom.id)], entries)

    def test_logging_out_everywhere(self):
        ann = self.add("Ann Ames")
        session = ann.session
        self.ok(self.org, "POST", f"/members/{ann.id}/logout")
        self.assertEqual(401, self.server.request("GET", "/trips", session=session)[0])


class Settings(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder)

    def test_invalid_settings_are_refused_with_the_reason(self):
        for given, reason in (({"claim_hours": "24"}, "claim_hours"),
                              ({"timezone": "Mars/Base"}, "time zone"),
                              ({"remider_days": 2}, "unknown setting")):
            with open(os.path.join(self.folder, "config.json"), "w") as f:
                json.dump(given, f)
            with self.assertRaisesRegex(config.ConfigError, reason):
                config.load(self.folder)

    def test_a_broken_template_falls_back_to_the_original(self):
        with open(os.path.join(self.folder, "login.txt"), "w") as f:
            f.write("Subject: Hi\nI deleted the link by mistake\n")
        values = {"name": "Ann", "link": "LINK", "days": 7, "reply_to": "a@b"}
        with self.assertLogs(level="ERROR"):
            _, _, body = wording.Templates(self.folder).render("login", values)
        self.assertIn("LINK", body)

    def test_editable_wording_is_complete(self):
        self.assertEqual(sorted(os.listdir(wording.ORIGINALS)),
                         sorted(os.listdir(wording.EDITABLE)))
