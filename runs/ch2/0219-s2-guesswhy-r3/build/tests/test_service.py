"""End-to-end tests: start the real server and talk to it over HTTP. Run: python3 -m unittest"""
import glob
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from club import trips  # noqa: E402
from club.core import Club  # noqa: E402
from club.http import handle  # noqa: E402
from club.members import create_first_organiser  # noqa: E402

BOSS = "boss@example.com"


class ServiceCase(unittest.TestCase):
    """Drives the real request handler and scheduler step in-process (no sockets needed)."""
    now = "2027-05-01T08:00:00Z"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = self.tmp.name
        self.set_clock(self.now)
        self.start()
        self.boss = self.login(BOSS)

    def start(self):
        """Start (or restart) the service on the same data folder."""
        self.club = Club(self.data, BOSS, os.path.join(ROOT, "templates"))
        create_first_organiser(self.club, BOSS)
        self.club.mark()
        self.club.commit()

    def tick(self):
        """What the background scheduler does every half second."""
        with self.club.lock:
            trips.send_all_due_reminders(self.club)
            self.club.commit()

    def tearDown(self):
        self.tmp.cleanup()

    def set_clock(self, text):
        with open(os.path.join(self.data, "now.txt"), "w") as f:
            f.write(text)

    def call(self, method, path, body=None, session=None):
        headers = {"Authorization": "Bearer " + session} if session else {}
        status, payload = handle(self.club, method, path, headers, json.dumps(body or {}))
        return status, json.loads(json.dumps(payload))

    def mails(self, **match):
        out = []
        for path in sorted(glob.glob(os.path.join(self.data, "outbox", "*.json"))):
            with open(path) as f:
                mail = json.load(f)
            if all(mail.get(k) == v for k, v in match.items()):
                out.append(mail)
        return out

    def login(self, email):
        self.call("POST", "/login/request", {"email": email})
        link = self.mails(to=email, kind="login")[-1]["body"]
        token = link.split("token=")[1].split()[0]
        status, reply = self.call("POST", "/login", {"token": token})
        self.assertEqual(status, 200)
        return reply["session"]

    def member(self, name, email=None):
        email = email or f"{name.lower().replace(' ', '.')}@example.com"
        status, reply = self.call("POST", "/members",
                                  {"email": email, "name": name, "phone": "0700 " + name}, self.boss)
        self.assertEqual(status, 201)
        return reply["id"], self.login(email)

    def trip(self, places=2, starts="2027-05-20T08:00:00Z"):
        status, reply = self.call("POST", "/trips",
                                  {"title": "Ridge walk", "starts_at": starts, "places": places}, self.boss)
        self.assertEqual(status, 201)
        return reply["id"]

    def signup(self, trip, session, **body):
        return self.call("POST", f"/trips/{trip}/signup", body, session)

    def organiser_view(self, trip):
        return self.call("GET", f"/trips/{trip}", session=self.boss)[1]


