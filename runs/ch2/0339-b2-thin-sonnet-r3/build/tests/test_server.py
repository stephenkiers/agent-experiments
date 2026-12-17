"""End-to-end tests: send HTTP requests, move the clock, read the outbox.

    python3 -m unittest discover tests
"""

import io
import json
import os
import tempfile
import threading
import time
import unittest

from club.app import App, make_handler

BOSS = "boss@example.org"
START = "2027-05-10T08:00:00Z"          # 09:00 club time, a Monday
EARLY = "2027-05-01T12:00:00Z"
REMINDER_DUE = "2027-05-08T08:00:00Z"   # 09:00 BST two days before
LATE = "2027-05-09T12:00:00Z"
ALERT_DUE = "2027-05-10T02:00:00Z"


class FakeSocket:
    """Feeds one request to the real HTTP handler without opening a port."""

    def __init__(self, request):
        self.input, self.output = io.BytesIO(request), io.BytesIO()

    def makefile(self, *args, **kwargs):
        return self.input

    def sendall(self, data):
        self.output.write(data)

    def settimeout(self, seconds):
        pass


class ServerTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = os.path.join(tmp.name, "data")
        os.makedirs(self.data)
        self.clock(EARLY)
        app = App(self.data, BOSS)
        self.addCleanup(app.db.close)
        self.handler = make_handler(app)
        self.handler.log_message = lambda *args: None
        stop = threading.Event()
        timer = threading.Thread(target=app.run_timer, args=(stop,))
        timer.start()
        self.addCleanup(timer.join)
        self.addCleanup(stop.set)
        self.boss = self.login(BOSS)

    # ---- helpers ---------------------------------------------------------

    def clock(self, when):
        with open(os.path.join(self.data, "now.txt"), "w") as f:
            f.write(when)

    def call(self, method, path, body=None, who=None):
        payload = b"" if body is None else json.dumps(body).encode()
        head = f"{method} {path} HTTP/1.1\r\nContent-Length: {len(payload)}\r\n"
        if who:
            head += f"Authorization: Bearer {who['session']}\r\n"
        sock = FakeSocket(head.encode() + b"\r\n" + payload)
        self.handler(sock, ("127.0.0.1", 0), None)
        reply_head, _, reply = sock.output.getvalue().partition(b"\r\n\r\n")
        return int(reply_head.split()[1]), json.loads(reply)

    def ok(self, method, path, body=None, who=None):
        status, reply = self.call(method, path, body, who)
        self.assertLess(status, 300, reply)
        return reply

    def mail(self, kind=None, to=None):
        folder = os.path.join(self.data, "outbox")
        messages = []
        for name in sorted(os.listdir(folder)):
            with open(os.path.join(folder, name)) as f:
                messages.append(json.load(f))
        return [m for m in messages
                if kind in (None, m["kind"]) and to in (None, m["to"])]

    def login(self, email):
        self.ok("POST", "/login/request", {"email": email})
        body = self.mail("login", email)[-1]["body"]
        token = body.split("https://club.example/login?token=")[1].split()[0]
        return self.ok("POST", "/login", {"token": token})

    def member(self, first):
        email = f"{first.lower()}@example.org"
        self.ok("POST", "/members",
                {"email": email, "name": f"{first} Smith", "phone": "07700"}, self.boss)
        return dict(self.login(email), email=email)

    def trip(self, places=1, starts_at=START):
        return self.ok("POST", "/trips",
                       {"title": "Ridge walk", "starts_at": starts_at, "places": places},
                       self.boss)["id"]

    def signup(self, trip, who, **body):
        return self.call("POST", f"/trips/{trip}/signup", body, who)

    def dropout(self, trip, who):
        return self.ok("POST", f"/trips/{trip}/dropout", {}, who)

    def view(self, trip, who=None):
        return self.ok("GET", f"/trips/{trip}", who=who or self.boss)

    def names(self, trip, key):
        return [p["name"].split()[0] for p in self.view(trip)[key]]

    # ---- tests -----------------------------------------------------------

    def test_waiting_list_moves_up_in_order_and_rejoiners_go_to_the_back(self):
        a, b, c = (self.member(n) for n in ("Ann", "Bob", "Cat"))
        trip = self.trip()
        self.assertEqual(self.signup(trip, a)[1], {"status": "going"})
        self.assertEqual(self.signup(trip, b)[1], {"status": "waiting", "position": 1})
        self.assertEqual(self.signup(trip, c)[1], {"status": "waiting", "position": 2})
        self.dropout(trip, a)
        self.assertEqual(self.names(trip, "going"), ["Bob"])
        self.assertEqual(len(self.mail("moved_up", b["email"])), 1)
        self.assertEqual(self.signup(trip, a)[1]["position"], 2)

    def test_pair_is_passed_over_but_keeps_first_place(self):
        a, b, c, d = (self.member(n) for n in ("Ann", "Bob", "Cat", "Dan"))
        trip = self.trip(places=2)
        self.signup(trip, a)
        self.signup(trip, b)
        self.signup(trip, c, guest_name="Gus Hall")
        self.signup(trip, d)
        self.dropout(trip, a)
        self.assertEqual(self.names(trip, "going"), ["Bob", "Dan"])
        self.assertEqual(self.names(trip, "waiting"), ["Cat"])

    def test_guest_refused_when_full_leaves_booking_alone(self):
        a = self.member("Ann")
        trip = self.trip()
        self.signup(trip, a)
        self.assertEqual(self.signup(trip, a, guest_name="Gus Hall")[0], 409)
        self.assertEqual(self.view(trip)["places_taken"], 1)
        self.ok("PATCH", f"/trips/{trip}", {"places": 2}, self.boss)
        self.assertEqual(self.signup(trip, a, guest_name="Gus Hall")[0], 200)
        self.assertEqual(self.view(trip)["places_taken"], 2)

    def test_late_window_offers_and_first_to_accept_wins(self):
        a, b, c, d = (self.member(n) for n in ("Ann", "Bob", "Cat", "Dan"))
        trip = self.trip()
        for who in (a, b, c):
            self.signup(trip, who)
        self.clock(LATE)
        self.dropout(trip, a)
        self.assertEqual(self.view(trip)["places_taken"], 0)
        self.assertEqual({m["to"] for m in self.mail("offer")}, {b["email"], c["email"]})
        self.assertEqual(len(self.mail("late_dropout", BOSS)), 1)
        # A newcomer does not jump the queue, but gets the same offer.
        self.assertEqual(self.signup(trip, d)[1]["status"], "waiting")
        self.assertEqual(len(self.mail("offer", d["email"])), 1)
        self.ok("POST", f"/trips/{trip}/accept", {}, c)
        self.assertEqual(self.call("POST", f"/trips/{trip}/accept", {}, b)[0], 409)
        self.assertEqual(self.names(trip, "going"), ["Cat"])
        self.assertEqual(len(self.mail("reminder", c["email"])), 1)

    def test_reminders_are_timed_and_sent_once(self):
        a, b = self.member("Ann"), self.member("Bob")
        trip = self.trip()
        self.signup(trip, a)
        self.signup(trip, b)
        self.clock("2027-05-08T07:59:00Z")
        time.sleep(1)
        self.assertEqual(self.mail("reminder"), [])
        self.clock(REMINDER_DUE)
        time.sleep(1.5)
        self.assertEqual([m["to"] for m in self.mail("reminder")], [a["email"]])
        self.assertIn("09:00", self.mail("reminder")[0]["body"])
        self.dropout(trip, a)
        self.signup(trip, a)
        self.assertEqual(len(self.mail("reminder", a["email"])), 1)
        self.assertEqual(len(self.mail("reminder", b["email"])), 1)

    def test_empty_place_alert_once_to_contacts(self):
        trip = self.trip()
        self.clock(ALERT_DUE)
        time.sleep(1.5)
        self.view(trip)
        self.assertEqual([m["to"] for m in self.mail("empty_place")], [BOSS])

    def test_what_members_can_see(self):
        a, b, c = (self.member(n) for n in ("Ann", "Bob", "Cat"))
        trip = self.trip(places=3)
        self.signup(trip, a)
        self.signup(trip, b, guest_name="Gus Hall")
        self.assertEqual(self.view(trip, a)["going"],
                         [{"name": "Bob S.", "guest_name": "Gus H."}])
        outsider = self.view(trip, c)
        self.assertNotIn("going", outsider)
        self.assertNotIn("waiting", outsider)
        self.assertEqual(outsider["places_taken"], 3)

    def test_over_full_trip_keeps_everyone(self):
        a, b, c = (self.member(n) for n in ("Ann", "Bob", "Cat"))
        trip = self.trip(places=2)
        self.signup(trip, a)
        self.signup(trip, b)
        self.ok("PATCH", f"/trips/{trip}", {"places": 1}, self.boss)
        self.assertEqual(self.view(trip)["places_taken"], 2)
        self.assertEqual(self.signup(trip, c)[1]["status"], "waiting")
        self.dropout(trip, a)
        self.assertEqual(self.names(trip, "waiting"), ["Cat"])

    def test_removed_member_is_logged_out_freed_and_can_return(self):
        a, b = self.member("Ann"), self.member("Bob")
        trip = self.trip()
        self.signup(trip, a)
        self.signup(trip, b)
        self.ok("DELETE", f"/members/{a['member_id']}", who=self.boss)
        self.assertEqual(self.call("GET", "/trips", who=a)[0], 401)
        self.assertEqual(self.names(trip, "going"), ["Bob"])
        again = self.member("Ann")
        self.assertEqual(again["member_id"], a["member_id"])

    def test_cancelled_trip_stays_listed_and_everyone_is_told(self):
        a, b = self.member("Ann"), self.member("Bob")
        trip = self.trip()
        self.signup(trip, a)
        self.signup(trip, b)
        self.ok("POST", f"/trips/{trip}/cancel", who=self.boss)
        self.assertEqual(len(self.mail("cancelled")), 2)
        self.assertTrue(self.ok("GET", "/trips", who=a)["trips"][0]["cancelled"])
        self.clock("2027-06-01T00:00:00Z")
        self.assertEqual(self.ok("GET", "/trips", who=a)["trips"], [])
        self.assertEqual(len(self.ok("GET", "/trips?past=true", who=a)["trips"]), 1)

    def test_refusals(self):
        a = self.member("Ann")
        trip = self.trip()
        self.assertEqual(self.call("GET", "/trips")[0], 401)
        self.assertEqual(self.call("POST", "/trips", {}, a)[0], 403)
        self.assertEqual(
            self.signup(trip, a, member_id=self.boss["member_id"])[0], 403)
        self.assertEqual(self.call("GET", "/trips/999", who=a)[0], 404)
        self.assertEqual(self.call("POST", "/trips", {"title": 3}, self.boss)[0], 400)
        self.assertEqual(
            self.call("DELETE", f"/members/{self.boss['member_id']}", who=self.boss)[0], 409)
        self.clock(START)
        self.assertEqual(self.signup(trip, a)[0], 409)


if __name__ == "__main__":
    unittest.main()
