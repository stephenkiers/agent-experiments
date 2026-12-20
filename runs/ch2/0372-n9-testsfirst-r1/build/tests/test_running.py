import json
import os
import socket
import subprocess
import sys
import time
import unittest
import urllib.request

from tests.support import ClubTest, ORGANISER, ROOT


class MailSending(ClubTest):
    def test_a_broken_template_falls_back_to_the_original_wording(self):
        from club import templates
        folder = os.path.join(self.tmp, "templates")
        os.makedirs(folder)
        with open(os.path.join(folder, "welcome.txt"), "w") as f:
            f.write("Subject: Hi {nonsense}\n\nBroken")
        subject, body = templates.render("welcome", {"member_name": "Ann"}, self.data, folder)
        self.assertIn("Ann", body)
        self.assertNotIn("nonsense", subject)
        with open(os.path.join(self.data, "errors.log")) as f:
            self.assertIn("welcome", f.read())

    def test_every_kind_has_wording_the_secretary_can_edit(self):
        from club import templates
        for kind in templates.KINDS:
            with open(os.path.join(ROOT, "templates", kind + ".txt")) as f:
                self.assertTrue(f.read().startswith("Subject: "), kind)

    def test_a_failing_mail_service_does_not_lose_the_sign_up(self):
        a = self.member("Ann")
        t = self.trip()
        with open(os.path.join(self.tmp, "broken_mail.py"), "w") as f:
            f.write("def send(message):\n    raise OSError('mail is down')\n")
        sys.path.insert(0, self.tmp)
        self.addCleanup(sys.path.remove, self.tmp)
        self.app.stop()
        self.boot(mail_sender="broken_mail")
        self.assertEqual(self.signup(t, a), {"status": "going"})
        self.app.mailer.flush()
        [failure] = self.ok("GET", "/mail/failures", session=self.org)["failures"]
        self.assertEqual((failure["to"], failure["kind"], failure["retrying"]), (a.email, "signed_up", True))
        self.at("2027-04-02T13:00:00Z")
        self.app.mailer.flush()
        [failure] = self.ok("GET", "/mail/failures", session=self.org)["failures"]
        self.assertFalse(failure["retrying"])


class StaleMail(ClubTest):
    def test_an_unsent_reminder_is_dropped_if_the_trip_is_cancelled(self):
        a = self.member("Ann")
        t = self.trip()
        self.signup(t, a)
        with open(os.path.join(self.tmp, "stale_mail.py"), "w") as f:
            f.write("down = [True]\nsent = []\ndef send(m):\n"
                    "    if down[0]: raise OSError('down')\n    sent.append(m['kind'])\n")
        sys.path.insert(0, self.tmp)
        self.addCleanup(sys.path.remove, self.tmp)
        self.app.stop()
        self.boot(mail_sender="stale_mail")
        self.at("2027-04-29T08:00:00Z")
        self.app.mailer.flush()
        self.ok("POST", f"/trips/{t}/cancel", {}, self.org)
        import stale_mail
        stale_mail.down[0] = False
        self.at("2027-04-29T10:00:00Z")
        self.app.mailer.flush()
        self.assertEqual(stale_mail.sent, ["trip_cancelled"])

    def test_line_breaks_never_reach_a_subject(self):
        a = self.member("Ann")
        t = self.trip(title="Peak\nwalk")
        self.signup(t, a)
        self.assertEqual(self.mail(a.email, "signed_up")[0]["subject"], "You're going: Peak walk")


class Starting(ClubTest):
    def test_health(self):
        self.ok("GET", "/health")

    def test_a_mistake_in_the_settings_stops_the_start(self):
        self.config(reminder_hour=25)
        with self.assertRaisesRegex(Exception, "reminder_hour"):
            self.boot()

    def test_loading_members_from_csv(self):
        path = os.path.join(self.tmp, "members.csv")
        with open(path, "w") as f:
            f.write(f"name,email,phone\nPat Lee,pat@club.example,0711\nOlive,{ORGANISER.upper()},1\n")
        self.clear_mail()
        subprocess.run([sys.executable, os.path.join(ROOT, "import_members.py"), path],
                       env={**os.environ, "DATA_DIR": self.data}, check=True, capture_output=True)
        names = [m["name"] for m in self.ok("GET", "/members", session=self.org)["members"]]
        self.assertEqual(sorted(names), ["Organiser", "Pat Lee"])
        self.assertEqual(self.mail(), [])


class RealServer(unittest.TestCase):
    def test_python_server_py_listens_on_port(self):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", 0))
            except PermissionError:
                self.skipTest("this machine does not allow listening on a port")
            port = s.getsockname()[1]
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, "PORT": str(port), "DATA_DIR": os.path.join(tmp, "d"),
                   "ORGANISER_EMAIL": ORGANISER}
            process = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env)
            try:
                for _ in range(100):
                    try:
                        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health") as reply:
                            self.assertEqual(reply.status, 200)
                            break
                    except OSError:
                        time.sleep(0.05)
                else:
                    self.fail("server did not become ready")
            finally:
                process.terminate()
                process.wait()
