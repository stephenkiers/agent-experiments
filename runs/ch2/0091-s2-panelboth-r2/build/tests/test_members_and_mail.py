import json
import os
import shutil
import unittest

from support import ORGANISER, ROOT, ClubTest  # noqa: I001

from club import wording


class Members(ClubTest):
    def test_login_replies_alike_and_is_limited(self):
        known = self.server.call("POST", "/login/request", {"email": " Olive@Example.org "})
        unknown = self.server.call("POST", "/login/request", {"email": "who@example.org"})
        self.assertEqual(known, unknown)
        for _ in range(5):
            self.server.call("POST", "/login/request", {"email": ORGANISER})
        self.assertEqual(len(self.server.outbox("login")), 3)

    def test_duplicates_removal_re_adding_and_erasure(self):
        ann, email, session = self.member("Ann Ames")
        bob = self.member("Bob Brown")
        self.refused(409, "duplicate_email", "POST", "/members",
                     {"email": "ANN@example.org", "name": "Other"})
        trip = self.trip()
        self.signup(trip, (ann, email, session))
        self.signup(trip, bob)
        sent = len(self.server.outbox(to=email))
        self.ok("DELETE", f"/members/{ann}")
        self.ok("GET", "/trips", session=session, status=401)
        self.assertEqual(self.show(trip, bob)["me"], {"status": "going"})
        self.assertEqual(len(self.server.outbox(to=email)), sent)
        again = self.ok("POST", "/members", {"email": email, "name": "Ann Ames"}, status=201)
        self.assertEqual(again["id"], ann)
        self.ok("DELETE", f"/members/{ann}")
        self.ok("POST", f"/members/{ann}/erase")
        record = [m for m in self.ok("GET", "/members")["members"] if m["id"] == ann][0]
        self.assertEqual((record["name"], record["email"]), ("former member", None))
        self.assertNotIn(email, json.dumps(self.ok("GET", "/log")))

    def test_last_organiser_stays(self):
        me = self.ok("GET", "/members")["members"][0]["id"]
        self.refused(409, "last_organiser", "DELETE", f"/members/{me}")
        self.refused(409, "last_organiser", "PATCH", f"/members/{me}", {"organiser": False})

    def test_bad_input_is_refused(self):
        for body in ({"title": "", "starts_at": "2027-06-01T08:00:00Z", "places": 1},
                     {"title": "A", "starts_at": "2020-06-01T08:00:00Z", "places": 1},
                     {"title": "A", "starts_at": "2027-06-01T08:00:00Z", "places": 0},
                     {"title": "A", "starts_at": "soon", "places": 1}):
            self.ok("POST", "/trips", body, status=400)
        self.ok("POST", "/members", {"email": "a@b.c,d@e.f", "name": "Two"}, status=400)
        self.ok("GET", "/trips/999", status=404)

    def test_reworded_and_broken_templates(self):
        path = os.path.join(self.server.data, "templates")
        os.makedirs(path)
        with open(os.path.join(path, "welcome.txt"), "w") as handle:
            handle.write("Subject: Ahoy {name}\n\nWelcome aboard.\n")
        self.member("Ann Ames")
        self.assertEqual(self.server.outbox("welcome")[-1]["subject"], "Ahoy Ann Ames")
        with open(os.path.join(path, "welcome.txt"), "w") as handle:
            handle.write("Subject: Hi {nmae}\n\nOops.\n")
        self.member("Bob Brown")
        self.assertIn("Welcome to", self.server.outbox("welcome")[-1]["subject"])

    def test_export_then_import(self):
        ann = self.member("Ann Ames")
        trip = self.trip()
        self.signup(trip, ann)
        exported = self.ok("GET", "/export")
        source = os.path.join(self.folder, "export.json")
        with open(source, "w") as handle:
            json.dump(exported, handle)
        original, original_log = self.show(trip), self.ok("GET", "/log")
        self.server = self.new_server("moved", IMPORT_FILE=source)
        self.boss = self.server.login(ORGANISER)
        self.assertEqual(self.show(trip), original)
        self.assertEqual(self.ok("GET", "/log"), original_log)

    def test_swappable_sender_failures_and_retry(self):
        module_dir = os.path.join(self.folder, "modules")
        os.makedirs(module_dir)
        flag = os.path.join(module_dir, "up")
        sent = os.path.join(module_dir, "sent")
        with open(os.path.join(module_dir, "fake_mail.py"), "w") as handle:
            handle.write(f"import os\ndef send(message):\n"
                         f"    if not os.path.exists({flag!r}):\n        raise OSError('down')\n"
                         f"    open({sent!r}, 'a').write(message['kind'] + '\\n')\n")
        self.server.stop()
        self.server = self.server_with(MAIL_SENDER="fake_mail", PYTHONPATH=module_dir)
        self.ok("POST", "/members", {"email": "z@example.org", "name": "Zed"}, status=201)
        self.wait_for(lambda: self.ok("GET", "/mail/failures")["failures"])
        open(flag, "w").close()
        self.server.clock("2027-05-01T08:15:00Z")
        self.wait_for(lambda: not self.ok("GET", "/mail/failures")["failures"])
        with open(sent) as handle:
            self.assertEqual(handle.read(), "welcome\n")

    def server_with(self, **env):
        server = self.new_server("data", start=False, **env)
        server.start()
        self.addCleanup(server.stop)
        return server

    def test_bad_setting_stops_the_server(self):
        server = self.new_server("bad", config={"reminder_hour": 25}, start=False)
        with self.assertRaises(RuntimeError):
            server.start()
        with open(os.path.join(server.data, "server.log")) as handle:
            self.assertIn("reminder_hour", handle.read())


class Templates(unittest.TestCase):
    def test_shipped_files_match_the_built_in_originals(self):
        for kind, original in wording.ORIGINALS.items():
            with open(os.path.join(ROOT, "templates", kind + ".txt")) as handle:
                self.assertEqual(handle.read(), original, kind)


if __name__ == "__main__":
    unittest.main()
