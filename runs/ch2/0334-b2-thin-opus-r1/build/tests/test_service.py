"""End-to-end tests: the real HTTP handler, rules, storage, outbox and scheduler, in a
temporary DATA_DIR. Requests go over a socket pair, so no network port is needed.

Run with:  python3 -m unittest discover -s tests
"""

import glob
import http.client
import json
import os
import re
import socket
import sys
import tempfile
import threading
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from clubtrips.club import Club  # noqa: E402
from clubtrips.config import load_config  # noqa: E402
from clubtrips.http_api import make_handler  # noqa: E402
from clubtrips.storage import Outbox, StateStore  # noqa: E402
from clubtrips.timeutil import Clock  # noqa: E402
from server import run_scheduler  # noqa: E402

ORGANISER = "boss@club.example"


class ServerCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = self.tmp.name
        self.set_now("2027-04-01T08:00:00Z")
        self.start()
        self.boss = self.login(ORGANISER)

    def start(self):
        config = load_config(self.data, ORGANISER)
        self.club = Club(config, StateStore(self.data), Outbox(self.data), Clock(self.data),
                         ORGANISER)
        self.handler = make_handler(self.club)
        self.stop = threading.Event()
        self.scheduler = threading.Thread(target=run_scheduler, args=(self.club, self.stop),
                                          daemon=True)
        self.scheduler.start()

    def restart(self):
        self.stop.set()
        self.scheduler.join(2)
        self.start()

    def tearDown(self):
        self.stop.set()
        self.scheduler.join(2)
        self.tmp.cleanup()

    def call(self, method, path, body=None, session=None):
        data = json.dumps(body).encode() if body is not None else b""
        headers = [f"{method} {path} HTTP/1.1", "Host: test", "Connection: close",
                   "Content-Type: application/json", f"Content-Length: {len(data)}"]
        if session:
            headers.append(f"Authorization: Bearer {session}")
        client, server_side = socket.socketpair()
        worker = threading.Thread(target=self.handler, args=(server_side, ("127.0.0.1", 0), None))
        worker.start()
        try:
            client.sendall(("\r\n".join(headers) + "\r\n\r\n").encode() + data)
            reply = http.client.HTTPResponse(client)
            reply.begin()
            payload = json.loads(reply.read() or b"{}")
            return reply.status, payload
        finally:
            worker.join(5)
            client.close()
            server_side.close()

    def set_now(self, iso):
        with open(os.path.join(self.data, "now.txt"), "w") as handle:
            handle.write(iso)

    def mail(self, to=None, kind=None):
        found = []
        for path in sorted(glob.glob(os.path.join(self.data, "outbox", "*.json"))):
            with open(path) as handle:
                message = json.load(handle)
            if (to is None or message["to"] == to) and (kind is None or message["kind"] == kind):
                found.append(message)
        return found

    def login(self, email):
        self.assertEqual(self.call("POST", "/login/request", {"email": email})[0], 200)
        body = self.mail(to=email, kind="login")[-1]["body"]
        token = re.search(r"https://club\.example/login\?token=([\w-]+)", body).group(1)
        status, reply = self.call("POST", "/login", {"token": token})
        self.assertEqual(status, 200, reply)
        return reply["session"]

    def member(self, name, organiser=False):
        email = name.split()[0].lower() + "@club.example"
        status, reply = self.call("POST", "/members", {"email": email, "name": name,
                                                       "phone": "0123", "organiser": organiser},
                                  self.boss)
        self.assertEqual(status, 201, reply)
        return reply["id"], email, self.login(email)

    def trip(self, places, starts_at="2027-05-01T08:00:00Z", **extra):
        status, reply = self.call("POST", "/trips", dict(title="Ridge walk", starts_at=starts_at,
                                                         places=places, **extra), self.boss)
        self.assertEqual(status, 201, reply)
        return reply["id"]

    def signup(self, trip_id, session, **body):
        return self.call("POST", f"/trips/{trip_id}/signup", body, session)

    def wait_for(self, predicate, seconds=3):
        deadline = time.time() + seconds
        while time.time() < deadline:
            if predicate():
                return True
            time.sleep(0.1)
        return False