class Tests(ServiceCase):
    def test_waiting_list_promotes_in_order_with_email(self):
        t = self.trip(places=1)
        (_, a), (_, b), (_, c) = self.member("Ann A"), self.member("Bob B"), self.member("Cy C")
        self.assertEqual(self.signup(t, a)[1], {"status": "going"})
        self.assertEqual(self.signup(t, b)[1], {"status": "waiting", "position": 1})
        self.assertEqual(self.signup(t, c)[1], {"status": "waiting", "position": 2})
        self.assertEqual(self.signup(t, b)[1], {"status": "waiting", "position": 1})  # repeat is harmless
        self.call("POST", f"/trips/{t}/dropout", {}, a)
        self.assertEqual(self.mails(to="bob.b@example.com", kind="promoted").__len__(), 1)
        view = self.organiser_view(t)
        self.assertEqual([p["name"] for p in view["going"]], ["Bob B"])
        self.assertEqual(view["waiting"][0]["name"], "Cy C")

    def test_guest_passed_over_keeps_position(self):
        t = self.trip(places=2)
        (_, a), (_, b), (_, c) = self.member("Ann A"), self.member("Bob B"), self.member("Cy C")
        self.signup(t, a)
        self.signup(t, b)
        self.assertEqual(self.signup(t, c, guest_name="Pat")[1]["status"], "waiting")
        d_id, d = self.member("Di D")
        self.assertEqual(self.signup(t, d)[1]["position"], 2)
        self.call("POST", f"/trips/{t}/dropout", {}, a)  # one place: Cy needs two, Di fits
        self.assertEqual(self.organiser_view(t)["waiting"][0]["name"], "Cy C")
        self.assertEqual(self.signup(t, d)[1], {"status": "going"})
        self.call("POST", f"/trips/{t}/dropout", {}, b)  # one free: Cy still needs two
        self.assertEqual(self.organiser_view(t)["waiting"][0]["name"], "Cy C")
        self.call("POST", f"/trips/{t}/dropout", {}, d)  # two free: Cy and guest move up
        self.assertEqual(self.signup(t, c)[1], {"status": "going"})

    def test_member_view_hides_names_and_phones(self):
        t = self.trip(places=3)
        (_, a), (_, b) = self.member("Mary O'Neil"), self.member("Bob Smith Jones")
        self.signup(t, a)
        self.signup(t, b, guest_name="Secret Guest")
        self.assertEqual(self.call("GET", f"/trips/{t}", session=a)[1]["going"], ["Bob J. + guest"])
        _, c = self.member("Cy C")
        view = self.call("GET", f"/trips/{t}", session=c)[1]
        self.assertNotIn("going", view)
        self.assertEqual(view["places_taken"], 3)
        self.assertNotIn("Secret", json.dumps(self.call("GET", f"/trips/{t}", session=a)[1]))

    def test_late_window_requires_accept(self):
        t = self.trip(places=1, starts="2027-05-01T20:00:00Z")
        (_, a), (_, b) = self.member("Ann A"), self.member("Bob B")
        self.signup(t, a)
        self.signup(t, b)
        self.call("POST", f"/trips/{t}/dropout", {}, a)
        self.assertEqual(self.organiser_view(t)["going"], [])
        self.assertEqual(len(self.mails(to="bob.b@example.com", kind="place_free")), 1)
        self.assertEqual(self.call("POST", f"/trips/{t}/accept", {}, b)[1], {"status": "going"})
        self.assertEqual(self.call("POST", f"/trips/{t}/accept", {}, b)[0], 409)

    def test_reminder_sent_once_at_09_club_time_without_a_request(self):
        t = self.trip(places=2, starts="2027-05-10T08:00:00Z")  # BST: reminder 2027-05-08 08:00Z
        _, a = self.member("Ann A")
        self.signup(t, a)
        self.set_clock("2027-05-08T07:59:00Z")
        self.tick()
        self.assertEqual(self.mails(kind="reminder"), [])
        self.set_clock("2027-05-08T08:00:00Z")
        self.tick()
        self.assertEqual(len(self.mails(kind="reminder", to="ann.a@example.com")), 1)
        self.tick()
        self.assertEqual(len(self.mails(kind="reminder")), 1)

    def test_late_signup_gets_reminder_immediately_and_started_trip_refused(self):
        t = self.trip(places=2, starts="2027-05-02T12:00:00Z")
        _, a = self.member("Ann A")
        self.signup(t, a)
        self.assertEqual(len(self.mails(kind="reminder")), 1)
        self.set_clock("2027-05-02T12:00:00Z")
        status, reply = self.signup(t, a)
        self.assertEqual(status, 409)
        self.assertIn("started", reply["error"])

    def test_login_is_private_and_limited(self):
        replies = [self.call("POST", "/login/request", {"email": e})
                   for e in ("nobody@example.com", BOSS.upper() + " ")]
        self.assertEqual(replies[0], replies[1])
        for _ in range(5):
            self.call("POST", "/login/request", {"email": BOSS})
        self.assertEqual(len(self.mails(to=BOSS, kind="login")), 3)  # the first helper call plus two
        self.assertEqual(self.mails(to="nobody@example.com"), [])

    def test_removed_member_is_switched_off_and_place_passed_on(self):
        t = self.trip(places=1)
        (a_id, a), (_, b) = self.member("Ann A"), self.member("Bob B")
        self.signup(t, a)
        self.signup(t, b)
        self.assertEqual(self.call("DELETE", f"/members/{a_id}", session=self.boss)[0], 200)
        self.assertEqual(self.call("GET", "/trips", session=a)[0], 401)
        self.assertEqual(self.organiser_view(t)["going"][0]["name"], "Bob B")
        self.call("POST", "/login/request", {"email": "ann.a@example.com"})
        self.assertEqual(self.mails(to="ann.a@example.com", kind="login").__len__(), 1)  # only the earlier one
        self.assertEqual(self.call("POST", "/members", {"email": "ANN.A@example.com", "name": "Ann A2",
                                                        "phone": "1"}, self.boss)[1]["id"], a_id)
        self.assertEqual(self.call("POST", "/members", {"email": "bob.b@example.com", "name": "x",
                                                        "phone": "1"}, self.boss)[0], 409)

    def test_cannot_remove_last_organiser_and_members_cannot_organise(self):
        status, _ = self.call("DELETE", "/members/1", session=self.boss)
        self.assertEqual(status, 409)
        _, a = self.member("Ann A")
        self.assertEqual(self.call("POST", "/trips", {}, a)[0], 403)
        t = self.trip()
        self.assertEqual(self.signup(t, a, member_id=1)[0], 403)

    def test_cancel_edit_and_log(self):
        t = self.trip(places=1)
        (_, a), (_, b) = self.member("Ann A"), self.member("Bob B")
        self.signup(t, a)
        self.signup(t, b)
        self.assertEqual(self.call("PATCH", f"/trips/{t}", {"places": 0}, self.boss)[0], 400)
        self.assertEqual(self.call("POST", f"/trips/{t}/cancel", {"reason": "storm"}, self.boss)[0], 200)
        self.assertEqual(self.call("POST", f"/trips/{t}/cancel", {}, self.boss)[0], 409)
        self.assertEqual(len(self.mails(kind="cancelled")), 2)
        self.assertIn("storm", self.mails(kind="cancelled")[0]["body"])
        self.assertTrue(self.call("GET", "/trips", session=a)[1]["trips"][0]["cancelled"])
        actions = [e["action"] for e in self.call("GET", "/log", session=self.boss)[1]["log"]]
        self.assertIn("signup", actions)
        self.assertIn("trip_cancelled", actions)

    def test_lowering_places_keeps_everyone_and_blocks_new_signups(self):
        t = self.trip(places=2)
        (_, a), (_, b), (_, c) = self.member("Ann A"), self.member("Bob B"), self.member("Cy C")
        self.signup(t, a)
        self.signup(t, b)
        self.call("PATCH", f"/trips/{t}", {"places": 1}, self.boss)
        self.assertEqual(len(self.organiser_view(t)["going"]), 2)
        self.assertEqual(self.signup(t, c)[1]["status"], "waiting")
        self.call("POST", f"/trips/{t}/dropout", {}, a)
        self.assertEqual(len(self.organiser_view(t)["going"]), 1)  # still full, c not promoted

    def test_restart_keeps_data_and_sends_missed_reminder_once(self):
        t = self.trip(places=2, starts="2027-05-10T08:00:00Z")
        _, a = self.member("Ann A")
        self.signup(t, a)
        self.set_clock("2027-05-09T00:00:00Z")
        self.start()  # restart
        self.tick()
        self.tick()
        self.assertEqual(len(self.mails(kind="reminder")), 1)
        self.assertEqual(len(self.call("GET", "/trips", session=a)[1]["trips"]), 1)


