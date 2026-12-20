import os
import subprocess
import sys
import tempfile
import unittest

from support import ROOT, ServerTest
from club import mail, main


class Accounts(ServerTest):
    def test_login_link_limit_and_no_hint_about_membership(self):
        for _ in range(5):
            self.assertEqual(self.ok("POST", "/login/request", {"email": " BOSS@example.org "}), {})
        self.assertEqual(self.ok("POST", "/login/request", {"email": "who@example.org"}), {})
        self.assertEqual(len(self.mail("login", "boss@example.org")), 3)  # one of them in setUp
        self.assertEqual(self.mail(to="who@example.org"), [])

    def test_duplicate_address_and_last_organiser(self):
        self.member("Ann A", login=False)
        self.refused("duplicate_email", "POST", "/members",
                     {"email": "ANN @example.org", "name": "Other"}, self.boss)
        me = self.ok("GET", "/me", session=self.boss)["member_id"]
        self.refused("last_organiser", "DELETE", f"/members/{me}", session=self.boss)
        self.refused("last_organiser", "PATCH", f"/members/{me}", {"organiser": False}, self.boss)

    def test_removal_passes_the_place_on_and_logs_out(self):
        trip = self.trip()
        (ann_id, ann), (_, bob) = self.member("Ann A"), self.member("Bob B")
        self.signup(trip, ann)
        self.signup(trip, bob)
        before = len(self.mail(to="ann@example.org"))
        self.ok("DELETE", f"/members/{ann_id}", session=self.boss)
        self.refused("not_logged_in", "GET", "/trips", session=ann)
        self.assertEqual(self.show(trip, bob)["me"], {"status": "going"})
        self.assertEqual(len(self.mail(to="ann@example.org")), before)

    def test_what_members_may_see_and_do(self):
        trip = self.trip(places=4)
        (mary_id, mary), (_, bob), (_, cat) = (self.member(n) for n in ("Mary Owen", "Bob B", "Cat C"))
        self.signup(trip, mary, guest_name="Gus")
        self.signup(trip, bob)
        self.assertEqual(self.show(trip, bob)["going"], [{"name": "Mary O. + guest"}, {"name": "Bob B."}])
        self.assertNotIn("going", self.show(trip, cat))
        self.assertEqual(self.show(trip, self.boss)["going"][0],
                         {"member_id": mary_id, "name": "Mary Owen", "phone": "0700", "guest_name": "Gus"})
        self.ok("PATCH", f"/members/{mary_id}", {"hidden": True}, self.boss)
        self.assertEqual(self.show(trip, bob)["going"], [{"name": "Bob B."}])
        self.refused("not_allowed", "POST", f"/trips/{trip}/signup", {"member_id": mary_id}, bob)
        self.refused("not_allowed", "PATCH", f"/members/{mary_id}", {"name": "X"}, bob)
        self.refused("not_allowed", "GET", "/log", session=bob)

    def test_erasing_wipes_details_but_keeps_history(self):
        trip = self.trip()
        ann_id, ann = self.member("Ann A")
        self.signup(trip, ann)
        self.clock("2027-05-11T08:00:00Z")
        self.ok("POST", f"/members/{ann_id}/erase", session=self.boss)
        self.assertEqual(self.show(trip, self.boss)["going"][0]["name"], "Former member")
        log = self.ok("GET", "/log", session=self.boss)["log"]
        self.assertNotIn("ann@example.org", str(log))
        self.assertIn("signed_up", [entry["action"] for entry in log])

    def test_a_broken_template_still_sends(self):
        broken = os.path.join(self.tmp, "templates")
        os.makedirs(broken)
        with open(os.path.join(broken, "login.txt"), "w") as f:
            f.write("Subject: Hi\n\nThe secretary removed the link.\n")
        self.addCleanup(setattr, mail, "TEMPLATE_DIR", mail.TEMPLATE_DIR)
        mail.TEMPLATE_DIR = broken
        app = main.build(os.path.join(self.tmp, "other"), "boss@example.org")
        self.addCleanup(app.db.close)
        _, body = app.mailer.render("login", {"link": "THE-LINK"})
        self.assertIn("THE-LINK", body)
        with open(os.path.join(app.data_dir, "error.log")) as f:
            self.assertIn("login.txt", f.read())


class BadSettings(unittest.TestCase):
    def test_server_refuses_to_start_and_says_why(self):
        with tempfile.TemporaryDirectory() as data:
            with open(os.path.join(data, "config.json"), "w") as f:
                f.write('{"reminder_hour": 25}')
            env = {**os.environ, "PORT": "8000", "DATA_DIR": data, "ORGANISER_EMAIL": "boss@example.org",
                   "PYTHONDONTWRITEBYTECODE": "1"}
            result = subprocess.run([sys.executable, "server.py"], cwd=ROOT, env=env,
                                    capture_output=True, text=True, timeout=10)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("reminder_hour", result.stderr)


if __name__ == "__main__":
    unittest.main()