class LoginTests(ServerCase):
    def test_first_organiser_and_link_reuse(self):
        status, reply = self.call("GET", "/trips", session=self.boss)
        self.assertEqual((status, reply), (200, {"trips": []}))
        # Unknown addresses get the same reply and no email.
        self.assertEqual(self.call("POST", "/login/request", {"email": "who@x.org"})[0], 200)
        self.assertEqual(self.mail(to="who@x.org"), [])
        self.assertEqual(self.call("GET", "/trips")[0], 401)

    def test_link_expires_after_seven_days(self):
        self.call("POST", "/login/request", {"email": ORGANISER})
        token = self.mail(kind="login")[-1]["body"].split("token=")[1].split()[0]
        self.assertEqual(self.call("POST", "/login", {"token": token})[0], 200)
        self.assertEqual(self.call("POST", "/login", {"token": token})[0], 200)
        self.set_now("2027-04-08T08:00:01Z")
        self.assertEqual(self.call("POST", "/login", {"token": token})[0], 401)


class BookingTests(ServerCase):
    def test_waiting_list_moves_up_in_order(self):
        trip = self.trip(1)
        a, _, sa = self.member("Ann Able")
        b, b_mail, sb = self.member("Bob Baker")
        c, _, sc = self.member("Cat Cole")
        self.assertEqual(self.signup(trip, sa)[1]["status"], "going")
        self.assertEqual(self.signup(trip, sb)[1], {"status": "waiting", "position": 1,
                                                    "guest_name": None})
        self.assertEqual(self.signup(trip, sc)[1]["position"], 2)
        self.assertEqual(self.call("POST", f"/trips/{trip}/dropout", {}, sa)[0], 200)
        self.assertEqual(len(self.mail(to=b_mail, kind="moved_up")), 1)
        detail = self.call("GET", f"/trips/{trip}", session=self.boss)[1]
        self.assertEqual([p["member_id"] for p in detail["going"]], [b])
        self.assertEqual([p["member_id"] for p in detail["waiting"]], [c])
        self.assertEqual(detail["going"][0]["phone"], "0123")

    def test_member_views(self):
        trip = self.trip(1)
        _, _, sa = self.member("Mary O'Brien")
        _, _, sb = self.member("Bob Baker")
        self.signup(trip, sa)
        self.signup(trip, sb)
        going_view = self.call("GET", f"/trips/{trip}", session=sa)[1]
        self.assertEqual(going_view["going"][0]["name"], "Mary O.")
        self.assertNotIn("phone", going_view["going"][0])
        waiting_view = self.call("GET", f"/trips/{trip}", session=sb)[1]
        self.assertNotIn("going", waiting_view)
        self.assertEqual(waiting_view["places_taken"], 1)

    def test_guest_waits_with_member_and_pair_is_skipped(self):
        trip = self.trip(2)
        _, _, sa = self.member("Ann Able")
        _, _, sb = self.member("Bob Baker")
        _, c_mail, sc = self.member("Cat Cole")
        self.signup(trip, sa)
        self.assertEqual(self.signup(trip, sb, guest_name="Partner")[1]["status"], "waiting")
        self.signup(trip, sc)  # 1 place free but the pair needs 2: Cat gets it
        self.assertEqual(self.call("GET", f"/trips/{trip}", session=sc)[1]["my_booking"]["status"],
                         "going")
        # Adding a guest to a full trip is refused and the booking is unchanged.
        status, reply = self.signup(trip, sa, guest_name="Friend")
        self.assertEqual(status, 409)
        self.assertEqual(self.call("GET", f"/trips/{trip}", session=sa)[1]["my_booking"],
                         {"status": "going", "guest_name": None})

    def test_reducing_places_keeps_everyone(self):
        trip = self.trip(2)
        _, _, sa = self.member("Ann Able")
        _, _, sb = self.member("Bob Baker")
        _, _, sc = self.member("Cat Cole")
        self.signup(trip, sa)
        self.signup(trip, sb)
        self.call("PATCH", f"/trips/{trip}", {"places": 1}, self.boss)
        detail = self.call("GET", f"/trips/{trip}", session=self.boss)[1]
        self.assertEqual(detail["places_taken"], 2)
        self.assertEqual(self.signup(trip, sc)[1]["status"], "waiting")
        self.call("PATCH", f"/trips/{trip}", {"places": 3}, self.boss)
        self.assertEqual(self.call("GET", f"/trips/{trip}", session=sc)[1]["my_booking"]["status"],
                         "going")

    def test_late_window_offers_instead_of_moving_up(self):
        trip = self.trip(1)
        _, _, sa = self.member("Ann Able")
        _, b_mail, sb = self.member("Bob Baker")
        _, c_mail, sc = self.member("Cat Cole")
        self.signup(trip, sa)
        self.signup(trip, sb)
        self.signup(trip, sc)
        self.set_now("2027-04-30T10:00:00Z")
        self.call("POST", f"/trips/{trip}/dropout", {}, sa)
        self.assertEqual(self.mail(kind="moved_up"), [])
        self.assertEqual(len(self.mail(to=b_mail, kind="place_offer")), 1)
        self.assertEqual(len(self.mail(to=c_mail, kind="place_offer")), 1)
        self.assertEqual(self.call("POST", f"/trips/{trip}/accept", {}, sc)[1]["status"], "going")
        self.assertEqual(self.call("POST", f"/trips/{trip}/accept", {}, sb)[0], 409)
        # Cat got the place after the reminder time, so is reminded at once.
        self.assertEqual(len(self.mail(to=c_mail, kind="reminder")), 1)

    def test_cancel_emails_everyone_and_stays_listed(self):
        trip = self.trip(1)
        _, a_mail, sa = self.member("Ann Able")
        _, b_mail, sb = self.member("Bob Baker")
        self.signup(trip, sa)
        self.signup(trip, sb)
        self.assertEqual(self.call("POST", f"/trips/{trip}/cancel", {}, self.boss)[0], 200)
        self.assertEqual(len(self.mail(kind="trip_cancelled")), 2)
        trips = self.call("GET", "/trips", session=sa)[1]["trips"]
        self.assertTrue(trips[0]["cancelled"])
        self.assertEqual(self.signup(trip, sa)[0], 409)

    def test_removed_member_is_logged_out_and_place_passed_on(self):
        trip = self.trip(1)
        a, _, sa = self.member("Ann Able")
        _, b_mail, sb = self.member("Bob Baker")
        self.signup(trip, sa)
        self.signup(trip, sb)
        self.assertEqual(self.call("DELETE", f"/members/{a}", session=self.boss)[0], 200)
        self.assertEqual(self.call("GET", "/trips", session=sa)[0], 401)
        self.assertEqual(len(self.mail(to=b_mail, kind="moved_up")), 1)

    def test_organiser_signs_up_for_a_member(self):
        trip = self.trip(1)
        a, a_mail, _ = self.member("Ann Able")
        status, reply = self.signup(trip, self.boss, member_id=a)
        self.assertEqual((status, reply["status"]), (200, "going"))
        self.assertIn("An organiser", self.mail(to=a_mail, kind="signed_up")[-1]["body"])