if __name__ == "__main__":
    unittest.main()


class MailTests(ServiceCase):
    def test_failed_mail_is_listed_and_retried(self):
        t = self.trip()
        _, a = self.member("Ann A")
        outbox = os.path.join(self.data, "outbox")
        os.rename(outbox, outbox + ".real")
        open(outbox, "w").close()  # a file where the folder should be: every send fails
        self.assertEqual(self.signup(t, a)[1], {"status": "going"})  # the action still goes through
        self.assertEqual(len(self.call("GET", "/mail/failures", session=self.boss)[1]["failures"]), 1)
        os.remove(outbox)
        self.set_clock("2027-05-01T08:11:00Z")
        self.tick()
        self.assertEqual(self.call("GET", "/mail/failures", session=self.boss)[1]["failures"], [])
        self.assertEqual(len(self.mails(kind="signed_up")), 1)

    def test_broken_template_falls_back_and_reply_to_is_contacts(self):
        templates = os.path.join(self.data, "tpl")
        os.makedirs(templates)
        with open(os.path.join(templates, "signed_up.txt"), "w") as f:
            f.write("no subject line here")
        self.club.mailer.templates_dir = templates
        t = self.trip()
        _, a = self.member("Ann A")
        self.signup(t, a)
        mail = self.mails(kind="signed_up")[0]
        self.assertIn("Ridge walk", mail["subject"])
        self.assertEqual(mail["reply_to"], [BOSS])

    def test_times_are_club_time(self):
        t = self.trip(starts="2027-07-01T08:30:00Z")  # BST: 09:30
        _, a = self.member("Ann A")
        self.signup(t, a)
        self.assertIn("09:30", self.mails(kind="signed_up")[0]["body"])


if __name__ == "__main__":
    unittest.main()
