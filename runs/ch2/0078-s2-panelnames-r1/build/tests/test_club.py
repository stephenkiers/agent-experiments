import os
import sys
import time
import unittest

from support import ServerTest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from club import config, mail  # noqa: E402


class MembersTest(ServerTest):
    def test_duplicates_removal_and_return(self):
        ann = self.member("Ann Archer")
        again = {"email": " ANN@Example.org ", "name": "Ann", "phone": ""}
        self.assertEqual(self.call("POST", "/members", again, self.organiser)[0], 409)
        self.ok("DELETE", f"/members/{ann[0]}")
        self.assertEqual(self.call("GET", "/trips", session=ann[1])[0], 401)
        self.assertEqual(self.ok("POST", "/members", again)["id"], ann[0])

    def test_last_organiser_stays(self):
        me = self.ok("GET", "/members")["members"][0]["id"]
        self.assertEqual(self.call("DELETE", f"/members/{me}", session=self.organiser)[0], 409)
        self.assertEqual(
            self.call("PATCH", f"/members/{me}", {"organiser": False}, self.organiser)[0], 409)

    def test_erasing_leaves_an_unnamed_history(self):
        ann = self.member("Ann Archer")
        trip = self.trip(2)
        self.sign_up(trip, ann)
        self.ok("POST", f"/members/{ann[0]}/erase")
        entries = self.ok("GET", "/log")["log"]
        self.assertNotIn(ann[2], str(entries))
        self.assertIn("Former member", [entry["member"] for entry in entries])

    def test_links_are_limited_and_reveal_nothing(self):
        for _ in range(5):
            self.assertEqual(self.call("POST", "/login/request", {"email": "olive@example.org"}), (200, {}))
        self.assertEqual(self.call("POST", "/login/request", {"email": "who@example.org"}), (200, {}))
        self.assertEqual(len(self.mail("login")), 2)  # setUp used the first of the three

    def test_bad_requests_get_a_message(self):
        for body in ({}, {"title": "x", "starts_at": "soon", "places": 1},
                     {"title": "x", "starts_at": "2027-05-01T08:00:00Z", "places": 0},
                     {"title": "x", "starts_at": "2020-05-01T08:00:00Z", "places": 1}):
            status, reply = self.call("POST", "/trips", body, self.organiser)
            self.assertEqual(status, 400)
            self.assertTrue(reply["message"])


class BrokenMailTest(ServerTest):
    """A MAIL_SENDER that only lets sign-in links through."""

    def setUp(self):
        folder = os.path.dirname(os.path.abspath(__file__))
        self.environment = {"MAIL_SENDER": "flaky_sender", "PYTHONPATH": folder}
        super().setUp()

    def test_the_action_still_happens_and_the_failure_is_listed(self):
        self.ok("POST", "/members", {"email": "ann@example.org", "name": "Ann", "phone": ""})
        def failure(retrying):
            for _ in range(60):
                found = self.ok("GET", "/mail/failures")["failures"]
                if found and found[0]["retrying"] is retrying:
                    return found[0]
                time.sleep(0.05)
            self.fail(f"no failure listed with retrying={retrying}")

        self.assertEqual(failure(retrying=True)["kind"], "welcome")
        self.clock("2027-04-02T13:00:00Z")
        failure(retrying=False)


class WordingTest(unittest.TestCase):
    def test_every_template_is_usable_and_matches_the_original(self):
        for kind, allowed in mail.PLACEHOLDERS.items():
            with open(os.path.join(mail.EDITABLE, f"{kind}.txt")) as handle:
                mail.parse_template(handle.read(), allowed)
            with open(os.path.join(mail.ORIGINALS, f"{kind}.txt")) as handle:
                mail.parse_template(handle.read(), allowed)

    def test_broken_templates_and_settings_are_noticed(self):
        for text in ("no subject", "Subject: x\n\n{phone}", "Subject: x\n\n{member_name"):
            with self.assertRaises(ValueError):
                mail.parse_template(text, {"member_name"})
        for text in ("{", '{"claim_hours": 0}', '{"claim_hour": 5}', '{"timezone": "Mars/Base"}'):
            with self.assertRaises(ValueError):
                config.parse(text)


if __name__ == "__main__":
    unittest.main()
