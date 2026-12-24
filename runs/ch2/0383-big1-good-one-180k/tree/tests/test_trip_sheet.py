"""The trip sheet mailed to the contacts the evening before."""

import json

from club.settings import StartupProblem
from support import ClubTest

# The trip is at 2027-05-01 08:00Z, 09:00 in London (BST): the sheet is due 2027-04-30 at 18:00 BST = 17:00Z.
DUE = "2027-04-30T17:00:00Z"
JUST_BEFORE = "2027-04-30T16:59:00Z"


class TripSheetTest(ClubTest):
    config = {"trip_sheet_hour": 18}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"
        self.ok("PATCH", self.url, {"meeting_point": "Station car park"})
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bob)
        self.ok("PUT", "/diet", {"diet": "vegan", "allergies": ["Nuts"]}, who=self.bob)
        self.ok("POST", f"{self.url}/signup", {"guest_diet": "vegetarian", "guest_allergies": ["eggs"]}, who=self.ann)
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "Oak", "beds": 3}]})

    def test_sent_once_to_contacts_at_the_hour(self):
        self.at(JUST_BEFORE)
        self.assertEqual(self.mails("trip_sheet"), [])
        self.at(DUE)
        sheets = self.mails("trip_sheet")
        self.assertEqual([m["to"] for m in sheets], ["boss@example.org"])
        self.at("2027-04-30T20:00:00Z")
        self.assertEqual(len(self.mails("trip_sheet")), 1)

    def test_body(self):
        self.at(DUE)
        body = self.mails("trip_sheet")[0]["body"]
        self.assertIn("Peak walk", body)
        self.assertIn("Saturday 1 May 2027 at 09:00", body)
        self.assertIn("Station car park", body)
        self.assertIn("Ann Lee + Gus", body)
        self.assertIn("Bob Ray", body)
        lines = body.splitlines()
        self.assertLess(lines.index(next(l for l in lines if l.startswith("Ann Lee"))),
                        lines.index(next(l for l in lines if l.startswith("Bob Ray"))))
        self.assertIn("Diets: none 1, vegan 1, vegetarian 1", body)
        self.assertIn("Allergies: eggs, nuts", body)
        self.assertEqual(sum("no room" in l for l in lines), 0)       # Oak holds all three

    def test_no_room_line(self):
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "Oak", "beds": 3}]})
        self.join(self.walk, self.cat)
        self.at(DUE)
        lines = self.mails("trip_sheet")[0]["body"].splitlines()
        self.assertTrue(any(l.startswith("Cat Fox") and "no room" in l for l in lines))
        self.assertTrue(any(l.startswith("Ann Lee + Gus") and "Oak" in l for l in lines))

    def test_allergies_none(self):
        self.ok("PUT", "/diet", {"allergies": []}, who=self.bob)
        self.ok("POST", f"{self.url}/signup", {"guest_allergies": []}, who=self.ann)
        text = self.ok("GET", f"{self.url}/sheet")["text"]
        self.assertIn("Allergies: none", text)

    def test_endpoint_matches_the_mail(self):
        self.refused(403, "GET", f"{self.url}/sheet", who=self.ann)
        self.refused(404, "GET", "/trips/99/sheet")
        text = self.ok("GET", f"{self.url}/sheet")["text"]
        self.at(DUE)
        self.assertEqual(text.strip(), self.mails("trip_sheet")[0]["body"].strip())

    def test_not_for_a_cancelled_trip(self):
        self.ok("POST", f"{self.url}/cancel")
        self.at(DUE)
        self.assertEqual(self.mails("trip_sheet"), [])

    def test_not_for_a_trip_made_or_moved_after_its_sheet_time(self):
        self.at("2027-04-30T18:00:00Z")
        late = self.trip(starts_at="2027-05-01T08:00:00Z", title="Late")
        moved = self.trip(starts_at="2027-05-20T08:00:00Z", title="Moved")
        self.ok("PATCH", f"/trips/{moved}", {"starts_at": "2027-05-01T09:00:00Z"})
        self.at("2027-04-30T22:00:00Z")
        titles = {self.ok("GET", f"/trips/{t}")["title"] for t in (late, moved)}
        sent = [m["subject"] for m in self.mails("trip_sheet")]
        self.assertEqual(titles, {"Late", "Moved"})
        self.assertEqual(len(sent), 1)
        self.assertIn("Peak walk", sent[0])

    def test_moving_a_trip_earlier_than_its_sheet_time_still_sends(self):
        self.ok("PATCH", self.url, {"starts_at": "2027-05-03T08:00:00Z"})
        self.at(DUE)
        self.assertEqual(self.mails("trip_sheet"), [])
        self.at("2027-05-02T17:00:00Z")
        self.assertEqual(len(self.mails("trip_sheet")), 1)


class TripSheetOffTest(ClubTest):
    def test_off_by_default(self):
        walk = self.trip()
        self.at("2027-04-30T23:00:00Z")
        self.assertEqual(self.mails("trip_sheet"), [])
        self.assertIn("Peak walk", self.ok("GET", f"/trips/{walk}/sheet")["text"])

    def test_bad_values_stop_the_server(self):
        for bad in [24, -1, "18", 18.5, True, [18]]:
            with self.subTest(bad=bad):
                (self.data / "config.json").write_text(json.dumps({"trip_sheet_hour": bad}))
                with self.assertRaises(StartupProblem) as caught:
                    self.open()
                self.assertNotIn("\n", str(caught.exception))
        (self.data / "config.json").write_text(json.dumps({"trip_sheet_hour": 0}))
        self.open()
