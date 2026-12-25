"""Delete a trip that was made by mistake."""

import json
import unittest

from support import AFTER, NOW, START, ClubTest


class DeleteTripTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip(places=5, title="Mistake")
        self.keep = self.trip(places=5, title="Keep")
        self.url = f"/trips/{self.walk}"

    def deleted(self):
        return self.ok("GET", "/trips/deleted")["trips"]

    def test_deleting_an_empty_trip(self):
        self.ok("DELETE", self.url)
        self.assertEqual([t["id"] for t in self.ok("GET", "/trips")["trips"]], [self.keep])
        self.refused(404, "GET", self.url)
        self.refused(404, "DELETE", self.url)
        self.assertEqual(len(self.deleted()), 1)
        row = self.deleted()[0]
        self.assertEqual((row["id"], row["title"], row["starts_at"], row["deleted_at"], row["deleted_by"]),
                         (self.walk, "Mistake", START, "2027-04-01T12:00:00Z", "boss"))
        self.assertEqual(set(row), {"id", "title", "starts_at", "deleted_at", "deleted_by"})

    def test_members_get_403_and_unknown_404(self):
        self.refused(403, "DELETE", self.url, who=self.ann)
        self.refused(403, "GET", "/trips/deleted", who=self.ann)
        self.refused(404, "DELETE", "/trips/999")
        self.ok("GET", self.url)

    def test_refused_while_booked_and_not_cancelled(self):
        self.join(self.walk, self.ann)
        message = self.refused(409, "DELETE", self.url)
        self.assertIn("going or waiting", message)
        self.ok("GET", self.url)

    def test_cost_deposit_or_settled(self):
        self.ok("POST", self.url + "/costs", {"description": "Hut", "amount": "10", "category": "other", "paid_by": self.ann})
        self.assertIn("cost", self.refused(409, "DELETE", self.url))
        trip = self.trip(places=5)
        self.join(trip, self.ann)
        self.ok("POST", f"/trips/{trip}/deposits", {"member_id": self.ann, "held_by": 1, "amount": "5"})
        self.ok("POST", f"/trips/{trip}/cancel")
        self.assertIn("deposit", self.refused(409, "DELETE", f"/trips/{trip}"))

    def test_started_and_not_cancelled(self):
        self.set_time(AFTER)
        self.assertIn("started", self.refused(409, "DELETE", self.url))

    def test_cancelled_trip_goes_with_its_bookings_and_nobody_is_mailed(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.ok("PUT", self.url + "/answers", {"answers": {}}, who=self.ann)
        self.ok("POST", self.url + "/cancel")
        mails = len(self.mails())
        self.ok("DELETE", self.url)
        self.assertEqual(len(self.mails()), mails)
        self.assertEqual(self.ok("GET", "/me/trips", who=self.ann)["trips"], [])
        for method, path in (("GET", ""), ("PATCH", ""), ("GET", "/costs"), ("POST", "/signup"), ("GET", "/sheet"),
                             ("POST", "/cancel"), ("POST", "/restore"), ("GET", "/missing"), ("GET", "/waiting"),
                             ("GET", "/messages"), ("GET", "/kit")):
            self.refused(404, method, self.url + path, {})

    def test_number_never_reused_even_after_an_export(self):
        last = self.trip(places=5, title="Last")
        self.ok("DELETE", f"/trips/{last}")
        self.assertEqual(self.trip(places=5, title="Next"), last + 1)
        self.ok("DELETE", f"/trips/{last + 1}")
        data = self.ok("GET", "/export")
        data.pop("exported_at", None)
        self.assertEqual([t["id"] for t in data["deleted_trips"]], [last, last + 1])
        path = self.data / "export.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        self.assertEqual(self.trip(places=5, title="After"), last + 2)
        self.assertEqual([t["id"] for t in self.deleted()], [last + 1, last])

    def test_list_is_last_deleted_first(self):
        self.ok("DELETE", self.url)
        self.ok("DELETE", f"/trips/{self.keep}")
        self.assertEqual([t["id"] for t in self.deleted()], [self.keep, self.walk])

    def test_log_entry_and_refusal_entry(self):
        self.join(self.walk, self.ann)
        message = self.refused(409, "DELETE", self.url)
        self.ok("POST", self.url + "/cancel")
        self.ok("DELETE", self.url)
        entries = [e for e in self.ok("GET", f"/log?trip_id={self.walk}")["log"] if "delete" in e["action"]]
        self.assertEqual([(e["action"], e["refused"], e["trip_id"]) for e in entries],
                         [("deleted a trip", message, self.walk), ("deleted a trip", None, self.walk)])

    def test_old_export_loads_without_deleted_trips(self):
        data = self.ok("GET", "/export")
        data.pop("exported_at", None)
        data.pop("deleted_trips")
        path = self.data / "old.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        self.assertEqual(self.deleted(), [])

    def test_meals_and_accounts_go_too(self):
        self.ok("POST", self.url + "/meals", {"name": "Eggs", "kind": "breakfast"})
        self.assertTrue(self.ok("GET", self.url + "/meals")["meals"])
        self.ok("DELETE", self.url)
        self.assertNotIn(self.walk, [t["id"] for t in self.ok("GET", "/trips")["trips"]])
        self.refused(404, "GET", self.url + "/meals")
        self.assertNotIn(str(self.walk), self.ok("GET", "/export")["meal_plans"])


if __name__ == "__main__":
    unittest.main()
