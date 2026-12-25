"""Deleting a trip made by mistake (Change 80)."""

import json
import unittest

from support import AFTER, START, ClubTest


class DeleteTripTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Fox")
        self.walk = self.trip()

    def delete(self, trip=None, who=1):
        return self.call("DELETE", f"/trips/{trip or self.walk}", who=who)

    def test_an_empty_trip_is_deleted_and_is_gone_everywhere(self):
        other = self.trip(title="Other")
        self.assertEqual(self.delete(), (200, {}))
        self.refused(404, "GET", f"/trips/{self.walk}")
        self.refused(404, "GET", f"/trips/{self.walk}/sheet")
        self.refused(404, "GET", f"/trips/{self.walk}/costs")
        self.refused(404, "POST", f"/trips/{self.walk}/signup", {}, who=self.ann)
        self.refused(404, "PATCH", f"/trips/{self.walk}", {"title": "x"})
        self.refused(404, "DELETE", f"/trips/{self.walk}")
        self.assertEqual([t["id"] for t in self.ok("GET", "/trips")["trips"]], [other])
        self.assertEqual(self.ok("GET", "/stats")["upcoming_trips"], 1)

    def test_members_get_403_and_missing_trips_404(self):
        self.refused(403, "DELETE", f"/trips/{self.walk}", who=self.ann)
        self.refused(403, "GET", "/trips/deleted", who=self.ann)
        self.refused(404, "DELETE", "/trips/99")
        self.ok("GET", f"/trips/{self.walk}")

    def test_booked_trip_is_refused_until_cancelled(self):
        self.join(self.walk, self.ann)
        self.assertIn("going or waiting", self.refused(409, "DELETE", f"/trips/{self.walk}"))
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.assertEqual(self.delete()[0], 200)

    def test_waiting_only_is_refused(self):
        small = self.trip(places=1)
        self.join(small, self.ann)
        self.join(small, self.bob)
        self.leave(small, self.ann)
        self.refused(409, "DELETE", f"/trips/{small}")

    def test_cost_or_deposit_or_settled_is_refused_even_when_cancelled(self):
        self.join(self.walk, self.ann)
        self.ok("POST", f"/trips/{self.walk}/costs", {"description": "Fuel", "amount": 10}, who=self.ann)
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.assertIn("cost", self.refused(409, "DELETE", f"/trips/{self.walk}"))
        self.set_time(AFTER)
        self.ok("POST", f"/trips/{self.walk}/settle", {})
        self.refused(409, "DELETE", f"/trips/{self.walk}")
        other = self.trip(starts_at="2027-09-01T08:00:00Z")
        self.join(other, self.ann)
        self.ok("POST", f"/trips/{other}/deposits", {"member_id": self.ann, "held_by": 1, "amount": "5"})
        self.ok("POST", f"/trips/{other}/cancel")
        self.assertIn("deposit", self.refused(409, "DELETE", f"/trips/{other}"))

    def test_started_trip_is_refused_unless_cancelled(self):
        self.set_time(AFTER)
        self.assertIn("started", self.refused(409, "DELETE", f"/trips/{self.walk}"))
        late = self.trip(starts_at="2027-06-01T08:00:00Z")
        self.ok("POST", f"/trips/{late}/cancel")
        self.set_time("2027-06-02T08:00:00Z")
        self.assertEqual(self.delete(late)[0], 200)

    def test_cancelled_trip_goes_with_bookings_and_all_else_and_nobody_is_mailed(self):
        self.join(self.walk, self.ann)
        self.ok("PATCH", f"/trips/{self.walk}", {"opens_on": "2027-04-10"})
        self.ok("POST", f"/trips/{self.walk}/messages", {"to": "everyone", "text": "hello"})
        self.ok("POST", f"/trips/{self.walk}/meals", {"name": "Stew", "kind": "dinner", "ingredients": [
            {"item": "beans", "per_person": 80, "unit": "g"}]})
        self.ok("POST", f"/trips/{self.walk}/cancel")
        before = len(self.mails())
        self.assertEqual(self.delete()[0], 200)
        self.assertEqual(len(self.mails()), before)
        self.at("2027-04-11T12:00:00Z")
        self.assertEqual(len(self.mails()), before)
        self.assertEqual(self.ok("GET", "/me/trips", who=self.ann)["trips"], [])
        export = self.ok("GET", "/export")
        self.assertEqual(export["trips"], [])
        self.assertEqual(export["meal_plans"], {})
        self.assertNotIn("hello", json.dumps(export["trips"] + [export["meal_plans"], export["ledgers"]]))

    def test_watchers_and_offers_are_not_mailed(self):
        small = self.trip(places=1)
        self.ok("PATCH", f"/trips/{small}", {"opens_on": "2027-04-10"})
        self.ok("POST", f"/trips/{small}/watch", {}, who=self.bob)
        self.ok("POST", f"/trips/{small}/cancel")
        before = len(self.mails())
        self.delete(small)
        self.at("2027-04-11T12:00:00Z")
        self.assertEqual(len(self.mails()), before)

    def test_deleted_list_log_and_name(self):
        self.ok("POST", f"/members", {"email": "cy@example.org", "name": "Cy Boss", "phone": "1",
                                       "organiser": True})
        second = self.trip(title="Second", starts_at="2027-06-01T08:00:00Z")
        self.set_time("2027-04-02T10:00:00Z")
        self.delete()
        self.set_time("2027-04-03T10:00:00Z")
        self.delete(second)
        listed = self.ok("GET", "/trips/deleted")["trips"]
        self.assertEqual(listed, [
            {"id": second, "title": "Second", "starts_at": "2027-06-01T08:00:00Z",
             "deleted_at": "2027-04-03T10:00:00Z", "deleted_by": self.ok("GET", "/me")["name"]},
            {"id": self.walk, "title": "Peak walk", "starts_at": START,
             "deleted_at": "2027-04-02T10:00:00Z", "deleted_by": self.ok("GET", "/me")["name"]}])
        entries = [e for e in self.ok("GET", "/log")["log"] if e["action"] == "deleted a trip"]
        self.assertEqual([e["trip_id"] for e in entries], [self.walk, second])
        self.assertEqual(self.ok("GET", "/trips/deleted")["trips"], listed)

    def test_number_is_never_reused_even_after_restart_and_import(self):
        newest = self.trip()
        self.delete(newest)
        self.assertEqual(self.trip(), newest + 1)
        self.open()
        self.assertEqual(self.trip(), newest + 2)
        self.delete(newest + 2)
        export = self.ok("GET", "/export")
        export.pop("exported_at")
        source = self.data / "export.json"
        source.write_text(json.dumps(export))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertEqual(self.trip(), newest + 3)
        self.assertEqual(len(self.ok("GET", "/trips/deleted")["trips"]), 2)

    def test_export_before_this_change_still_loads(self):
        export = self.ok("GET", "/export")
        export.pop("exported_at")
        del export["deleted_trips"]
        source = self.data / "export.json"
        source.write_text(json.dumps(export))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertEqual(self.ok("GET", "/trips/deleted"), {"trips": []})


if __name__ == "__main__":
    unittest.main()
