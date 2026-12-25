"""Change 89: a booking may have as many guests as `guest_limit` allows."""

import json

from support import ClubTest


class SeveralGuestsTest(ClubTest):
    config = {"guest_limit": 3}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(places=6)
        self.url = f"/trips/{self.walk}"

    def signup(self, who, **body):
        return self.call("POST", f"{self.url}/signup", body, who=who)

    def line(self, member):
        return next(e for e in self.ok("GET", self.url)["going"] if e["member_id"] == member)

    def test_signing_up_with_guests(self):
        status, reply = self.signup(self.ann, guests=[
            {"name": "Tom", "diet": "vegan", "allergies": ["Eggs"]}, {"name": "Sue"}])[:2]
        self.assertEqual(status, 200)
        line = self.line(self.ann)
        self.assertEqual((line["guest_name"], line["guests"]), ("Tom + Sue", ["Tom", "Sue"]))
        self.assertEqual((line["guest_diet"], line["guest_allergies"]), ("vegan", ["eggs"]))
        self.assertEqual(line["guest_details"], [{"name": "Tom", "diet": "vegan", "allergies": ["eggs"]},
                                                 {"name": "Sue", "diet": "none", "allergies": []}])
        self.assertEqual(self.ok("GET", self.url)["places_taken"], 3)

    def test_refusals_with_400(self):
        for body in ({"guests": [{"name": "A"}, {"name": "B"}, {"name": "C"}, {"name": "D"}]},
                     {"guests": [{"name": "Tom"}, {"name": "tom"}]},
                     {"guests": [{"name": "Tom"}], "guest_name": "Sue"},
                     {"guests": [{"name": ""}]}, {"guests": "Tom"}):
            status, reply = self.signup(self.ann, **body)[:2]
            self.assertEqual(status, 400, body)
            self.assertTrue(reply["message"])
        self.assertEqual(self.standing(self.walk, self.ann), {"status": "none"})

    def test_guest_name_alone_is_as_before(self):
        self.join(self.walk, self.ann, guest="Gus")
        self.assertEqual(self.line(self.ann)["guests"], ["Gus"])
        self.join(self.walk, self.ann, guest="Other")  # as ever, a second guest_name changes nothing
        self.assertEqual(self.line(self.ann)["guests"], ["Gus"])

    def test_signing_up_again_adds_changes_and_removes_nobody(self):
        self.signup(self.ann, guests=[{"name": "Tom"}])
        self.ok("POST", f"{self.url}/signup", {"guests": [{"name": "TOM", "diet": "vegan"}, {"name": "Sue"}]},
                who=self.ann)
        line = self.line(self.ann)
        self.assertEqual(line["guests"], ["Tom", "Sue"])
        self.assertEqual(line["guest_diet"], "vegan")
        self.ok("POST", f"{self.url}/signup", {"guests": [{"name": "Sue", "allergies": ["nuts"]}]}, who=self.ann)
        line = self.line(self.ann)
        self.assertEqual(line["guests"], ["Tom", "Sue"])
        self.assertEqual(line["guest_details"][1]["allergies"], ["nuts"])

    def test_too_many_or_no_room_is_409_and_changes_nothing(self):
        self.signup(self.ann, guests=[{"name": "Tom"}, {"name": "Sue"}])
        status = self.signup(self.ann, guests=[{"name": "Al"}, {"name": "Bo"}])[0]
        self.assertEqual(status, 409)
        self.assertEqual(self.line(self.ann)["guests"], ["Tom", "Sue"])
        full = self.trip(places=2)
        self.join(full, self.bob)
        status = self.call("POST", f"/trips/{full}/signup", {"guests": [{"name": "A"}, {"name": "B"}]},
                           who=self.bob)[0]
        self.assertEqual(status, 409)
        entry = next(e for e in self.ok("GET", f"/trips/{full}")["going"] if e["member_id"] == self.bob)
        self.assertEqual(entry["guests"], [])

    def test_limit_of_one_still_refuses_two(self):
        self.config = {}
        self.setUp()
        status = self.signup(self.ann, guests=[{"name": "A"}, {"name": "B"}])[0]
        self.assertEqual(status, 400)

    def test_remove_one_or_all(self):
        self.signup(self.ann, guests=[{"name": "Tom"}, {"name": "Sue"}, {"name": "Al"}])
        self.refused(409, "POST", f"{self.url}/guest/remove", {"name": "Zed"}, who=self.ann)
        self.ok("POST", f"{self.url}/guest/remove", {"name": "sue"}, who=self.ann)
        self.assertEqual(self.line(self.ann)["guest_name"], "Tom + Al")
        self.ok("POST", f"{self.url}/guest/remove", {}, who=self.ann)
        self.assertIsNone(self.line(self.ann)["guest_name"])
        self.assertEqual(self.line(self.ann)["guests"], [])
        self.refused(409, "POST", f"{self.url}/guest/remove", {}, who=self.ann)

    def test_everyone_counts_for_costs_and_the_register(self):
        self.signup(self.ann, guests=[{"name": "Tom"}, {"name": "Sue"}])
        self.set_time("2027-05-01T07:00:00Z")
        self.ok("PUT", f"{self.url}/register", {"present": [self.ann], "guests_absent": [{"member_id": self.ann, "name": "tom"}]})
        row = self.ok("GET", f"{self.url}/register")
        person = row["people"][0]
        self.assertEqual(person["guests_present"], [{"name": "Tom", "present": False}, {"name": "Sue", "present": True}])
        self.assertTrue(person["guest_present"])
        self.assertEqual((row["present"], row["absent"]), (2, 1))
        self.ok("PUT", f"{self.url}/register", {"present": [self.ann], "guests_absent": [self.ann]})
        self.assertFalse(self.ok("GET", f"{self.url}/register")["people"][0]["guest_present"])
        self.refused(400, "PUT", f"{self.url}/register",
                     {"present": [self.ann], "guests_absent": [{"member_id": self.ann, "name": "Zed"}]})

    def test_place_offered_to_a_trio_takes_as_many_as_fit(self):
        trip = self.trip(places=4)
        self.join(trip, self.ann)
        self.join(trip, self.bob)  # two places free, but the trio needs three: a place is held for them
        self.call("POST", f"/trips/{trip}/signup", {"guests": [{"name": "A"}, {"name": "B"}]}, who=self.cat)
        self.assertEqual(self.standing(trip, self.cat)["status"], "offered")
        self.ok("POST", f"/trips/{trip}/accept", {}, who=self.cat)
        entry = next(e for e in self.ok("GET", f"/trips/{trip}")["going"] if e["member_id"] == self.cat)
        self.assertEqual(entry["guests"], ["A"])

    def test_use_kept_needs_a_place_for_each(self):
        trip = self.ok("POST", "/trips", {"title": "T", "starts_at": "2027-05-01T08:00:00Z", "places": 4,
                                          "places_kept": 2})["id"]
        body = {"member_id": self.cat, "use_kept": True, "guests": [{"name": "A"}, {"name": "B"}]}
        self.refused(409, "POST", f"/trips/{trip}/signup", body)
        body["guests"] = [{"name": "A"}]
        self.ok("POST", f"/trips/{trip}/signup", body)
        view = self.ok("GET", f"/trips/{trip}")
        self.assertEqual((view["places_kept"], view["places_taken"]), (0, 2))

    def test_export_round_trip_and_old_export(self):
        self.signup(self.ann, guests=[{"name": "Tom", "diet": "vegan"}, {"name": "Sue"}])
        export = self.ok("GET", "/export")
        path = self.data / "export.json"
        path.write_text(json.dumps(export))
        (self.data / "state.json").unlink()
        self.open(IMPORT_FILE=str(path))
        self.assertEqual(self.line(self.ann)["guests"], ["Tom", "Sue"])
        old = json.loads(path.read_text())
        booking = old["trips"][0]["going"][0]
        booking.pop("more_guests")
        path.write_text(json.dumps(old))
        (self.data / "state.json").unlink()
        self.open(IMPORT_FILE=str(path))
        self.assertEqual(self.line(self.ann)["guests"], ["Tom"])


class GuestMealsAndSheetTest(ClubTest):
    config = {"guest_limit": 3}

    def test_each_guest_eats_and_is_on_the_sheet(self):
        ann = self.member("Ann Lee")
        walk = self.trip()
        self.ok("POST", f"/trips/{walk}/signup", {"guests": [{"name": "Tom", "allergies": ["nuts"]},
                                                              {"name": "Sue", "allergies": ["nuts"]}]}, who=ann)
        from club.meal_rules import eaters_going
        from club.trip_sheet import sheet_fields
        record = self.office.record
        self.assertEqual(len(eaters_going(record, record.trips[walk])), 3)
        fields = sheet_fields(record, record.trips[walk], self.office.settings)
        self.assertIn("Ann Lee + Tom + Sue", " ".join(fields["people"]) if isinstance(fields.get("people"), list)
                      else str(fields))
