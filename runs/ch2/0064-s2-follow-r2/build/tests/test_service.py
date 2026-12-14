"""Run with: python3 -m unittest

Requests go straight to App.handle; one test also sends HTTP over a socket pair.
"""

import glob
import json
import os
import socket
import tempfile
import threading
import time
import unittest
from unittest import mock

from club import web
from club.app import App
from import_members import import_csv

BOSS = "boss@club.example"
START = "2027-05-10T08:00:00Z"  # reminder due 8 May 09:00 BST = 08:00Z


class Base(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = os.path.join(folder.name, "data")
        os.makedirs(self.data)
        self.clock("2027-05-01T12:00:00Z")
        self.app = self.start()
        self.boss = self.login(BOSS)

    def start(self):
        app = App(self.data, BOSS)
        self.addCleanup(app.database.close)
        return app

    def clock(self, when):
        with open(os.path.join(self.data, "now.txt"), "w") as f:
            f.write(when)

    def at(self, when):
        self.clock(when)
        self.app.tick()

    def call(self, method, path, who=None, body=None, expect=200):
        header = f"Bearer {who['session']}" if who else None
        status, reply = self.app.handle(method, path, header, body or {})
        self.assertEqual(status, expect, reply)
        return reply

    def mail(self, kind=None, to=None):
        messages = []
        for path in sorted(glob.glob(os.path.join(self.data, "outbox", "*.json"))):
            with open(path) as f:
                messages.append(json.load(f))
        return [m for m in messages
                if kind in (None, m["kind"]) and to in (None, m["to"])]

    def login(self, email):
        self.call("POST", "/login/request", body={"email": email})
        token = self.mail("login", email)[-1]["body"].split("?token=")[1].split()[0]
        return self.call("POST", "/login", body={"token": token})

    def member(self, name, **extra):
        email = name.split()[0].lower() + "@example.org"
        self.call("POST", "/members", self.boss,
                  {"email": email, "name": name, "phone": "0700 " + name, **extra}, 201)
        return {**self.login(email), "email": email}

    def trip(self, places=1, starts_at=START):
        body = {"title": "Ridge walk", "starts_at": starts_at, "places": places}
        return self.call("POST", "/trips", self.boss, body, 201)["id"]

    def signup(self, trip, who, expect=200, **body):
        return self.call("POST", f"/trips/{trip}/signup", who, body, expect)

    def drop(self, trip, who):
        return self.call("POST", f"/trips/{trip}/dropout", who)

    def accept(self, trip, who, expect=200, **body):
        return self.call("POST", f"/trips/{trip}/accept", who, body, expect)

    def show(self, trip, who=None):
        return self.call("GET", f"/trips/{trip}", who or self.boss)

    def going(self, trip):
        return [p["member_id"] for p in self.show(trip)["going"]]


class Login(Base):
    def test_link_lasts_seven_days_and_session_ninety(self):
        self.call("POST", "/login/request", body={"email": BOSS})
        token = self.mail("login")[-1]["body"].split("?token=")[1].split()[0]
        self.clock("2027-05-08T11:00:00Z")
        for _ in range(2):
            session = self.call("POST", "/login", body={"token": token})
        self.clock("2027-05-08T12:00:00Z")
        self.call("POST", "/login", body={"token": token}, expect=401)
        self.clock("2027-08-01T00:00:00Z")
        self.call("GET", "/trips", session)
        self.clock("2027-09-01T00:00:00Z")
        self.call("GET", "/trips", session, expect=401)

    def test_unknown_address_is_not_revealed(self):
        before = len(self.mail())
        self.call("POST", "/login/request", body={"email": "stranger@example.org"})
        self.assertEqual(len(self.mail()), before)

    def test_removed_member_is_logged_out_and_can_be_added_again(self):
        ann = self.member("Ann Ash")
        self.call("DELETE", f"/members/{ann['member_id']}", self.boss)
        self.call("GET", "/trips", ann, expect=401)
        again = self.member("Ann Ash")
        self.assertEqual(again["member_id"], ann["member_id"])

    def test_organiser_only_and_last_organiser(self):
        ann = self.member("Ann Ash")
        self.call("POST", "/trips", ann, expect=403)
        self.call("GET", "/members", ann, expect=403)
        self.call("DELETE", f"/members/{self.boss['member_id']}", self.boss, expect=409)


class WaitingList(Base):
    def test_first_waiting_moves_up_and_rejoiners_go_to_the_back(self):
        a, b, c = [self.member(n) for n in ("Ann A", "Bob B", "Cat C")]
        t = self.trip()
        self.assertEqual(self.signup(t, a), {"status": "going"})
        self.assertEqual(self.signup(t, b), {"status": "waiting", "position": 1})
        self.signup(t, c)
        self.drop(t, b)
        self.assertEqual(self.signup(t, b), {"status": "waiting", "position": 2})
        self.drop(t, a)
        self.assertEqual(self.going(t), [c["member_id"]])
        self.assertEqual(len(self.mail("promoted", c["email"])), 1)

    def test_pair_is_passed_over_and_keeps_its_turn(self):
        a, b, c = [self.member(n) for n in ("Ann A", "Bob B", "Cat C")]
        t = self.trip()
        self.signup(t, a)
        self.signup(t, b, guest_name="Gil G")
        self.signup(t, c)
        self.drop(t, a)
        self.assertEqual(self.going(t), [c["member_id"]])
        self.assertEqual(self.show(t, b)["my_booking"]["position"], 1)
        self.call("PATCH", f"/trips/{t}", self.boss, {"places": 3})
        self.assertEqual(self.going(t), [b["member_id"], c["member_id"]])
        self.assertEqual(self.show(t)["places_taken"], 3)

    def test_guest_refused_on_full_trip_and_changes_nothing(self):
        a = self.member("Ann A")
        t = self.trip()
        self.signup(t, a)
        self.signup(t, a, expect=409, guest_name="Gil G")
        self.assertEqual(self.show(t)["places_taken"], 1)

    def test_cutting_places_removes_nobody(self):
        a, b = self.member("Ann A"), self.member("Bob B")
        t = self.trip(2)
        self.signup(t, a)
        self.signup(t, b)
        self.call("PATCH", f"/trips/{t}", self.boss, {"places": 1})
        self.assertEqual(self.show(t)["places_taken"], 2)

    def test_late_window_offers_to_all_and_first_to_accept_wins(self):
        a, b, c, d = [self.member(n) for n in ("Ann A", "Bob B", "Cat C", "Dee D")]
        t = self.trip()
        self.signup(t, a)
        self.signup(t, b, guest_name="Gil G")
        self.signup(t, c)
        self.accept(t, c, expect=409)
        self.clock("2027-05-09T09:00:00Z")
        self.drop(t, a)
        self.assertEqual(self.going(t), [])
        self.assertEqual(len(self.mail("offer")), 2)
        self.assertEqual(self.signup(t, d)["status"], "waiting")
        self.accept(t, b, expect=409)
        self.accept(t, b, without_guest=True)
        self.accept(t, c, expect=409)
        self.assertEqual(self.going(t), [b["member_id"]])

    def test_entering_late_window_offers_a_seat_a_pair_could_not_fill(self):
        a, b = self.member("Ann A"), self.member("Bob B")
        t = self.trip()
        self.signup(t, a, guest_name="Gil G")
        self.assertEqual(self.show(t)["places_taken"], 0)
        self.at("2027-05-09T08:00:00Z")
        self.at("2027-05-09T09:00:00Z")
        self.assertEqual(len(self.mail("offer", a["email"])), 1)
        self.assertEqual(self.signup(t, b)["status"], "waiting")

    def test_nothing_changes_once_started(self):
        a = self.member("Ann A")
        t = self.trip()
        self.clock(START)
        self.signup(t, a, expect=409)
        self.assertEqual(self.call("GET", "/trips", a)["trips"], [])
        self.assertEqual(len(self.call("GET", "/trips?past=true", a)["trips"]), 1)


class TimedMail(Base):
    def test_reminder_at_nine_club_time_once_and_at_once_for_late_places(self):
        a, b = self.member("Ann A"), self.member("Bob B")
        t = self.trip()
        self.signup(t, a)
        self.signup(t, b)
        self.at("2027-05-08T07:59:59Z")
        self.assertEqual(self.mail("reminder"), [])
        self.at("2027-05-08T08:00:00Z")
        self.at("2027-05-08T08:00:01Z")
        self.assertEqual([m["to"] for m in self.mail("reminder")], [a["email"]])
        self.assertIn("at 09:00", self.mail("reminder")[0]["body"])
        self.drop(t, a)
        self.assertEqual(len(self.mail("reminder", b["email"])), 1)
        self.signup(t, a)
        self.drop(t, b)
        self.assertEqual(len(self.mail("reminder", a["email"])), 1)

    def test_moving_a_trip(self):
        a = self.member("Ann A")
        t = self.trip()
        self.signup(t, a)
        self.at("2027-05-08T08:00:00Z")
        move = lambda when: self.call("PATCH", f"/trips/{t}", self.boss, {"starts_at": when})
        move("2027-05-10T09:00:00Z")  # that reminder is already due: notice only
        self.assertEqual(len(self.mail("reminder")), 1)
        self.assertEqual(len(self.mail("changed")), 1)
        move("2027-05-20T08:00:00Z")
        self.at("2027-05-18T08:00:00Z")
        self.assertEqual(len(self.mail("reminder")), 2)

    def test_empty_place_alert_once_to_contacts_or_club(self):
        a = self.member("Ann A")
        t = self.trip()
        self.signup(t, a)
        self.call("PATCH", f"/trips/{t}", self.boss, {"contacts": []})
        self.at("2027-05-10T03:00:00Z")
        self.assertEqual(self.mail("empty_place"), [])
        self.drop(t, a)
        self.signup(t, a)
        self.drop(t, a)
        self.assertEqual([m["to"] for m in self.mail("empty_place")], [BOSS])

    def test_cancellation_tells_everyone_and_stays_listed(self):
        a, b = self.member("Ann A"), self.member("Bob B")
        t = self.trip()
        self.signup(t, a)
        self.signup(t, b)
        self.call("POST", f"/trips/{t}/cancel", self.boss)
        self.assertEqual(len(self.mail("cancelled")), 2)
        self.assertTrue(self.call("GET", "/trips", a)["trips"][0]["cancelled"])
        self.at("2027-05-10T03:00:00Z")
        self.assertEqual(self.mail("reminder") + self.mail("empty_place"), [])


class Privacy(Base):
    def test_who_sees_what(self):
        a, b, c = [self.member(n) for n in ("Ann Ash", "Mary O'Neill", "Cat Cole")]
        t = self.trip(3)
        self.signup(t, a)
        self.signup(t, b, guest_name="Tom Brown")
        self.assertEqual(self.show(t, a)["going"], [{"name": "Mary O.", "guest_name": "Tom B."}])
        self.assertNotIn("going", self.show(t, c))
        self.assertNotIn("0700", json.dumps([self.show(t, a), self.show(t, c)]))
        self.assertEqual(self.show(t)["going"][0]["phone"], "0700 Ann Ash")

    def test_organiser_acts_for_a_member(self):
        a, b = self.member("Ann A"), self.member("Bob B")
        t = self.trip()
        self.signup(t, b, expect=403, member_id=a["member_id"])
        self.signup(t, self.boss, member_id=a["member_id"])
        self.assertEqual(self.going(t), [a["member_id"]])
        self.assertEqual(len(self.mail("booking", a["email"])), 1)


class Plumbing(Base):
    def test_state_survives_a_restart(self):
        t = self.trip()
        self.signup(t, self.boss)
        self.app = self.start()
        self.assertEqual(self.going(t), [self.boss["member_id"]])

    def test_import(self):
        path = os.path.join(self.data, "members.csv")
        with open(path, "w") as f:
            f.write("email,name,phone\nann@example.org,Ann Ash,1\nnot-an-address,X,\n")
        added, problems = import_csv(self.app.database, path)
        self.assertEqual((added, len(problems)), (1, 1))
        ann = self.login("ann@example.org")["member_id"]
        self.call("DELETE", f"/members/{ann}", self.boss)
        self.assertEqual(import_csv(self.app.database, path)[0], 0)

    def test_timer_sends_reminders_without_any_request(self):
        t = self.trip()
        self.signup(t, self.boss)
        stop = threading.Event()
        timer = threading.Thread(target=web.run_timer, args=(self.app, stop))
        timer.start()
        try:
            self.clock("2027-05-08T08:00:00Z")
            deadline = time.monotonic() + 2
            while not self.mail("reminder") and time.monotonic() < deadline:
                stop.wait(0.05)
        finally:
            stop.set()
            timer.join()
        self.assertEqual(len(self.mail("reminder")), 1)

    def test_http(self):
        def send(raw):
            client, server_side = socket.socketpair()
            server = type("S", (), {"app": self.app})()
            thread = threading.Thread(target=lambda: (web.Handler(server_side, ("test", 0), server),
                                                      server_side.close()))
            thread.start()
            client.sendall(raw)
            reply = b"".join(iter(lambda: client.recv(4096), b""))
            thread.join()
            client.close()
            head, body = reply.split(b"\r\n\r\n", 1)
            return int(head.split()[1]), json.loads(body)

        quiet = mock.patch.object(web.Handler, "log_message")
        quiet.start()
        self.addCleanup(quiet.stop)
        self.assertEqual(send(b"GET /health HTTP/1.1\r\n\r\n"), (200, {"ok": True}))
        self.assertEqual(send(b"POST /login HTTP/1.1\r\nContent-Length: 3\r\n\r\n[1]")[0], 400)
        self.assertEqual(send(b"GET /trips HTTP/1.1\r\n\r\n")[0], 401)
        self.assertEqual(send(b"HEAD /x HTTP/1.1\r\n\r\n")[0], 501)
        self.assertEqual(send(b"GET /nope HTTP/1.1\r\n\r\n")[0], 404)


if __name__ == "__main__":
    unittest.main()
