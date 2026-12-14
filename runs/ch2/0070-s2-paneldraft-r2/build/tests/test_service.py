import io
import json
import os
import shutil
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from club.app import App  # noqa: E402
from club.web import Handler  # noqa: E402

BOSS = "boss@club.example"


class ServiceCase(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        self.clock("2027-05-01T08:00:00Z")
        self.start()
        self.boss = self.login(BOSS)

    def start(self, **kwargs):
        self.app = App(self.dir, BOSS, **kwargs)
        self.addCleanup(self.app.stop)

    def clock(self, when):
        with open(os.path.join(self.dir, "now.txt"), "w") as f:
            f.write(when)

    def call(self, method, path, who=None, body=None, expect=None):
        auth = f"Bearer {who['session']}" if who else None
        status, reply = self.app.handle(method, path, auth, body or {})
        if expect is None:
            self.assertLess(status, 300, reply)
        else:
            self.assertEqual(status, expect, reply)
        return reply

    def outbox(self, kind=None, to=None):
        folder = os.path.join(self.dir, "outbox")
        mails = []
        for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                m = json.load(f)
            if kind in (None, m["kind"]) and to in (None, m["to"]):
                mails.append(m)
        return mails

    def login(self, email):
        self.call("POST", "/login/request", body={"email": email})
        token = self.outbox("login", email)[-1]["body"].split("?token=")[1].split()[0]
        return self.call("POST", "/login", body={"token": token})

    def member(self, name, organiser=False):
        email = name.split()[0].lower() + "@club.example"
        self.call("POST", "/members", self.boss, {
            "email": email, "name": name, "phone": "07700 " + name, "organiser": organiser})
        user = self.login(email)
        user.update(email=email, id=user["member_id"])
        return user

    def trip(self, places, starts="2027-05-10T09:00:00Z"):
        return self.call("POST", "/trips", self.boss,
                         {"title": "Peak walk", "starts_at": starts, "places": places})["id"]

    def signup(self, trip, user, **body):
        return self.call("POST", f"/trips/{trip}/signup", user, body)

    def drop(self, trip, user):
        self.call("POST", f"/trips/{trip}/dropout", user)

    def view(self, trip, user=None):
        return self.call("GET", f"/trips/{trip}", user or self.boss)


class Places(ServiceCase):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = (self.member(n) for n in ("Ann Ash", "Bob Bee", "Cat Cole"))

    def test_first_waiting_is_promoted(self):
        t = self.trip(1)
        self.assertEqual(self.signup(t, self.ann), {"status": "going"})
        self.assertEqual(self.signup(t, self.bob), {"status": "waiting", "position": 1})
        self.assertEqual(self.signup(t, self.cat), {"status": "waiting", "position": 2})
        self.drop(t, self.ann)
        self.assertEqual(self.view(t, self.bob)["my_status"], "going")
        self.assertEqual(self.view(t, self.cat)["my_position"], 1)
        self.assertEqual(len(self.outbox("promoted", self.bob["email"])), 1)
        self.assertEqual(self.outbox("organiser_alert"), [])

    def test_pair_is_passed_over_but_stays_first(self):
        t = self.trip(2)
        self.signup(t, self.ann)
        self.signup(t, self.boss)
        self.signup(t, self.bob, guest_name="Gil")
        self.signup(t, self.cat)
        self.drop(t, self.ann)
        self.assertEqual(self.view(t, self.cat)["my_status"], "going")
        self.assertEqual(self.view(t, self.bob)["my_position"], 1)
        self.drop(t, self.cat)
        self.drop(t, self.boss)
        self.assertEqual(self.view(t, self.bob)["my_status"], "going")
        self.assertEqual(self.view(t)["places_taken"], 2)

    def test_solo_can_take_a_place_a_waiting_pair_cannot_use(self):
        t = self.trip(2)
        self.signup(t, self.ann)
        self.assertEqual(self.signup(t, self.bob, guest_name="Gil")["status"], "waiting")
        self.assertEqual(self.signup(t, self.cat)["status"], "going")

    def test_guest_refused_when_full_and_removal_frees_the_place(self):
        t = self.trip(2)
        self.signup(t, self.ann, guest_name="Gil")
        self.signup(t, self.bob)
        self.signup(t, self.ann, guest_name="Gus")
        self.assertEqual(self.view(t, self.ann)["my_guests"], ["Gus"])
        self.signup(t, self.ann, guest_name=None)
        self.assertEqual(self.view(t, self.bob)["my_status"], "going")
        self.call("POST", f"/trips/{t}/signup", self.ann, {"guest_name": "Gil"}, expect=409)
        self.assertEqual(self.view(t, self.ann)["my_status"], "going")

    def test_late_window_needs_accept(self):
        t = self.trip(1)
        for user in (self.ann, self.bob, self.cat):
            self.signup(t, user)
        self.clock("2027-05-09T10:00:00Z")
        self.drop(t, self.ann)
        self.assertEqual(self.view(t)["places_taken"], 0)
        self.assertEqual(len(self.outbox("place_free")), 2)
        self.assertEqual(len(self.outbox("organiser_alert", BOSS)), 1)
        # A newcomer cannot jump the queue.
        dan = self.member("Dan Dee")
        self.assertEqual(self.signup(t, dan), {"status": "waiting", "position": 3})
        self.call("POST", f"/trips/{t}/accept", self.cat)
        self.call("POST", f"/trips/{t}/accept", self.bob, expect=409)
        # Accepting within two days of the trip brings the reminder at once.
        self.assertEqual(len(self.outbox("reminder", self.cat["email"])), 1)

    def test_over_limit_and_reducing_places(self):
        t = self.trip(2)
        self.signup(t, self.ann)
        self.signup(t, self.bob)
        self.call("PATCH", f"/trips/{t}", self.boss, {"places": 1})
        self.assertEqual(self.view(t)["places_taken"], 2)
        self.assertEqual(self.signup(t, self.boss, member_id=self.cat["id"])["status"], "waiting")
        self.drop(t, self.ann)
        self.assertEqual(self.view(t, self.cat)["my_status"], "waiting")
        self.call("POST", f"/trips/{t}/signup", self.cat, {"over_limit": True}, expect=403)
        self.signup(t, self.boss, member_id=self.cat["id"], over_limit=True)
        self.assertEqual(self.view(t)["places_taken"], 2)

    def test_started_and_cancelled_trips_are_closed(self):
        t, other = self.trip(2), self.trip(2, "2027-06-01T09:00:00Z")
        self.signup(t, self.ann)
        self.signup(other, self.ann)
        self.call("POST", f"/trips/{other}/cancel", self.boss)
        self.assertEqual(len(self.outbox("cancelled", self.ann["email"])), 1)
        self.clock("2027-05-10T09:00:00Z")
        for trip in (t, other):
            self.call("POST", f"/trips/{trip}/dropout", self.ann, expect=409)
        listed = self.call("GET", "/trips", self.ann)["trips"]
        self.assertEqual([(x["id"], x["cancelled"]) for x in listed], [(other, True)])
        self.assertEqual(len(self.call("GET", "/trips?past=true", self.ann)["trips"]), 2)


class PrivacyAndMembers(ServiceCase):
    def test_who_sees_what(self):
        ann, bob, cat = (self.member(n) for n in ("Ann Ash", "Bob Bee", "Cat Cole"))
        t = self.trip(3)
        self.signup(t, ann)
        self.signup(t, bob, guest_name="Gil Secret")
        self.assertEqual(self.view(t, ann)["going"], ["Bob B. + guest"])
        outsider = self.view(t, cat)
        self.assertNotIn("going", outsider)
        self.assertEqual(outsider["places_taken"], 3)
        self.assertEqual(self.view(t)["going"][1]["phone"], "07700 Bob Bee")
        for path in ("/log", "/members", "/mail/failures"):
            self.call("GET", path, ann, expect=403)
        self.call("POST", f"/trips/{t}/dropout", ann, {"member_id": bob["id"]}, expect=403)

    def test_removal_and_readding(self):
        ann, bob = self.member("Ann Ash"), self.member("Bob Bee")
        t = self.trip(1)
        self.signup(t, ann)
        self.signup(t, bob)
        before = len(self.outbox(to=ann["email"]))
        self.call("DELETE", f"/members/{ann['id']}", self.boss)
        self.assertEqual(len(self.outbox(to=ann["email"])), before)
        self.assertEqual(self.view(t, bob)["my_status"], "going")
        self.call("GET", "/trips", ann, expect=401)
        again = self.call("POST", "/members", self.boss,
                          {"email": " ANN@club.example ", "name": "Ann Ash"})
        self.assertEqual(again["id"], ann["id"])
        self.call("POST", "/members", self.boss,
                  {"email": "a nn@CLUB.example", "name": "Ann"}, expect=409)
        self.call("DELETE", f"/members/{self.boss['member_id']}", self.boss, expect=409)

    def test_login_limit_and_expiry(self):
        for _ in range(5):
            self.call("POST", "/login/request", body={"email": BOSS})
        self.assertEqual(len(self.outbox("login")), 3)
        self.call("POST", "/login/request", body={"email": "stranger@example.org"})
        self.assertEqual(len(self.outbox("login")), 3)
        token = self.outbox("login")[-1]["body"].split("?token=")[1].split()[0]
        self.clock("2027-05-07T08:00:00Z")
        self.call("POST", "/login", body={"token": token})
        self.clock("2027-05-08T08:00:00Z")
        self.call("POST", "/login", body={"token": token}, expect=401)

    def test_names_may_hold_unusual_spaces(self):
        self.call("POST", "/members", self.boss,
                  {"email": "zo@club.example", "name": "Zo\u00eb\u00a0Ng"})

    def test_bad_input_is_refused(self):
        for body in ({}, {"title": "x\ny", "starts_at": "2027-06-01T09:00:00Z", "places": 2},
                     {"title": "x", "starts_at": "soon", "places": 2},
                     {"title": "x", "starts_at": "2027-04-01T09:00:00Z", "places": 2},
                     {"title": "x", "starts_at": "2027-06-01T09:00:00Z", "places": True}):
            self.call("POST", "/trips", self.boss, body, expect=400)


class Reminders(ServiceCase):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Ash")
        self.t = self.trip(2)
        self.signup(self.t, self.ann)

    def reminders(self):
        self.app.tick()
        return self.outbox("reminder")

    def test_sent_once_at_nine_local_even_across_a_restart(self):
        self.clock("2027-05-08T07:59:59Z")  # 09:00 in London is 08:00 UTC in May
        self.assertEqual(self.reminders(), [])
        self.clock("2027-05-08T08:00:00Z")
        self.assertEqual(len(self.reminders()), 1)
        self.app.stop()
        self.start()
        (reminder,) = self.reminders()
        self.assertIn("10 May 2027 at 10:00", reminder["body"])
        self.assertEqual(reminder["reply_to"], [BOSS])

    def test_moved_trip_is_reminded_again(self):
        self.clock("2027-05-08T08:00:00Z")
        self.reminders()
        self.call("PATCH", f"/trips/{self.t}", self.boss, {"starts_at": "2027-05-20T09:00:00Z"})
        self.assertEqual(len(self.reminders()), 1)
        self.assertEqual(len(self.outbox("changed")), 1)
        self.clock("2027-05-18T08:00:00Z")
        self.assertEqual(len(self.reminders()), 2)

    def test_worker_thread_sends_without_a_request(self):
        self.app.start()
        self.clock("2027-05-08T08:00:00Z")
        deadline = time.time() + 2
        while not self.outbox("reminder") and time.time() < deadline:
            time.sleep(0.05)
        self.assertEqual(len(self.outbox("reminder")), 1)


class MailFailure(ServiceCase):
    def test_action_stands_and_mail_is_retried(self):
        ann = self.member("Ann Ash")
        t = self.trip(2)
        working = self.app.delivery.sender

        def broken(message, data_dir):
            raise OSError("mail is down")

        self.app.delivery.sender = broken
        self.assertEqual(self.signup(t, ann), {"status": "going"})
        (failure,) = self.call("GET", "/mail/failures", self.boss)["failures"]
        self.assertTrue(failure["retrying"])
        self.assertNotIn("body", failure)
        self.app.delivery.sender = working
        self.clock("2027-05-01T08:02:00Z")
        self.app.tick()
        self.assertEqual(len(self.outbox("confirmation")), 1)
        self.assertEqual(self.call("GET", "/mail/failures", self.boss)["failures"], [])

    def test_gives_up_after_a_day(self):
        def broken(message, data_dir):
            raise OSError("mail is down")

        self.app.delivery.sender = broken
        self.call("POST", "/login/request", body={"email": BOSS})
        self.clock("2027-05-02T08:00:00Z")
        self.app.tick()
        (failure,) = self.call("GET", "/mail/failures", self.boss)["failures"]
        self.assertFalse(failure["retrying"])


class Http(ServiceCase):
    """Drive the request handler with bytes in memory instead of a socket."""

    def request(self, raw):
        output = io.BytesIO()
        handler = Handler.__new__(Handler)
        handler.rfile, handler.wfile = io.BytesIO(raw), output
        handler.server = type("S", (), {"app": self.app})()
        handler.client_address = ("127.0.0.1", 0)
        handler.handle_one_request()
        head, _, body = output.getvalue().partition(b"\r\n\r\n")
        return int(head.split()[1]), json.loads(body)

    def test_replies_are_json(self):
        self.assertEqual(self.request(b"GET /health HTTP/1.1\r\n\r\n")[0], 200)
        self.assertEqual(self.request(b"GET /trips HTTP/1.1\r\n\r\n")[0], 401)
        self.assertEqual(self.request(b"BREW /trips HTTP/1.1\r\n\r\n")[0], 501)
        self.assertEqual(self.request(b"GET /nope HTTP/1.1\r\n\r\n")[0], 404)
        bad = b"POST /login HTTP/1.1\r\nContent-Length: 3\r\n\r\n[1]"
        self.assertEqual(self.request(bad)[0], 400)
        auth = f"Authorization: Bearer {self.boss['session']}".encode()
        status, reply = self.request(b"GET /trips HTTP/1.1\r\n" + auth + b"\r\n\r\n")
        self.assertEqual((status, reply), (200, {"trips": []}))


if __name__ == "__main__":
    unittest.main()
