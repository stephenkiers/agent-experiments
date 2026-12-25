"""A copy for yourself: what a member does for themselves is mailed to them too, unless they ask not."""

import json
import unittest

from support import NOW, START, ClubTest


class OwnCopiesTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip(places=5)
        self.other = self.trip(places=5, title="Other walk")
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)

    def test_default_true_and_shown(self):
        self.assertIs(self.ok("GET", "/me", who=self.ann)["own_copies"], True)

    def test_patch_alone_and_with_others(self):
        self.assertIs(self.ok("PATCH", "/me", {"own_copies": False}, who=self.ann)["own_copies"], False)
        self.assertIs(self.ok("GET", "/me", who=self.ann)["own_copies"], False)
        got = self.ok("PATCH", "/me", {"own_copies": True, "known_as": "Annie"}, who=self.ann)
        self.assertEqual((got["own_copies"], got["known_as"]), (True, "Annie"))

    def test_bad_values_are_refused(self):
        for value in ("no", 0, 1, None, [], "false"):
            self.assertTrue(self.refused(400, "PATCH", "/me", {"own_copies": value}, who=self.ann))
        self.assertIs(self.ok("GET", "/me", who=self.ann)["own_copies"], True)

    def test_change_is_logged_once(self):
        before = len(self.ok("GET", "/log")["log"])
        self.ok("PATCH", "/me", {"own_copies": False}, who=self.ann)
        self.ok("PATCH", "/me", {"own_copies": False}, who=self.ann)
        self.assertEqual(len(self.ok("GET", "/log")["log"]), before + 1)

    def test_own_move_and_guest_and_duty_mailed(self):
        self.ok("POST", self.url + "/signup", {"guest_name": "Gus"}, who=self.ann)
        self.ok("POST", self.url + "/guest/remove", {}, who=self.ann)
        self.assertEqual(self.mailed("guest_off"), ["ann"])
        self.ok("POST", self.url + "/transfer", {"to": self.other}, who=self.ann)
        self.assertEqual(self.mailed("transferred"), ["ann"])

    def test_off_means_left_out_as_before(self):
        self.ok("PATCH", "/me", {"own_copies": False}, who=self.ann)
        self.ok("POST", self.url + "/signup", {"guest_name": "Gus"}, who=self.ann)
        self.ok("POST", self.url + "/guest/remove", {}, who=self.ann)
        self.ok("POST", self.url + "/transfer", {"to": self.other}, who=self.ann)
        self.assertEqual(self.mails("guest_off"), [])
        self.assertEqual(self.mails("transferred"), [])

    def test_off_still_gets_what_an_organiser_does(self):
        self.ok("PATCH", "/me", {"own_copies": False}, who=self.ann)
        self.ok("POST", self.url + "/signup", {"guest_name": "Gus"}, who=self.ann)
        self.ok("POST", self.url + "/guest/remove", {"member_id": self.ann})
        self.assertEqual(self.mailed("guest_off"), ["ann"])

    def test_sender_of_message_is_mailed_when_among_readers(self):
        self.ok("PUT", self.url + "/leader", {"member_id": self.ann})
        self.ok("POST", self.url + "/messages", {"text": "hi"}, who=self.ann)
        self.assertEqual(sorted(self.mailed("message")), ["ann", "bob"])
        self.ok("PATCH", "/me", {"own_copies": False}, who=self.ann)
        self.ok("POST", self.url + "/messages", {"text": "again"}, who=self.ann)
        self.assertEqual(sorted(self.mailed("message")), ["ann", "bob", "bob"])

    def test_nothing_changed_sends_nothing_and_refused_sends_nothing(self):
        count = len(self.mails())
        self.refused(409, "POST", self.url + "/guest/remove", {}, who=self.ann)
        self.assertEqual(len(self.mails()), count)

    def test_export_carries_it_and_old_export_loads(self):
        self.ok("PATCH", "/me", {"own_copies": False}, who=self.ann)
        data = self.ok("GET", "/export")
        self.assertIs(next(m for m in data["members"] if m["id"] == self.ann)["own_copies"], False)
        data.pop("exported_at", None)
        for one in data["members"]:
            one.pop("own_copies")
        path = self.data / "old.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        self.assertIs(self.ok("GET", "/me", who=self.ann)["own_copies"], True)


if __name__ == "__main__":
    unittest.main()
