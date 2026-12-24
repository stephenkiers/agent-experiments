"""The trip sheet mailed to the contacts the evening before, and GET /trips/{id}/sheet."""

import json

from support import START, ClubTest

# START is Saturday 1 May 2027 09:00 London (BST); the sheet is due Friday 30 April at the set hour.
EVE_9 = "2027-04-30T08:00:00Z"      # 09:00 London on the day before
BEFORE_9 = "2027-04-30T07:59:00Z"


class SheetTest(ClubTest):
    config = {"trip_sheet_hour": 9}

    def setUp(self):
        super().setUp()
        self.trip_id = self.trip(title="Peak walk")
        self.ok("PATCH", f"/trips/{self.trip_id}", {"meeting_point": "Car park"})
        self.ann, self.bob = self.members("Ann Lee", "Bob Day")
        self.join(self.trip_id, self.ann, guest="Cy")
        self.join(self.trip_id, self.bob)

    def test_sent_once_at_the_hour_to_contacts(self):
        self.at(BEFORE_9)
        self.assertEqual(self.mails("trip_sheet"), [])
        self.at(EVE_9)
        self.at("2027-04-30T20:00:00Z")
        sent = self.mails("trip_sheet")
        self.assertEqual([m["to"] for m in sent], ["boss@example.org"])
        self.assertEqual(sent[0]["body"], self.ok("GET", f"/trips/{self.trip_id}/sheet")["text"])

    def test_body(self):
        text = self.ok("GET", f"/trips/{self.trip_id}/sheet")["text"]
        lines = text.splitlines()
        self.assertEqual(lines[:3], ["Peak walk", "Time: Saturday 1 May 2027 at 09:00", "Meeting point: Car park"])
        self.assertIn("Ann Lee + Cy: no room", lines)
        self.assertLess(lines.index("Ann Lee + Cy: no room"), lines.index("Bob Day: no room"))
        self.assertIn("Diets: none 3", lines)
        self.assertIn("Allergies: none", lines)

    def test_rooms_diets_and_allergies(self):
        self.ok("PUT", f"/trips/{self.trip_id}/rooms", {"rooms": [{"name": "Loft", "beds": 1}]})
        self.ok("PUT", "/diet", {"diet": "vegan", "allergies": ["Nuts", "Soy"]}, who=self.bob)
        self.ok("POST", f"/trips/{self.trip_id}/signup",
                {"guest_name": "Cy", "guest_diet": "vegetarian", "guest_allergies": ["soy", "Eggs"]}, who=self.ann)
        lines = self.ok("GET", f"/trips/{self.trip_id}/sheet")["text"].splitlines()
        rooms = [line for line in lines if line.startswith(("Ann", "Bob"))]
        self.assertEqual(sorted(r.split(": ")[1] for r in rooms), ["Loft", "no room"])
        self.assertIn("Diets: none 1, vegan 1, vegetarian 1", lines)
        self.assertIn("Allergies: eggs, nuts, soy", lines)

    def test_members_get_403(self):
        self.refused(403, "GET", f"/trips/{self.trip_id}/sheet", who=self.ann)
        self.refused(404, "GET", "/trips/99/sheet")

    def test_cancelled_trip_gets_none(self):
        self.ok("POST", f"/trips/{self.trip_id}/cancel")
        self.at(EVE_9)
        self.assertEqual(self.mails("trip_sheet"), [])

    def test_trip_created_after_its_time_gets_none(self):
        self.set_time("2027-04-30T12:00:00Z")
        late = self.trip(starts_at="2027-05-01T08:00:00Z", title="Late")
        self.at("2027-04-30T13:00:00Z")
        self.assertEqual([m for m in self.mails("trip_sheet") if "Late" in m["subject"]], [])
        self.assertTrue(late)

    def test_trip_moved_to_a_time_whose_sheet_is_past_gets_none(self):
        self.set_time("2027-04-29T12:00:00Z")
        self.ok("PATCH", f"/trips/{self.trip_id}", {"starts_at": "2027-04-30T10:00:00Z"})  # sheet time was 29th 08:00Z
        self.at("2027-04-30T09:00:00Z")
        self.assertEqual(self.mails("trip_sheet"), [])

    def test_moving_after_it_was_sent_sends_no_second(self):
        self.at(EVE_9)
        self.ok("PATCH", f"/trips/{self.trip_id}", {"starts_at": "2027-05-03T08:00:00Z"})
        self.at("2027-05-03T07:00:00Z")
        self.assertEqual(len(self.mails("trip_sheet")), 1)

    def test_moved_before_its_time_is_due_on_the_new_day(self):
        self.ok("PATCH", f"/trips/{self.trip_id}", {"starts_at": "2027-05-02T08:00:00Z"})
        self.at(EVE_9)
        self.assertEqual(self.mails("trip_sheet"), [])
        self.at("2027-05-01T08:00:00Z")
        self.assertEqual(len(self.mails("trip_sheet")), 1)

    def test_day_and_hour_are_the_clubs_whatever_the_reader(self):
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"})
        self.at(BEFORE_9)
        self.assertEqual(self.mails("trip_sheet"), [])
        self.at(EVE_9)
        sent = self.mails("trip_sheet")
        self.assertEqual(len(sent), 1)
        self.assertIn("Time: Saturday 1 May 2027 at 09:00", sent[0]["body"])

    def test_survives_a_restart_without_a_second_mail(self):
        self.at(EVE_9)
        self.open()
        self.at("2027-04-30T09:00:00Z")
        self.assertEqual(len(self.mails("trip_sheet")), 1)


class SheetOffTest(ClubTest):
    def test_default_sends_nothing(self):
        walk = self.trip()
        self.at("2027-04-30T20:00:00Z")
        self.assertEqual(self.mails("trip_sheet"), [])
        self.assertIn("text", self.ok("GET", f"/trips/{walk}/sheet"))


class SheetSettingTest(ClubTest):
    def test_bad_values_stop_the_server(self):
        from club.settings import StartupProblem
        from club.startup import open_club
        from support import HOME
        for value in (24, -1, 9.5, "9", True, [9]):
            with self.subTest(value=value):
                (self.data / "config.json").write_text(json.dumps({"trip_sheet_hour": value}))
                with self.assertRaises(StartupProblem) as caught:
                    open_club({"DATA_DIR": str(self.data)}, HOME)
                self.assertNotIn("\n", str(caught.exception))

    def test_zero_and_null_are_fine(self):
        for value in (0, 23, None):
            (self.data / "config.json").write_text(json.dumps({"trip_sheet_hour": value}))
            self.open()
