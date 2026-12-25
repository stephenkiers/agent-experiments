import json

from support import ClubTest, START


class DeleteTrip(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy = self.members("Ann Lee", "Bob Ray", "Cy Dee")
        self.walk = self.trip(places=2, title="Typo 2072")
        self.url = f"/trips/{self.walk}"

    def deleted(self):
        return self.ok("GET", "/trips/deleted")["trips"]

    def test_delete_an_empty_trip(self):
        self.assertEqual(self.ok("DELETE", self.url), {})
        self.assertEqual(self.ok("GET", "/trips")["trips"], [])
        for method, path in (("GET", self.url), ("PATCH", self.url), ("GET", f"{self.url}/sheet"),
                             ("POST", f"{self.url}/signup"), ("DELETE", self.url), ("POST", f"{self.url}/copy"),
                             ("GET", f"{self.url}/costs"), ("POST", f"{self.url}/cancel")):
            self.assertEqual(self.call(method, path, {})[0], 404, (method, path))

    def test_members_get_403_and_unknown_404(self):
        self.refused(403, "DELETE", self.url, who=self.ann)
        self.refused(403, "GET", "/trips/deleted", who=self.ann)
        self.refused(404, "DELETE", "/trips/99")
        self.assertEqual(self.ok("GET", self.url)["id"], self.walk)

    def test_refused_with_people(self):
        self.join(self.walk, self.ann)
        message = self.refused(409, "DELETE", self.url)
        self.assertIn("going or waiting", message)
        self.assertEqual(self.ok("GET", self.url)["id"], self.walk)
        self.leave(self.walk, self.ann)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cy)            # waiting
        self.refused(409, "DELETE", self.url)

    def test_refused_with_money(self):
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": "10"})
        self.assertIn("costs", self.refused(409, "DELETE", self.url))
        other = self.trip(places=2, title="Other")
        self.join(other, self.ann)
        self.ok("POST", f"/trips/{other}/deposits", {"member_id": self.ann, "held_by": self.ann, "amount": "5"})
        self.ok("POST", f"/trips/{other}/cancel", {})
        self.assertIn("deposit", self.refused(409, "DELETE", f"/trips/{other}"))

    def test_refused_when_started(self):
        self.at("2027-05-01T09:00:00Z")
        self.assertIn("started", self.refused(409, "DELETE", self.url))

    def test_cancelled_with_bookings_goes_with_everything(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cy)
        self.ok("POST", f"{self.url}/cancel", {})
        mails = len(self.mails("cancelled"))
        self.ok("DELETE", self.url)
        self.assertEqual(len(self.mails("cancelled")), mails)
        self.assertEqual(self.ok("GET", "/trips?past=1")["trips"], [])
        self.assertEqual(self.ok("GET", "/me/trips", who=self.ann)["trips"], [])

    def test_nobody_is_mailed_by_the_delete(self):
        self.join(self.walk, self.ann)
        self.ok("POST", f"{self.url}/cancel", {})
        total = sum(len(self.mails(k)) for k in ("cancelled", "moved", "reopened", "changed"))
        self.ok("DELETE", self.url)
        self.assertEqual(sum(len(self.mails(k)) for k in ("cancelled", "moved", "reopened", "changed")), total)

    def test_number_never_reused(self):
        self.ok("DELETE", self.url)
        again = self.trip(places=2)
        self.assertGreater(again, self.walk)
        self.ok("DELETE", f"/trips/{again}")
        export = self.ok("GET", "/export")
        source = self.data / "later.json"
        source.write_text(json.dumps(export))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        third = self.trip(places=2)
        self.assertGreater(third, again)

    def test_deleted_list(self):
        self.at("2027-04-02T10:00:00Z")
        self.ok("DELETE", self.url)
        second = self.trip(places=2, title="Second", starts_at="2027-06-01T08:00:00Z")
        self.at("2027-04-03T10:00:00Z")
        self.ok("DELETE", f"/trips/{second}")
        shown = self.deleted()
        self.assertEqual([e["id"] for e in shown], [second, self.walk])
        self.assertEqual(shown[0], {"id": second, "title": "Second", "starts_at": "2027-06-01T08:00:00Z",
                                    "deleted_at": "2027-04-03T10:00:00Z", "deleted_by": shown[0]["deleted_by"]})
        self.assertEqual(shown[1]["deleted_at"], "2027-04-02T10:00:00Z")
        self.assertEqual(shown[1]["starts_at"], START)
        self.assertTrue(shown[1]["deleted_by"])
        self.assertEqual(self.deleted()[0]["id"], second)
        self.assertEqual(set(self.deleted()[0]), {"id", "title", "starts_at", "deleted_at", "deleted_by"})

    def test_log_entry_with_the_number(self):
        self.ok("DELETE", self.url)
        entry = self.ok("GET", "/log")["log"][-1]
        self.assertEqual((entry["action"], entry["trip_id"], entry["refused"]), ("deleted a trip", self.walk, None))
        self.assertEqual(len(self.ok("GET", f"/log?trip_id={self.walk}")["log"]), 2)

    def test_refused_delete_is_logged_as_refused(self):
        self.join(self.walk, self.ann)
        self.refused(409, "DELETE", self.url)
        entry = self.ok("GET", "/log")["log"][-1]
        self.assertEqual((entry["action"], entry["trip_id"]), ("deleted a trip", self.walk))
        self.assertIsNotNone(entry["refused"])

    def test_export_keeps_only_the_list_and_old_export_loads(self):
        self.ok("DELETE", self.url)
        export = self.ok("GET", "/export")
        self.assertEqual(export["trips"], [])
        self.assertEqual([t["id"] for t in export["deleted_trips"]], [self.walk])
        export.pop("deleted_trips")
        source = self.data / "old.json"
        source.write_text(json.dumps(export))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertEqual(self.deleted(), [])

    def test_watchers_and_offers_not_mailed(self):
        later = self.trip(places=1, starts_at="2027-05-12T08:00:00Z", title="Later")
        self.ok("PATCH", f"/trips/{later}", {"opens_on": "2027-04-20"})
        self.ok("POST", f"/trips/{later}/watch", {}, who=self.ann)
        self.ok("DELETE", f"/trips/{later}")
        self.at("2027-04-21T12:00:00Z")
        self.assertEqual(self.mails("signups_open"), [])
