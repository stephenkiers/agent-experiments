"""Tests of the service's rules, from HTTP request to outbox: `python3 -m unittest`."""
import io
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path

from club.web import handler_for, open_store, run_timer

BOSS = "boss@example.org"


class InMemorySocket:
    """Stands in for a connection, so the tests run the real handler without a port."""

    def __init__(self, request: bytes):
        self.request, self.sent = request, b""

    def makefile(self, *args, **kwargs):
        return io.BytesIO(self.request)

    def sendall(self, data):
        self.sent += bytes(data)

    def settimeout(self, seconds):
        pass


class ServiceTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name) / "data"
        self.data.mkdir()
        self.clock("2027-04-01T12:00:00Z")
        store = open_store(self.data, BOSS)
        self.handler = handler_for(store)
        stop = threading.Event()
        timer = threading.Thread(target=run_timer, args=(store, stop))
        timer.start()

        def shut_down():
            stop.set()
            timer.join()
            store.db.close()

        self.addCleanup(shut_down)
        self.boss = self.log_in(BOSS)
        self.count = 0

    # helpers
    def clock(self, text):
        (self.data / "now.txt").write_text(text)

    def call(self, method, path, body=None, session=None, expect=200):
        data = b"" if body is None else json.dumps(body).encode()
        head = f"{method} {path} HTTP/1.1\r\nContent-Length: {len(data)}\r\nConnection: close\r\n"
        if session:
            head += f"Authorization: Bearer {session}\r\n"
        socket = InMemorySocket(head.encode() + b"\r\n" + data)
        self.handler(socket, ("127.0.0.1", 0), None)
        head, _, payload = socket.sent.partition(b"\r\n\r\n")
        status, reply = int(head.split()[1]), json.loads(payload)
        self.assertEqual(expect, status, reply)
        return reply

    def mail(self, to=None, kind=None):
        messages = [json.loads(p.read_text())
                    for p in sorted((self.data / "outbox").glob("*.json"))]
        return [m for m in messages
                if (to is None or m["to"] == to) and (kind is None or m["kind"] == kind)]

    def log_in(self, email):
        self.call("POST", "/login/request", {"email": email})
        token = self.mail(email, "login")[-1]["body"].split("token=")[1].split()[0]
        return self.call("POST", "/login", {"token": token})["session"]

    def member(self, name="Mary Oliver"):
        self.count += 1
        email = f"m{self.count}@example.org"
        member_id = self.call("POST", "/members", {"email": email, "name": name, "phone": "0700"},
                              self.boss, 201)["id"]
        return {"id": member_id, "email": email, "session": self.log_in(email)}

    def trip(self, places=1, starts_at="2027-05-01T08:00:00Z"):
        return self.call("POST", "/trips", {"title": "Ridge", "starts_at": starts_at,
                                            "places": places}, self.boss, 201)["id"]

    def act(self, what, trip, member, body=None, expect=200):
        return self.call("POST", f"/trips/{trip}/{what}", body or {}, member["session"], expect)

    def view(self, trip, session=None):
        return self.call("GET", f"/trips/{trip}", session=session or self.boss)

    def going(self, trip):
        return [p["member_id"] for p in self.view(trip)["going"]]

    # tests
    def test_waiting_list_moves_up_automatically(self):
        a, b, trip = self.member(), self.member(), self.trip()
        self.assertEqual({"status": "going"}, self.act("signup", trip, a))
        self.assertEqual({"status": "waiting", "position": 1}, self.act("signup", trip, b))
        self.act("dropout", trip, a)
        self.assertEqual([b["id"]], self.going(trip))
        self.assertEqual(1, len(self.mail(b["email"], "place")))

    def test_late_window_offers_place_and_first_to_accept_wins(self):
        a, b, c, newcomer = (self.member() for _ in range(4))
        trip = self.trip()
        for person in (a, b, c):
            self.act("signup", trip, person)
        self.clock("2027-04-30T12:00:00Z")
        self.act("dropout", trip, a)
        self.assertEqual([], self.going(trip))
        self.assertEqual(1, len(self.mail(b["email"], "offer")))
        self.assertEqual(1, len(self.mail(c["email"], "offer")))
        self.assertEqual(1, len(self.mail(BOSS, "organiser")))
        self.assertEqual("waiting", self.act("signup", trip, newcomer)["status"])
        self.act("accept", trip, newcomer, expect=409)
        self.act("accept", trip, c)
        self.act("accept", trip, b, expect=409)
        self.assertEqual([c["id"]], self.going(trip))
        self.assertEqual(1, len(self.mail(c["email"], "reminder")))
        self.act("dropout", trip, c)
        self.assertEqual(2, len(self.mail(b["email"], "offer")))

    def test_pair_keeps_its_turn_while_a_single_takes_one_place(self):
        a, b, pair, single = (self.member() for _ in range(4))
        trip = self.trip(places=2)
        self.act("signup", trip, a)
        self.act("signup", trip, b)
        self.act("signup", trip, pair, {"guest_name": "Sam Poe"})
        self.act("signup", trip, single)
        self.act("dropout", trip, a)
        self.assertEqual([b["id"], single["id"]], self.going(trip))
        self.act("dropout", trip, b)
        self.act("dropout", trip, single)
        self.assertEqual([pair["id"]], self.going(trip))
        self.assertEqual(2, self.view(trip)["places_taken"])

    def test_guest_is_refused_on_a_full_trip_and_can_be_removed(self):
        a, b, trip = self.member(), self.member(), self.trip(places=2)
        self.act("signup", trip, a)
        self.act("signup", trip, b)
        self.act("signup", trip, a, {"guest_name": "Sam"}, expect=409)
        self.assertEqual([a["id"], b["id"]], self.going(trip))
        self.act("dropout", trip, b)
        self.act("signup", trip, a, {"guest_name": "Sam"})
        self.act("signup", trip, b)
        self.act("dropout", trip, a, {"guest_only": True})
        self.assertEqual([a["id"], b["id"]], self.going(trip))

    def test_fewer_places_removes_nobody(self):
        a, b, c, trip = self.member(), self.member(), self.member(), self.trip(places=2)
        self.act("signup", trip, a)
        self.act("signup", trip, b)
        self.call("PATCH", f"/trips/{trip}", {"places": 1}, self.boss)
        self.assertEqual(2, self.view(trip)["places_taken"])
        self.assertEqual("waiting", self.act("signup", trip, c)["status"])
        self.act("dropout", trip, a)
        self.assertEqual([b["id"]], self.going(trip))

    def test_reminder_at_nine_club_time_once_and_again_for_a_new_date(self):
        a, trip = self.member(), self.trip()
        self.act("signup", trip, a)
        self.clock("2027-04-29T07:59:00Z")  # 08:59 in London
        time.sleep(1)
        self.assertEqual([], self.mail(kind="reminder"))
        self.clock("2027-04-29T08:00:00Z")
        time.sleep(1.5)
        self.assertEqual(1, len(self.mail(a["email"], "reminder")))
        self.act("dropout", trip, a)
        self.act("signup", trip, a)
        self.assertEqual(1, len(self.mail(a["email"], "reminder")))
        self.call("PATCH", f"/trips/{trip}", {"starts_at": "2027-05-08T08:00:00Z"}, self.boss)
        self.clock("2027-05-06T08:00:00Z")
        time.sleep(1.5)
        self.assertEqual(2, len(self.mail(a["email"], "reminder")))

    def test_members_see_short_names_and_no_phones(self):
        a, b, c = self.member("Ann Lee"), self.member(), self.member()
        trip = self.trip(places=2)
        self.act("signup", trip, a)
        self.act("signup", trip, b)
        self.assertEqual([{"name": "Mary O."}], self.view(trip, a["session"])["going"])
        outsider = self.view(trip, c["session"])
        self.assertNotIn("going", outsider)
        self.assertNotIn("0700", json.dumps(outsider))

    def test_removed_member_is_logged_out_and_place_passes_on(self):
        a, b, trip = self.member(), self.member(), self.trip()
        self.act("signup", trip, a)
        self.act("signup", trip, b)
        self.call("DELETE", f"/members/{a['id']}", session=self.boss)
        self.call("GET", "/trips", session=a["session"], expect=401)
        self.assertEqual([b["id"]], self.going(trip))
        again = self.call("POST", "/members", {"email": a["email"].upper(), "name": "Back"},
                          self.boss, 201)
        self.assertEqual(a["id"], again["id"])

    def test_cancelled_stays_listed_and_past_is_left_out(self):
        a, trip = self.member(), self.trip()
        self.act("signup", trip, a)
        self.call("POST", f"/trips/{trip}/cancel", session=self.boss)
        self.assertEqual(1, len(self.mail(a["email"], "cancelled")))
        listed = self.call("GET", "/trips", session=a["session"])["trips"]
        self.assertTrue(listed[0]["cancelled"])
        self.clock("2027-05-02T00:00:00Z")
        self.assertEqual([], self.call("GET", "/trips", session=a["session"])["trips"])
        past = self.call("GET", "/trips?past=true", session=a["session"])["trips"]
        self.assertEqual(1, len(past))

    def test_logging_in(self):
        sent = len(self.mail())
        self.call("POST", "/login/request", {"email": "stranger@example.org"})
        self.assertEqual(sent, len(self.mail()))
        self.call("POST", "/login/request", {"email": " Boss@Example.ORG "})
        token = self.mail(BOSS)[-1]["body"].split("token=")[1].split()[0]
        self.clock("2027-04-08T11:59:00Z")
        self.call("POST", "/login", {"token": token})
        self.call("POST", "/login", {"token": token})
        self.clock("2027-04-08T12:00:00Z")
        self.call("POST", "/login", {"token": token}, expect=401)
        self.clock("2027-06-30T12:00:00Z")
        self.call("GET", "/me", session=self.boss, expect=401)

    def test_bad_requests_are_refused(self):
        a = self.member()
        self.call("POST", "/trips", {}, a["session"], 403)
        self.call("POST", "/trips", {"title": "x", "starts_at": "soon", "places": 1},
                  self.boss, 400)
        self.call("POST", "/members", {"email": "M1@example.org", "name": "Twin"}, self.boss, 409)
        self.call("GET", "/nowhere", session=self.boss, expect=404)
        me = self.call("GET", "/me", session=self.boss)
        self.call("DELETE", f"/members/{me['id']}", session=self.boss, expect=409)


if __name__ == "__main__":
    unittest.main()
