"""Run with:  python3 -m unittest

Requests go through the real HTTP handler over a socket pair, so no port is needed.
"""

import json
import os
import socket
import tempfile
import unittest
from pathlib import Path

from club.app import App
from club.config import ConfigError, load_config
from club.web import make_handler

BOSS = "boss@example.org"
START = "2027-05-01T08:00:00Z"  # a Saturday; 09:00 in London


class ServiceTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name)
        self.at("2027-04-01T12:00:00Z")
        self.start_app()
        self.boss = self.log_in(BOSS)

    def start_app(self):
        self.app = App(str(self.data), BOSS, load_config(str(self.data), BOSS))
        self.handler = make_handler(self.app)
        self.handler.log_message = lambda *args: None
        self.addCleanup(self.app.db.close)

    # -- helpers -------------------------------------------------------------

    def at(self, moment):
        (self.data / "now.txt").write_text(moment)

    def call(self, method, path, who=None, body=None, raw=None):
        data = raw if raw is not None else json.dumps(body).encode() if body is not None else b""
        head = f"{method} {path} HTTP/1.0\r\nContent-Length: {len(data)}\r\n"
        if who:
            head += f"Authorization: Bearer {who['session']}\r\n"
        client, server = socket.socketpair()
        with client, server:
            client.sendall(head.encode() + b"\r\n" + data)
            self.handler(server, ("test", 0), None)
            server.shutdown(socket.SHUT_WR)
            reply = b""
            while chunk := client.recv(65536):
                reply += chunk
        head, _, payload = reply.partition(b"\r\n\r\n")
        return int(head.split()[1]), json.loads(payload)

    def ok(self, method, path, who=None, body=None):
        status, reply = self.call(method, path, who, body)
        self.assertLess(status, 300, reply)
        return reply

    def refused(self, status, method, path, who=None, body=None):
        got, reply = self.call(method, path, who, body)
        self.assertEqual(got, status, reply)

    def mail(self, kind=None, to=None):
        found = [json.loads(p.read_text()) for p in sorted((self.data / "outbox").glob("*.json"))]
        return [m for m in found
                if (kind is None or m["kind"] == kind) and (to is None or m["to"] == to)]

    def log_in(self, address):
        self.ok("POST", "/login/request", body={"email": address})
        token = self.mail("login", address)[-1]["body"].split("token=")[1].split()[0]
        return self.ok("POST", "/login", body={"token": token})

    def member(self, name):
        address = f"{name.split()[0].lower()}@example.org"
        self.ok("POST", "/members", self.boss,
                {"email": address, "name": name, "phone": "0700", "organiser": False})
        return {**self.log_in(address), "email": address}

    def trip(self, places=1, starts_at=START):
        return self.ok("POST", "/trips", self.boss,
                       {"title": "Hill walk", "starts_at": starts_at, "places": places})["id"]

    def signup(self, trip, who, **body):
        return self.ok("POST", f"/trips/{trip}/signup", who, body)

    def dropout(self, trip, who, **body):
        return self.ok("POST", f"/trips/{trip}/dropout", who, body)

    def me(self, trip, who):
        return self.ok("GET", f"/trips/{trip}", who)["me"]

    # -- tests ---------------------------------------------------------------

    def test_login_links(self):
        before = len(self.mail())
        self.assertEqual(self.call("POST", "/login/request", body={"email": "no@example.org"}),
                         (200, {}))
        self.assertEqual(len(self.mail()), before)
        self.ok("POST", "/login/request", body={"email": BOSS.upper()})
        token = self.mail("login")[-1]["body"].split("token=")[1].split()[0]
        self.ok("POST", "/login", body={"token": token})
        self.ok("POST", "/login", body={"token": token})
        self.at("2027-04-09T12:00:00Z")
        self.refused(401, "POST", "/login", body={"token": token})
        self.ok("GET", "/trips", self.boss)
        self.at("2027-07-01T12:00:00Z")
        self.refused(401, "GET", "/trips", self.boss)

    def test_refusals(self):
        ann = self.member("Ann Able")
        self.refused(401, "GET", "/trips")
        self.refused(403, "POST", "/trips", ann, {})
        self.refused(400, "POST", "/trips", self.boss,
                     {"title": "x", "starts_at": "soon", "places": 2})
        self.refused(400, "POST", "/trips", self.boss,
                     {"title": "x", "starts_at": START, "places": True})
        self.refused(404, "GET", "/trips/99999999999999999999", ann)
        self.assertEqual(self.call("POST", "/login", raw=b"[1")[0], 400)
        trip = self.trip()
        self.refused(403, "POST", f"/trips/{trip}/signup", ann,
                     {"member_id": self.boss["member_id"]})

    def test_waiting_list_and_privacy(self):
        ann, bob, cat = self.member("Ann Able"), self.member("Bob Best"), self.member("Cat Cole")
        trip = self.trip(places=2)
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.assertEqual(self.signup(trip, cat), {"status": "waiting", "position": 1})
        self.assertEqual(self.ok("GET", f"/trips/{trip}", ann)["going"], [{"name": "Bob B."}])
        outsider = self.ok("GET", f"/trips/{trip}", cat)
        self.assertNotIn("going", outsider)
        self.assertNotIn("waiting", outsider)
        self.dropout(trip, ann)
        self.assertEqual(self.me(trip, cat), {"status": "going"})
        self.assertEqual(len(self.mail("promoted", cat["email"])), 1)
        self.assertEqual(self.mail("promoted")[0]["reply_to"], [f"boss <{BOSS}>"])

    def test_guest_pair_is_passed_over_but_stays_first(self):
        ann, bob, cat, dee = (self.member(n) for n in ("Ann A", "Bob B", "Cat C", "Dee D"))
        trip = self.trip(places=2)
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.signup(trip, cat, guest_name="Gus")
        self.signup(trip, dee)
        self.dropout(trip, ann)
        self.assertEqual(self.me(trip, dee), {"status": "going"})
        self.assertEqual(self.me(trip, cat)["position"], 1)
        self.refused(409, "POST", f"/trips/{trip}/signup", bob, {"guest_name": "Hal"})
        self.assertEqual(self.me(trip, bob), {"status": "going"})
        self.ok("PATCH", f"/trips/{trip}", self.boss, {"places": 4})
        self.assertEqual(self.me(trip, cat), {"status": "going", "guest_name": "Gus"})
        self.assertEqual(self.ok("GET", f"/trips/{trip}", ann)["places_taken"], 4)

    def test_late_window_offers(self):
        ann, bob, cat, dee = (self.member(n) for n in ("Ann A", "Bob B", "Cat C", "Dee D"))
        trip = self.trip()
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.signup(trip, cat)
        self.at("2027-04-30T10:00:00Z")
        self.dropout(trip, ann)
        self.assertEqual(len(self.mail("offer")), 2)
        self.assertEqual(self.me(trip, cat), {"status": "offered"})
        self.assertEqual(self.signup(trip, dee)["status"], "waiting")
        self.assertEqual(self.ok("POST", f"/trips/{trip}/accept", cat, {}), {"status": "going"})
        self.refused(409, "POST", f"/trips/{trip}/accept", bob, {})
        self.assertEqual(self.me(trip, bob), {"status": "waiting", "position": 1})
        self.assertEqual(len(self.mail("late_dropout", BOSS)), 1)

    def test_one_reminder_at_club_time_even_after_restart(self):
        ann, bob = self.member("Ann A"), self.member("Bob B")
        trip = self.trip()
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.at("2027-04-29T07:59:59Z")  # 08:59 summer time
        self.app.tick()
        self.assertEqual(self.mail("reminder"), [])
        self.at("2027-04-29T08:00:00Z")
        self.app.tick()
        self.app.tick()
        self.start_app()
        self.app.tick()
        self.assertEqual([m["to"] for m in self.mail("reminder")], [ann["email"]])
        self.assertIn("at 09:00", self.mail("reminder")[0]["body"])
        self.dropout(trip, ann)  # Bob gets the place after reminder time
        self.assertEqual(len(self.mail("reminder", bob["email"])), 1)

    def test_new_date_means_new_reminder(self):
        ann = self.member("Ann A")
        trip = self.trip()
        self.signup(trip, ann)
        self.at("2027-04-29T12:00:00Z")
        self.app.tick()
        self.ok("PATCH", f"/trips/{trip}", self.boss, {"starts_at": "2027-05-08T08:00:00Z"})
        self.assertEqual(len(self.mail("changed", ann["email"])), 1)
        self.at("2027-05-06T08:00:00Z")
        self.app.tick()
        self.assertEqual(len(self.mail("reminder", ann["email"])), 2)

    def test_reducing_places_and_cancelling(self):
        ann, bob = self.member("Ann A"), self.member("Bob B")
        trip = self.trip(places=2)
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.ok("PATCH", f"/trips/{trip}", self.boss, {"places": 1})
        self.assertEqual(self.ok("GET", f"/trips/{trip}", ann)["places_taken"], 2)
        self.ok("POST", f"/trips/{trip}/cancel", self.boss)
        self.ok("POST", f"/trips/{trip}/cancel", self.boss)
        self.assertEqual(len(self.mail("cancelled")), 2)
        self.assertTrue(self.ok("GET", "/trips", ann)["trips"][0]["cancelled"])
        self.refused(409, "POST", f"/trips/{trip}/dropout", ann, {})

    def test_past_trips_are_listed_only_on_request_and_frozen(self):
        later = self.trip(starts_at="2027-06-01T08:00:00Z")
        sooner = self.trip()
        listed = self.ok("GET", "/trips", self.boss)["trips"]
        self.assertEqual([t["id"] for t in listed], [sooner, later])
        self.at(START)
        self.assertEqual(len(self.ok("GET", "/trips", self.boss)["trips"]), 1)
        self.assertEqual(len(self.ok("GET", "/trips?past=true", self.boss)["trips"]), 2)
        self.refused(409, "POST", f"/trips/{sooner}/signup", self.boss, {})

    def test_removing_and_restoring_a_member(self):
        ann, bob = self.member("Ann A"), self.member("Bob B")
        trip = self.trip()
        self.signup(trip, ann)
        self.signup(trip, bob)
        to_ann = len(self.mail(to=ann["email"]))
        self.ok("DELETE", f"/members/{ann['member_id']}", self.boss)
        self.assertEqual(len(self.mail(to=ann["email"])), to_ann)
        self.assertEqual(self.me(trip, bob), {"status": "going"})
        self.refused(401, "GET", "/trips", ann)
        again = self.member("Ann A")
        self.assertEqual(again["member_id"], ann["member_id"])
        self.refused(409, "DELETE", f"/members/{self.boss['member_id']}", self.boss)

    def test_reply_to_falls_back_to_the_club_contact(self):
        (self.data / "config.json").write_text('{"club_contact": "club@example.org"}')
        self.start_app()
        trip = self.ok("POST", "/trips", self.boss,
                       {"title": "t", "starts_at": START, "places": 1, "contacts": []})["id"]
        self.signup(trip, self.boss)
        self.assertEqual(self.mail("signup")[0]["reply_to"], ["club@example.org"])

    def test_bad_config_is_rejected(self):
        for text in ('{"timezone": "Mars/Base"}', '{"reminder_hour": 24}', "[]"):
            (self.data / "config.json").write_text(text)
            with self.assertRaises(ConfigError):
                load_config(os.fspath(self.data), BOSS)


if __name__ == "__main__":
    unittest.main()
