import json
import os
import sys
import unittest

from support import BOSS, ROOT, ServerCase

from club import wording


class Members(ServerCase):
    def test_login_requests_give_nothing_away_and_are_limited(self):
        for _ in range(5):
            self.assertEqual(self.call("POST", "/login/request", {"email": BOSS}), (200, {}))
        self.assertEqual(len(self.mail("login")), 3)    # one was used by setUp
        self.assertEqual(self.call("POST", "/login/request", {"email": "who@example.org"}),
                         (200, {}))
        self.assertEqual(self.mail(to="who@example.org"), [])

    def test_last_organiser_is_kept(self):
        for method, path, body in (("DELETE", "/members/1", None),
                                   ("PATCH", "/members/1", {"organiser": False})):
            status, reply = self.call(method, path, body, self.boss)
            self.assertEqual(reply["error"], "last_organiser")

    def test_switch_off_frees_places_and_erase_wipes_details(self):
        ann, bob = self.member("Ann Ames"), self.member("Bob Birch")
        trip = self.trip()
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.ok("DELETE", f"/members/{ann[0]}")
        self.assertEqual(self.call("GET", "/trips", session=ann[2])[0], 401)
        self.assertEqual(self.show(trip, bob)["me"], {"status": "going"})
        self.ok("POST", f"/members/{ann[0]}/erase")
        self.assertNotIn("Ann", json.dumps(self.ok("GET", "/export")))
        self.assertNotIn("ann@", json.dumps(self.ok("GET", "/log")))

    def test_email_is_unique_ignoring_case_and_spaces(self):
        self.member("Ann Ames")
        status, reply = self.call("POST", "/members",
                                  {"email": " ANN@Example.org", "name": "Other"}, self.boss)
        self.assertEqual(reply["error"], "email_taken")


class Moving(ServerCase):
    def test_export_loads_into_a_new_server_without_resending(self):
        ann = self.member("Ann Ames")
        trip = self.trip()
        self.signup(trip, ann)
        self.clock("2027-04-29T09:00:00Z")
        self.eventually(lambda: self.mail("reminder"))
        before = self.ok("GET", "/export")
        path = os.path.join(self.dir, "export.json")
        with open(path, "w") as handle:
            json.dump(before, handle)
        self.stop()
        self.data = os.path.join(self.dir, "new")
        os.makedirs(self.data)
        self.clock("2027-04-29T09:00:00Z")
        self.start(IMPORT_FILE=path)
        self.assertEqual(self.mail(), [])
        self.boss = self.login(BOSS)
        self.assertEqual(self.ok("GET", "/export"), before)


class BrokenMail(ServerCase):
    def test_action_succeeds_and_failure_is_listed_then_given_up(self):
        ann = self.member("Ann Ames")
        trip = self.trip()
        self.stop()
        with open(os.path.join(self.dir, "broken_sender.py"), "w") as handle:
            handle.write("def send(message):\n    raise OSError('mail is down')\n")
        sys.path.insert(0, self.dir)
        self.addCleanup(sys.path.remove, self.dir)
        self.start(MAIL_SENDER="broken_sender")
        self.assertEqual(self.signup(trip, ann), {"status": "going"})
        failures = lambda: self.ok("GET", "/mail/failures")["failures"]
        self.eventually(failures)
        self.assertFalse(failures()[0]["gave_up"])
        self.clock("2027-04-02T13:00:00Z")
        self.eventually(lambda: failures()[0]["gave_up"])


class HeaderAuth(ServerCase):
    def setUp(self):
        self.env = {}
        super().setUp()
        self.stop()
        self.start(AUTH="header")

    def test_header_identifies_current_members_only(self):
        self.assertEqual(self.call("GET", "/trips", headers={"X-Member-Email": BOSS})[0], 200)
        self.assertEqual(self.call("GET", "/trips", headers={"X-Member-Email": "x@y.z"})[0], 401)
        self.assertEqual(self.call("GET", "/trips", session=self.boss)[0], 401)


class Templates(unittest.TestCase):
    def test_every_shipped_template_is_usable(self):
        for kind in wording.STANDARD:
            wording.read_template(os.path.join(ROOT, "templates", f"{kind}.txt"), kind)


if __name__ == "__main__":
    unittest.main()
