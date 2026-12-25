"""Change 69: organisers and the leader close and open sign-ups by hand."""

import json
import unittest

from support import NOW, START, ClubTest


class CloseSignupsTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.trip_id = self.trip(places=2)
        self.url = f"/trips/{self.trip_id}"

    def close(self, body=None, who=1):
        return self.ok("POST", f"{self.url}/signups/close", body, who=who)

    def view(self):
        return self.ok("GET", self.url, who=self.ann)

    def test_default_state_and_listing(self):
        view = self.view()
        self.assertEqual((view["signups_closed"], view["closed_reason"]), (False, None))
        listed = self.ok("GET", "/trips", who=self.ann)
        entry = [t for t in listed["trips"] if t["id"] == self.trip_id][0] if "trips" in listed else listed[0]
        self.assertIs(entry["signups_closed"], False)

    def test_close_refuses_newcomers_and_open_lets_them_in(self):
        self.close({"reason": "  The hut has rung  "})
        view = self.view()
        self.assertEqual((view["signups_closed"], view["closed_reason"]), (True, "The hut has rung"))
        message = self.refused(409, "POST", f"{self.url}/signup", {}, who=self.bob)
        self.assertIn("The hut has rung", message)
        self.refused(409, "POST", f"{self.url}/signup", {"member_id": self.bob})
        self.ok("POST", f"{self.url}/signups/open", who=1)
        self.assertEqual((self.view()["signups_closed"], self.view()["closed_reason"]), (False, None))
        self.assertEqual(self.join(self.trip_id, self.bob), {"status": "going"})

    def test_no_reason_message_and_reason_updates(self):
        self.close()
        self.assertIsNone(self.view()["closed_reason"])
        self.close({"reason": "full hut"})
        self.close({})  # leaves the reason alone
        self.assertEqual(self.view()["closed_reason"], "full hut")
        self.close({"reason": "other"})
        self.assertEqual(self.view()["closed_reason"], "other")
        # opening a trip that is open changes nothing
        self.ok("POST", f"{self.url}/signups/open")
        self.ok("POST", f"{self.url}/signups/open")
        self.assertFalse(self.view()["signups_closed"])

    def test_bad_reasons(self):
        for bad in ("", "   ", "a" * 201, "two\nlines", 5, ["x"], True):
            self.refused(400, "POST", f"{self.url}/signups/close", {"reason": bad})
        self.assertFalse(self.view()["signups_closed"])
        self.close({"reason": "a" * 200})
        self.close({"reason": None})

    def test_who_may(self):
        self.refused(403, "POST", f"{self.url}/signups/close", {}, who=self.bob)
        self.refused(403, "POST", f"{self.url}/signups/open", {}, who=self.bob)
        self.join(self.trip_id, self.ann)
        self.ok("PUT", f"{self.url}/leader", {"member_id": self.ann})
        self.close({"reason": "mine"}, who=self.ann)
        self.assertTrue(self.view()["signups_closed"])
        self.ok("POST", f"{self.url}/signups/open", who=self.ann)

    def test_missing_cancelled_and_started(self):
        self.refused(404, "POST", "/trips/999/signups/close", {})
        self.refused(404, "POST", "/trips/999/signups/open", {})
        self.ok("POST", f"{self.url}/cancel")
        self.refused(409, "POST", f"{self.url}/signups/close", {})
        self.refused(409, "POST", f"{self.url}/signups/open", {})
        other = self.trip()
        self.at("2027-05-01T09:00:00Z")
        self.refused(409, "POST", f"/trips/{other}/signups/close", {})

    def test_waiting_stay_and_get_freed_places(self):
        self.join(self.trip_id, self.ann)
        self.join(self.trip_id, self.bob)
        self.assertEqual(self.join(self.trip_id, self.cat)["status"], "waiting")
        self.close()
        self.leave(self.trip_id, self.ann)
        self.assertEqual(self.standing(self.trip_id, self.cat), {"status": "going"})
        self.assertEqual(self.join(self.trip_id, self.cat), {"status": "going"})  # repeat is fine

    def test_group_guest_transfer_and_kept(self):
        self.join(self.trip_id, self.ann)
        other = self.trip()
        self.join(other, self.bob)
        self.close({"reason": "x"})
        reply = self.ok("POST", f"{self.url}/signups", {"people": [{"member_id": self.cat}]})
        self.assertEqual(reply["results"][0]["status"], "refused")
        self.assertIn("x", reply["results"][0]["message"])
        self.refused(409, "POST", f"{self.url}/signup", {"guest_name": "Gus"}, who=self.ann)
        self.refused(409, "POST", f"/trips/{other}/transfer", {"to": self.trip_id}, who=self.bob)
        self.assertEqual(self.standing(other, self.bob), {"status": "going"})
        self.ok("PATCH", self.url, {"places": 4, "places_kept": 2})
        self.ok("POST", f"{self.url}/signup", {"member_id": self.dan, "use_kept": True})
        self.assertEqual(self.standing(self.trip_id, self.dan), {"status": "going"})
        self.refused(409, "POST", f"{self.url}/signup", {"member_id": self.cat})

    def test_no_mail_and_times_unchanged(self):
        self.join(self.trip_id, self.ann)
        before = (len(self.mails()), self.view()["signup_closes_at"], self.view()["signup_opens_at"])
        self.close({"reason": "r"})
        self.ok("POST", f"{self.url}/signups/open")
        self.assertEqual((len(self.mails()), self.view()["signup_closes_at"], self.view()["signup_opens_at"]), before)

    def test_cancel_restore_copy_export(self):
        self.close({"reason": "r"})
        self.ok("POST", f"{self.url}/cancel")
        self.ok("POST", f"{self.url}/restore")
        view = self.view()
        self.assertEqual((view["signups_closed"], view["closed_reason"]), (True, "r"))
        copy = self.ok("POST", f"{self.url}/copy", {"starts_at": "2027-06-01T08:00:00Z"})["id"]
        self.assertFalse(self.ok("GET", f"/trips/{copy}", who=self.ann)["signups_closed"])
        data = self.ok("GET", "/export")
        data.pop("exported_at")
        source = self.data / "export.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(source))
        view = self.view()
        self.assertEqual((view["signups_closed"], view["closed_reason"]), (True, "r"))

    def test_old_export_loads_open(self):
        data = self.ok("GET", "/export")
        data.pop("exported_at")
        for trip in data["trips"] if isinstance(data["trips"], list) else data["trips"].values():
            trip.pop("signups_closed", None)
            trip.pop("closed_reason", None)
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(source))
        self.assertFalse(self.view()["signups_closed"])


if __name__ == "__main__":
    unittest.main()
