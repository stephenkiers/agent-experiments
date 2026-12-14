import json
import os
import re
import sys
import types

from club.errors import StartupError
from .support import ADMIN, ClubTest


class Service(ClubTest):
    def test_login_rules(self):
        _, _, ann = self.member("Ann Archer")
        self.clock("2027-05-01T10:00:00Z")
        self.clear_mail()
        known = self.call("POST", "/login/request", {"email": " ANN@club.example "})
        unknown = self.call("POST", "/login/request", {"email": "who@club.example"})
        self.assertEqual(known, unknown)
        for _ in range(4):
            self.call("POST", "/login/request", {"email": ann})
        self.assertEqual(len(self.mail()), 3)
        token = self.mail()[0]["body"].split("token=")[1].split()[0]
        self.clock("2027-05-07T10:00:00Z")
        self.call("POST", "/login", {"token": token})
        self.call("POST", "/login", {"token": token})
        self.clock("2027-05-09T10:00:00Z")
        self.call("POST", "/login", {"token": token}, expect=401)

    def test_views(self):
        _, ann, _ = self.member("Ann Archer")
        _, mary, _ = self.member("Mary Jane Oliver")
        _, cy, _ = self.member("Cy Young")
        trip = self.trip(places=2)
        self.post(trip, "signup", ann)
        self.post(trip, "signup", mary)
        self.post(trip, "signup", cy)
        self.assertEqual(self.view(trip, ann)["going"], [{"name": "Mary O."}])
        waiting = self.view(trip, cy)
        self.assertNotIn("going", waiting)
        self.assertNotIn("waiting", waiting)
        self.assertEqual(waiting["me"], {"status": "waiting", "position": 1})
        self.assertEqual(self.view(trip, self.admin)["waiting"][0]["name"], "Cy Young")
        self.assertEqual(waiting["starts_at"], "2027-05-20T09:00:00+01:00")

    def test_organiser_acting_is_logged_and_mailed(self):
        ann_id, ann, ann_at = self.member("Ann Archer")
        _, bob, _ = self.member("Bob Brown")
        trip = self.trip()
        self.post(trip, "signup", bob, {"member_id": ann_id}, expect=403)
        self.clear_mail()
        self.post(trip, "signup", self.admin, {"member_id": ann_id})
        self.assertEqual([(m["to"], m["reply_to"]) for m in self.mail()], [(ann_at, [ADMIN])])
        entry = self.call("GET", "/log", who=self.admin)["log"][-1]
        self.assertEqual((entry["by"], entry["member"], entry["trip_id"]), (ADMIN, ann_at, trip))

    def test_contacts_and_cancel(self):
        _, ann, ann_at = self.member("Ann Archer")
        trip = self.trip()
        self.post(trip, "signup", ann)
        self.call("PATCH", f"/trips/{trip}", {"contacts": []}, self.admin)
        self.clear_mail()
        self.call("POST", f"/trips/{trip}/cancel", {}, self.admin)
        self.assertEqual([(m["to"], m["reply_to"]) for m in self.mail()], [(ann_at, [ADMIN])])
        self.assertTrue(self.call("GET", "/trips", who=ann)["trips"][0]["cancelled"])
        self.post(trip, "dropout", ann, expect=409)

    def test_refusals_are_readable(self):
        _, ann, _ = self.member("Ann Archer")
        replies = [
            self.call("POST", "/trips", {}, ann, expect=403),
            self.call("POST", "/trips", {}, self.admin, expect=400),
            self.call("GET", "/trips/999", who=ann, expect=404),
            self.call("GET", "/nothing", expect=404),
            self.call("PUT", "/trips", expect=405),
            self.call("POST", "/members", {"email": "ANN@club.example", "name": "x"},
                      self.admin, expect=409),
        ]
        for reply in replies:
            self.assertRegex(reply["message"], r"^(\S+ ){3,}\S+\.$")
            self.assertIsNone(re.search(r"\w_\w", reply["message"]))

    def test_export_and_import(self):
        _, ann, _ = self.member("Ann Archer")
        _, bob, _ = self.member("Bob Brown")
        trip = self.trip()
        self.post(trip, "signup", ann)
        self.post(trip, "signup", bob)
        before = self.call("GET", "/export", who=self.admin)
        path = os.path.join(self.data, "export.json")
        self.write("export.json", json.dumps(before))
        self.data = os.path.join(self.data, "second")
        os.mkdir(self.data)
        self.clock("2027-05-01T08:00:00Z")
        self.start(IMPORT_FILE=path)
        self.assertEqual(self.call("GET", "/export", who=self.login(ADMIN)), before)

    def test_failing_sender_keeps_the_signup(self):
        def send(message):
            raise OSError("mail service is down")
        sys.modules["broken_sender"] = types.SimpleNamespace(send=send)
        self.addCleanup(sys.modules.pop, "broken_sender")
        ann_id, _, _ = self.member("Ann Archer")
        trip = self.trip()
        self.start(MAIL_SENDER="broken_sender")
        self.post(trip, "signup", self.admin, {"member_id": ann_id})
        self.assertEqual(self.view(trip, self.admin)["places_taken"], 1)
        failures = self.call("GET", "/mail/failures", who=self.admin)["failures"]
        self.assertEqual([f["kind"] for f in failures], ["signup"])

    def test_bad_settings_stop_the_server(self):
        for text in ("{", '{"timezone": "Mars/Base"}', '{"guest_limit": "1"}', '{"typo": 1}'):
            self.write("config.json", text)
            with self.assertRaises(StartupError):
                self.start()
        self.write("config.json", "{}")
        self.write("bad.json", '{"format": 1}')
        self.data = os.path.join(self.data, "empty")
        with self.assertRaises(StartupError):
            self.start(IMPORT_FILE=os.path.join(self.data, "..", "bad.json"))


class HeaderLogin(ClubTest):
    env = {"AUTH": "header"}

    def setUp(self):
        # No login links here, so skip the usual organiser login.
        self.login = lambda email: None
        super().setUp()

    def test_header_names_the_caller(self):
        status, _ = self.app.handle("GET", "/trips", {"x-member-email": ADMIN.upper()})
        self.assertEqual(status, 200)
        self.call("POST", "/login/request", {"email": ADMIN}, expect=403)