class TimedMailTests(ServerCase):
    def test_reminder_two_days_before_at_nine_local(self):
        trip = self.trip(2)  # Saturday 1 May 2027, 09:00 BST
        _, a_mail, sa = self.member("Ann Able")
        _, b_mail, sb = self.member("Bob Baker")
        self.call("PATCH", f"/trips/{trip}", {"places": 1}, self.boss)
        self.signup(trip, sa)
        self.signup(trip, sb)
        self.set_now("2027-04-29T07:59:00Z")  # 08:59 London
        time.sleep(1.2)
        self.assertEqual(self.mail(kind="reminder"), [])
        self.set_now("2027-04-29T08:00:00Z")
        self.assertTrue(self.wait_for(lambda: len(self.mail(kind="reminder")) == 1))
        self.assertEqual(self.mail(kind="reminder")[0]["to"], a_mail)
        self.assertIn("09:00", self.mail(kind="reminder")[0]["body"])

    def test_empty_place_alert_goes_to_contacts_once(self):
        trip = self.trip(2)
        _, _, sa = self.member("Ann Able")
        self.signup(trip, sa)
        self.set_now("2027-05-01T02:00:00Z")
        self.assertTrue(self.wait_for(lambda: len(self.mail(kind="empty_place_alert")) == 1))
        self.assertEqual(self.mail(kind="empty_place_alert")[0]["to"], ORGANISER)
        time.sleep(1)
        self.assertEqual(len(self.mail(kind="empty_place_alert")), 1)


