"""Closing and opening sign-ups by hand."""

import json
import unittest

from support import AFTER, NOW, START, ClubTest


class CloseSignupsTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.walk = self.trip(places=2)
        self.other = self.trip(places=5, title="Other walk")
        self.url = f"/trips/{self.walk}"

    def close(self, body=None, who=None):
        return self.ok("POST", self.url + "/signups/close", body or {}, **({"who": who} if who else {}))

    def view(self):
        return self.ok("GET", self.url)

    def test_who_and_missing(self):
        self.refused(403, "POST", self.url + "/signups/close", {}, who=self.ann)
        self.refused(403, "POST", self.url + "/signups/open", {}, who=self.ann)
        self.refused(404, "POST", "/trips/99/signups/close", {})
        self.refused(404, "POST", "/trips/99/signups/open", {})
        self.join(self.walk, self.ann)
        self.ok("PUT", self.url + "/leader", {"member_id": self.ann})
        self.close(who=self.ann)
        self.assertTrue(self.view()["signups_closed"])
        self.ok("POST", self.url + "/signups/open", {}, who=self.ann)
        self.assertFalse(self.view()["signups_closed"])

    def test_fields_in_both_views(self):
        for trip in (self.view(), next(t for t in self.ok("GET", "/trips")["trips"] if t["id"] == self.walk)):
            self.assertEqual((trip["signups_closed"], trip["closed_reason"]), (False, None))
        self.close({"reason": "  Hut has rung "})
        for trip in (self.view(), next(t for t in self.ok("GET", "/trips")["trips"] if t["id"] == self.walk)):
            self.assertEqual((trip["signups_closed"], trip["closed_reason"]), (True, "Hut has rung"))
        self.ok("POST", self.url + "/signups/open", {})
        self.assertEqual((self.view()["signups_closed"], self.view()["closed_reason"]), (False, None))

    def test_bad_reasons(self):
        for bad in ("", "   ", "x" * 201, 5, ["a"], True, "two\nlines"):
            self.refused(400, "POST", self.url + "/signups/close", {"reason": bad})
        self.assertFalse(self.view()["signups_closed"])
        self.close({"reason": "x" * 200})
        self.close({"reason": None})   # none given: left alone
        self.assertEqual(self.view()["closed_reason"], "x" * 200)

    def test_reason_changes_and_stays(self):
        self.close({"reason": "one"})
        self.close({"reason": "two"})
        self.assertEqual(self.view()["closed_reason"], "two")
        self.close()
        self.assertEqual(self.view()["closed_reason"], "two")

    def test_nothing_changes_nothing_logged_no_mail(self):
        before = len(self.ok("GET", "/log")["log"])
        self.ok("POST", self.url + "/signups/open", {})
        self.assertEqual(len(self.ok("GET", "/log")["log"]), before)
        self.close()
        self.close()
        self.ok("POST", self.url + "/signups/open", {})
        self.assertEqual(len(self.ok("GET", "/log")["log"]), before + 2)
        self.assertEqual(self.mails(), [])
        for entry in self.ok("GET", "/log")["log"][before:]:
            self.assertEqual(entry["trip_id"], self.walk)

    def test_cancelled_and_started_refused(self):
        self.close({"reason": "why"})
        self.ok("POST", self.url + "/cancel", {})
        self.refused(409, "POST", self.url + "/signups/close", {})
        self.refused(409, "POST", self.url + "/signups/open", {})
        self.ok("POST", self.url + "/restore", {})
        self.assertEqual(self.view()["closed_reason"], "why")   # still closed after a restore
        self.set_time(AFTER)
        self.refused(409, "POST", self.url + "/signups/close", {})
        self.refused(409, "POST", self.url + "/signups/open", {})

    def test_no_new_people(self):
        self.join(self.walk, self.ann)
        self.close({"reason": "Hut has rung"})
        status, reply = self.call("POST", self.url + "/signup", {}, who=self.bob)
        self.assertEqual(status, 409)
        self.assertIn("Hut has rung", reply["message"])
        self.refused(409, "POST", self.url + "/signup", {"member_id": self.bob})
        group = self.ok("POST", self.url + "/signups", {"people": [{"member_id": self.bob}]})["results"][0]
        self.assertEqual(group["status"], "refused")
        self.assertIn("Hut has rung", group["message"])
        self.refused(409, "POST", self.url + "/signups",
                     {"people": [{"member_id": self.bob}], "all_or_none": True})
        self.refused(409, "POST", self.url + "/signup", {"guest_name": "Gus"}, who=self.ann)
        self.join(self.other, self.cat)
        self.refused(409, "POST", f"/trips/{self.other}/transfer", {"to": self.walk}, who=self.cat)
        self.assertEqual(self.standing(self.other, self.cat)["status"], "going")
        self.assertEqual(self.standing(self.walk, self.bob)["status"], "none")

    def test_waiting_stay_and_places_pass_on(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)
        self.close()
        self.leave(self.walk, self.ann)
        self.assertEqual(self.standing(self.walk, self.cat)["status"], "going")
        self.refused(409, "POST", self.url + "/signup", {}, who=self.dan)
        self.ok("POST", self.url + "/signup", {}, who=self.cat)   # already on: unchanged

    def test_use_kept_is_the_way_in(self):
        self.ok("PATCH", self.url, {"places_kept": 1})
        self.close()
        self.refused(409, "POST", self.url + "/signup", {"member_id": self.bob})
        self.ok("POST", self.url + "/signup", {"member_id": self.bob, "use_kept": True})
        self.assertEqual(self.standing(self.walk, self.bob)["status"], "going")

    def test_apart_from_the_settings(self):
        self.ok("POST", self.url + "/signups/open", {})
        data = self.view()
        self.close()
        self.ok("POST", self.url + "/signups/open", {})
        after = self.view()
        for key in ("signup_closes_at", "signup_opens_at"):
            self.assertEqual(data.get(key), after.get(key))
        self.join(self.walk, self.ann)

    def test_copy_is_not_closed(self):
        self.close({"reason": "why"})
        copy = self.ok("POST", self.url + "/copy", {"starts_at": "2027-06-01T08:00:00Z"})["id"]
        view = self.ok("GET", f"/trips/{copy}")
        self.assertEqual((view["signups_closed"], view["closed_reason"]), (False, None))

    def test_export_and_old_export(self):
        self.close({"reason": "why"})
        data = self.ok("GET", "/export")
        trip = next(t for t in data["trips"] if t["id"] == self.walk)
        self.assertEqual((trip["signups_closed"], trip["closed_reason"]), (True, "why"))
        data.pop("exported_at")
        for item in data["trips"]:
            item.pop("signups_closed"), item.pop("closed_reason")
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(source))
        self.assertFalse(self.view()["signups_closed"])
        self.join(self.walk, self.ann)


if __name__ == "__main__":
    unittest.main()
