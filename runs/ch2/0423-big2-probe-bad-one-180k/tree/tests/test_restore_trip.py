"""Putting a cancelled trip back on."""

import unittest

from support import ClubTest


class RestoreTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(places=2)
        for who in (self.ann, self.bob, self.cat):
            self.join(self.walk, who)
        self.url = f"/trips/{self.walk}"

    def lists(self):
        sheet = self.ok("GET", self.url)
        return sheet["cancelled"], [p["member_id"] for p in sheet["going"]], [p["member_id"] for p in sheet["waiting"]]

    def test_restore_brings_everyone_back_in_order_and_tells_them(self):
        before = self.lists()
        self.ok("POST", self.url + "/cancel", {})
        self.assertTrue(self.lists()[0])
        self.ok("POST", self.url + "/restore", {})
        self.assertEqual(self.lists(), before)
        self.assertFalse(before[0])
        self.assertEqual(sorted(self.mailed("reopened")), ["ann", "bob", "cat"])
        self.assertIn("back on", self.mails("reopened")[0]["subject"])

    def test_can_join_again_after_restore(self):
        self.ok("POST", self.url + "/cancel", {})
        self.refused(409, "POST", self.url + "/signup", {}, who=self.members("Dan Poe")[0])
        self.ok("POST", self.url + "/restore", {})

    def test_not_cancelled_changes_nothing(self):
        self.ok("POST", self.url + "/restore", {})
        self.assertEqual(self.mails("reopened"), [])
        self.assertFalse(self.lists()[0])

    def test_members_refused_and_missing_trip(self):
        self.ok("POST", self.url + "/cancel", {})
        self.refused(403, "POST", self.url + "/restore", {}, who=self.ann)
        self.assertTrue(self.lists()[0])
        self.refused(404, "POST", "/trips/999/restore", {})

    def test_started_trip_cannot_be_restored(self):
        self.ok("POST", self.url + "/cancel", {})
        self.set_time("2027-05-01T09:00:00Z")
        self.refused(409, "POST", self.url + "/restore", {})
        self.assertTrue(self.lists()[0])
        self.assertEqual(self.mails("reopened"), [])


if __name__ == "__main__":
    unittest.main()