class MoreRulesTests(ServerCase):
    def test_state_survives_restart(self):
        trip = self.trip(1)
        _, _, sa = self.member("Ann Able")
        self.signup(trip, sa)
        self.restart()
        detail = self.call("GET", f"/trips/{trip}", session=sa)[1]
        self.assertEqual(detail["my_booking"]["status"], "going")

    def test_permissions(self):
        a, _, sa = self.member("Ann Able")
        b, _, _ = self.member("Bob Baker")
        trip = self.trip(3)
        self.assertEqual(self.call("POST", "/trips", {"title": "x", "starts_at":
                                   "2027-06-01T08:00:00Z", "places": 1}, sa)[0], 403)
        self.assertEqual(self.call("POST", "/members", {"email": "z@z.org", "name": "Z"}, sa)[0], 403)
        self.assertEqual(self.signup(trip, sa, member_id=b)[0], 403)
        self.assertEqual(self.call("DELETE", f"/members/{a}", session=sa)[0], 403)
        self.assertEqual(self.call("GET", f"/trips/{trip}", session=sa)[1].get("waiting"), None)

    def test_past_trips_hidden_unless_asked(self):
        old = self.trip(1, starts_at="2027-04-02T08:00:00Z")
        new = self.trip(1)
        self.set_now("2027-04-03T08:00:00Z")
        ids = [t["id"] for t in self.call("GET", "/trips", session=self.boss)[1]["trips"]]
        self.assertEqual(ids, [new])
        ids = [t["id"] for t in self.call("GET", "/trips?past=true", session=self.boss)[1]["trips"]]
        self.assertEqual(ids, [old, new])
        _, _, sa = self.member("Ann Able")
        self.assertEqual(self.signup(old, sa)[0], 409)

    def test_removed_member_kept_on_past_trips_and_can_be_readded(self):
        past = self.trip(2, starts_at="2027-04-02T08:00:00Z")
        a, a_mail, sa = self.member("Ann Able")
        self.signup(past, sa)
        self.set_now("2027-04-03T08:00:00Z")
        self.call("DELETE", f"/members/{a}", session=self.boss)
        detail = self.call("GET", f"/trips/{past}", session=self.boss)[1]
        self.assertEqual(detail["going"][0]["name"], "Ann Able")
        self.call("POST", "/login/request", {"email": a_mail})
        self.assertEqual(len(self.mail(to=a_mail, kind="login")), 1)  # no new link
        status, reply = self.call("POST", "/members", {"email": a_mail, "name": "Ann Able",
                                                       "phone": "1"}, self.boss)
        self.assertEqual((status, reply["id"]), (201, a))

    def test_guest_can_be_removed_and_frees_a_place(self):
        trip = self.trip(2)
        _, _, sa = self.member("Ann Able")
        _, b_mail, sb = self.member("Bob Baker")
        self.signup(trip, sa, guest_name="Partner Able")
        self.signup(trip, sb)
        self.call("POST", f"/trips/{trip}/dropout", {"guest_only": True}, sa)
        self.assertEqual(len(self.mail(to=b_mail, kind="moved_up")), 1)

    def test_new_start_time_sends_new_reminder(self):
        trip = self.trip(2)
        _, a_mail, sa = self.member("Ann Able")
        self.signup(trip, sa)
        self.set_now("2027-04-29T08:00:00Z")
        self.assertTrue(self.wait_for(lambda: len(self.mail(kind="reminder")) == 1))
        self.call("PATCH", f"/trips/{trip}", {"starts_at": "2027-05-08T08:00:00Z"}, self.boss)
        self.assertEqual(len(self.mail(to=a_mail, kind="trip_changed")), 1)
        self.set_now("2027-05-06T08:00:00Z")
        self.assertTrue(self.wait_for(lambda: len(self.mail(kind="reminder")) == 2))

    def test_contacts_and_club_contact_fallback(self):
        org, org_mail, _ = self.member("Olga Org", organiser=True)
        trip = self.trip(1)
        self.assertEqual(self.call("PATCH", f"/trips/{trip}", {"contacts": [org]}, self.boss)[0], 200)
        a, _, _ = self.member("Ann Able")
        self.assertEqual(self.call("PATCH", f"/trips/{trip}", {"contacts": [a]}, self.boss)[0], 400)
        self.set_now("2027-05-01T02:00:00Z")
        self.assertTrue(self.wait_for(lambda: self.mail(kind="empty_place_alert")))
        self.assertEqual(self.mail(kind="empty_place_alert")[0]["to"], org_mail)

    def test_bad_input(self):
        self.assertEqual(self.call("POST", "/trips", {"title": "x", "starts_at": "soon",
                                                      "places": 1}, self.boss)[0], 400)
        self.assertEqual(self.call("POST", "/trips", {"title": "x", "starts_at":
                                   "2027-06-01T08:00:00Z", "places": 0}, self.boss)[0], 400)
        self.assertEqual(self.call("GET", "/trips/999", session=self.boss)[0], 404)
        self.assertEqual(self.call("GET", "/nowhere", session=self.boss)[0], 404)


if __name__ == "__main__":
    unittest.main()
