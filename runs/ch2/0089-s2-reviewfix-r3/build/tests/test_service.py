"""End-to-end tests: each starts a real server with its own data folder and clock."""
import contextlib
import json
import os
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request

from club import templates
from club.errors import TemplateError
from club.models import MailKind

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADMIN = "admin@club.example"


class ServiceTest(unittest.TestCase):
    sender = ""
    organiser = ADMIN

    def setUp(self):
        self.data = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.data)
        self.clock("2027-04-01T08:00:00Z")
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.start()
        self.addCleanup(self.stop)
        self.admin = self.login(ADMIN)

    def start(self):
        env = {**os.environ, "PORT": str(self.port), "DATA_DIR": self.data,
               "ORGANISER_EMAIL": self.organiser, "MAIL_SENDER": self.sender}
        self.process = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env,
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        self.fail("server did not start")

    def stop(self):
        self.process.terminate()
        self.process.wait()

    def clock(self, value):
        with open(os.path.join(self.data, "now.txt"), "w") as handle:
            handle.write(value)

    def call(self, method, path, body=None, session=None, expect=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method,
            data=None if body is None else json.dumps(body).encode(),
            headers={"Authorization": f"Bearer {session}"} if session else {})
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                status, reply = response.status, json.load(response)
        except urllib.error.HTTPError as error:
            status, reply = error.code, json.load(error)
        if expect:
            self.assertEqual(status, expect, reply)
        return status, reply

    def mails(self, kind=None, to=None):
        folder = os.path.join(self.data, "outbox")
        found = []
        for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
            with open(os.path.join(folder, name)) as handle:
                found.append(json.load(handle))
        return [m for m in found
                if (kind is None or m["kind"] == kind) and (to is None or m["to"] == to)]

    def login(self, email):
        self.call("POST", "/login/request", {"email": email}, expect=200)
        token = re.search(r"token=([\w-]+)", self.mails("login", email)[-1]["body"]).group(1)
        return self.call("POST", "/login", {"token": token}, expect=200)[1]["session"]

    def member(self, name, organiser=False):
        email = name.split()[0].lower() + "@club.example"
        _, reply = self.call("POST", "/members", {"email": email, "name": name, "phone": "07700",
                             "organiser": organiser}, self.admin, expect=201)
        session = self.login(email)
        return {"id": reply["id"], "email": email, "session": session}

    def trip(self, places=1, starts_at="2027-05-01T08:00:00Z"):
        return self.call("POST", "/trips", {"title": "Box Hill", "starts_at": starts_at,
                         "places": places}, self.admin, expect=201)[1]["id"]

    def act(self, who, trip, action, expect=200, **body):
        return self.call("POST", f"/trips/{trip}/{action}", body, who["session"], expect)[1]

    def show(self, trip, session):
        return self.call("GET", f"/trips/{trip}", session=session, expect=200)[1]


class Bookings(ServiceTest):
    def test_waiting_list_moves_up_and_guests_wait_together(self):
        ann, bob, cat = (self.member(n) for n in ("Ann A", "Bob B", "Cat C"))
        trip = self.trip(places=1)
        self.assertEqual(self.act(ann, trip, "signup")["status"], "going")
        self.assertEqual(self.act(bob, trip, "signup", guest_name="Gil")["position"], 1)
        self.assertEqual(self.act(cat, trip, "signup")["position"], 2)
        self.act(ann, trip, "dropout")
        self.assertEqual(self.show(trip, cat["session"])["you"]["status"], "going")
        self.assertEqual(self.show(trip, bob["session"])["you"]["position"], 1)
        self.assertEqual(len(self.mails("promoted", cat["email"])), 1)
        self.call("PATCH", f"/trips/{trip}", {"places": 3}, self.admin, expect=200)
        self.assertEqual(self.show(trip, self.admin)["places_taken"], 3)

    def test_late_window_needs_accepting(self):
        ann, bob, cat = (self.member(n) for n in ("Ann A", "Bob B", "Cat C"))
        trip = self.trip(places=1)
        self.act(ann, trip, "signup")
        self.act(bob, trip, "signup")
        self.clock("2027-04-30T12:00:00Z")
        self.act(ann, trip, "dropout")
        self.assertEqual(len(self.mails("place_free", bob["email"])), 1)
        self.assertEqual(self.act(cat, trip, "signup")["status"], "waiting")
        self.assertEqual(self.act(bob, trip, "accept")["status"], "going")
        self.act(cat, trip, "accept", expect=409)

    def test_full_trip_refuses_a_late_guest_and_cut_places_remove_nobody(self):
        ann, bob = self.member("Ann A"), self.member("Bob B")
        trip = self.trip(places=2)
        self.act(ann, trip, "signup")
        self.act(bob, trip, "signup")
        self.act(ann, trip, "signup", expect=409, guest_name="Gil")
        self.call("PATCH", f"/trips/{trip}", {"places": 1}, self.admin, expect=200)
        self.assertEqual(self.show(trip, self.admin)["places_taken"], 2)

    def test_what_members_see(self):
        ann, bob = self.member("Ann Archer"), self.member("Bob Brown")
        trip = self.trip(places=2)
        self.act(ann, trip, "signup")
        self.assertNotIn("going", self.show(trip, bob["session"]))
        self.act(bob, trip, "signup")
        self.assertEqual(self.show(trip, bob["session"])["going"],
                         [{"name": "Ann A.", "guests": 0}])
        self.assertIn("phone", self.show(trip, self.admin)["going"][0])

    def test_organiser_acts_for_a_member_and_it_is_logged(self):
        ann = self.member("Ann A")
        trip = self.trip()
        boss = {"session": self.admin}
        self.act(boss, trip, "signup", member_id=ann["id"])
        self.act(boss, trip, "dropout", member_id=ann["id"])
        self.assertEqual(len(self.mails("booked_by_organiser", ann["email"])), 1)
        self.assertEqual(self.mails("dropped_by_organiser")[0]["reply_to"], [ADMIN])
        log = self.call("GET", f"/log?member_id={ann['id']}", session=self.admin)[1]["log"]
        self.assertEqual([e["action"] for e in log][-2:], ["signed_up", "dropped_out"])
        self.call("GET", "/log", session=ann["session"], expect=403)


class Reminders(ServiceTest):
    def test_sent_once_at_nine_club_time_and_after_restart(self):
        ann, bob = self.member("Ann A"), self.member("Bob B")
        trip = self.trip(places=5)
        self.act(ann, trip, "signup")
        self.clock("2027-04-29T07:59:00Z")  # 08:59 in London
        time.sleep(1.2)
        self.assertEqual(self.mails("reminder"), [])
        self.stop()
        self.clock("2027-04-29T08:00:00Z")
        self.start()
        time.sleep(1.2)
        self.assertEqual(len(self.mails("reminder", ann["email"])), 1)
        self.act(bob, trip, "signup")  # late: reminded straight away
        self.assertEqual(len(self.mails("reminder", bob["email"])), 1)
        self.stop()
        self.start()
        time.sleep(1.2)
        self.assertEqual(len(self.mails("reminder")), 2)


    def test_new_time_means_new_reminder_and_cancelling_tells_everyone(self):
        ann, bob = self.member("Ann A"), self.member("Bob B")
        trip = self.trip(places=1)
        self.act(ann, trip, "signup")
        self.act(bob, trip, "signup")
        self.clock("2027-04-30T08:00:00Z")
        time.sleep(1.2)
        self.call("PATCH", f"/trips/{trip}", {"starts_at": "2027-05-02T08:00:00Z"},
                  self.admin, expect=200)
        self.assertEqual(len(self.mails("reminder", ann["email"])), 2)
        self.assertEqual(self.mails("reminder", bob["email"]), [])
        self.call("POST", f"/trips/{trip}/cancel", {}, self.admin, expect=200)
        self.assertEqual({m["to"] for m in self.mails("cancelled")}, {ann["email"], bob["email"]})
        self.assertTrue(self.show(trip, self.admin)["cancelled"])


class Accounts(ServiceTest):
    def test_link_limit_duplicates_and_removal(self):
        ann = self.member("Ann A")  # uses one of the three links
        for _ in range(5):
            self.call("POST", "/login/request", {"email": " ANN@club.example"}, expect=200)
        self.assertEqual(len(self.mails("login", ann["email"])), 3)
        self.call("POST", "/members", {"email": "Ann@Club.example ", "name": "A"},
                  self.admin, expect=409)
        self.call("DELETE", f"/members/{ann['id']}", session=self.admin, expect=200)
        self.call("GET", "/trips", session=ann["session"], expect=401)

    def test_last_organiser_stays(self):
        self.call("DELETE", "/members/1", session=self.admin, expect=409)
        self.call("PATCH", "/members/1", {"organiser": False}, self.admin, expect=409)


class MailDown(ServiceTest):
    sender = "tests.failing_sender:FailingSender"

    def outage(self, down):
        flag = os.path.join(self.data, "mail-down")
        if down:
            with open(flag, "w"):
                pass
        else:
            os.remove(flag)

    def failures(self):
        return self.call("GET", "/mail/failures", session=self.admin, expect=200)[1]["failures"]

    def signed_up_while_down(self):
        ann = self.member("Ann A")
        trip = self.trip()
        self.outage(True)
        self.assertEqual(self.act({"session": self.admin}, trip, "signup",
                                  member_id=ann["id"])["status"], "going")
        return ann, trip

    def test_action_goes_through_and_a_corrected_address_gets_the_mail(self):
        ann, trip = self.signed_up_while_down()
        self.assertEqual([f["to"] for f in self.failures()], [ann["email"]])
        self.call("PATCH", f"/members/{ann['id']}", {"email": "new@club.example"},
                  self.admin, expect=200)
        self.outage(False)
        self.call("PATCH", f"/members/{ann['id']}", {"email": "ann2@club.example"},
                  self.admin, expect=200)
        self.assertEqual(len(self.mails("booked_by_organiser", "ann2@club.example")), 1)
        self.assertEqual(self.failures(), [])

    def test_trip_news_is_retried_until_the_start_then_stays_listed(self):
        ann, trip = self.signed_up_while_down()
        self.clock("2027-04-10T08:00:00Z")  # well past mail_retry_days
        time.sleep(1.2)
        self.assertTrue(self.failures()[0]["will_retry"])
        self.clock("2027-05-01T09:00:00Z")
        time.sleep(1.2)
        found = [f for f in self.failures() if f["kind"] == "booked_by_organiser"]
        self.assertEqual([(f["to"], f["will_retry"]) for f in found], [(ann["email"], False)])

    def test_login_link_is_not_kept_or_shown(self):
        ann = self.member("Ann A")
        self.outage(True)
        self.call("POST", "/login/request", {"email": ann["email"]}, expect=200)
        self.assertNotIn("token=", json.dumps(self.failures()))
        with contextlib.closing(sqlite3.connect(os.path.join(self.data, "club.db"))) as db:
            self.assertNotIn("token=", "\n".join(db.iterdump()))


class LateWindow(ServiceTest):
    def full_trip_with_waiting(self, places=1, **bob):
        people = [self.member(n) for n in ("Ann A", "Bob B", "Cat C")]
        ann, waiter, cat = people
        trip = self.trip(places=places)
        self.act(ann, trip, "signup")
        self.act(waiter, trip, "signup", **bob)
        self.clock("2027-04-30T12:00:00Z")
        return ann, waiter, cat, trip

    def test_newcomer_gets_no_way_round_those_already_waiting(self):
        ann, bob, cat, trip = self.full_trip_with_waiting()
        self.act(ann, trip, "dropout")
        self.assertIn("accept_from", self.act(cat, trip, "signup"))
        self.act(cat, trip, "accept", expect=409)
        self.clock("2027-04-30T13:01:00Z")
        time.sleep(1.2)
        self.assertEqual(len(self.mails("place_free", cat["email"])), 1)
        self.assertEqual(self.act(cat, trip, "accept")["status"], "going")

    def test_late_guest_cannot_take_an_offered_place(self):
        ann, bob, cat, trip = self.full_trip_with_waiting(places=1)
        self.call("PATCH", f"/trips/{trip}", {"places": 2}, self.admin, expect=200)
        self.act(ann, trip, "signup", expect=409, guest_name="Gil")
        self.assertEqual(self.act(bob, trip, "accept")["status"], "going")

    def test_pair_is_told_and_told_again_when_it_fits(self):
        ann, bob, cat, trip = self.full_trip_with_waiting(guest_name="Gil")
        self.act(ann, trip, "dropout")
        self.assertEqual(len(self.mails("place_free_with_guest", bob["email"])), 1)
        self.act(bob, trip, "dropout", guest_only=True)
        self.assertEqual(len(self.mails("place_free", bob["email"])), 1)
        self.assertEqual(len(self.mails("late_place_organiser")), 2)

    def test_organisers_hear_of_a_late_drop_out_with_nobody_waiting(self):
        ann = self.member("Ann A")
        trip = self.trip()
        self.act(ann, trip, "signup")
        self.clock("2027-04-30T18:00:00Z")
        self.act(ann, trip, "dropout")
        [mail] = self.mails("late_place_organiser", ADMIN)
        self.assertIn("Nobody is on the waiting list", mail["body"])


class Operations(ServiceTest):
    def test_removed_first_organiser_gets_no_replies(self):
        sue = self.member("Sue S", organiser=True)
        ann = self.member("Ann A")
        self.call("DELETE", "/members/1", session=sue["session"], expect=200)
        trip = self.call("POST", "/trips", {"title": "T", "places": 1,
                         "starts_at": "2027-05-01T08:00:00Z"}, sue["session"], expect=201)[1]["id"]
        self.call("PATCH", f"/trips/{trip}", {"contacts": []}, sue["session"], expect=200)
        self.call("POST", f"/trips/{trip}/signup", {"member_id": ann["id"]}, sue["session"],
                  expect=200)
        self.assertEqual(self.mails("booked_by_organiser")[0]["reply_to"], [sue["email"]])

    def test_unknown_setting_is_reported(self):
        path = os.path.join(self.data, "config.json")
        with open(path, "w") as handle:
            json.dump({"reminder_dais": 3}, handle)
        status = self.call("GET", "/status", session=self.admin, expect=200)[1]
        self.assertIn("reminder_dais", status["config"]["error"])
        self.assertIn("config", self.call("GET", "/health")[1]["degraded"])

    def test_mistyped_template_holds_the_mail(self):
        words = {"name": "A", "trip": "T", "when": "now", "site": "s", "summary": "x",
                 "old_title": "o", "reason": "", "free": "1", "what": "w", "waiting": "w",
                 "club_contact": "c", "link": "http://l", "days": "7"}
        for kind in MailKind:  # every shipped template renders
            templates.render(kind, words)
        del words["when"]
        with self.assertRaises(TemplateError):
            templates.render(MailKind.REMINDER, words)

    def test_reason_and_moving_back_to_the_old_date(self):
        ann = self.member("Ann A")
        trip = self.trip()
        self.act(ann, trip, "signup")
        self.clock("2027-04-29T09:00:00Z")
        time.sleep(1.2)
        for day in ("02", "01"):
            self.call("PATCH", f"/trips/{trip}", {"starts_at": f"2027-05-{day}T08:00:00Z"},
                      self.admin, expect=200)
            self.clock("2027-04-30T09:00:00Z")
            time.sleep(1.2)
        self.assertEqual(len(self.mails("reminder", ann["email"])), 3)
        self.call("POST", f"/trips/{trip}/cancel", {"reason": "Path flooded"}, self.admin,
                  expect=200)
        self.assertIn("Path flooded", self.mails("cancelled")[0]["body"])

    def test_organiser_address_can_be_corrected_before_first_login(self):
        self.stop()
        shutil.rmtree(self.data)
        os.mkdir(self.data)
        self.clock("2027-04-01T08:00:00Z")
        self.organiser = "typo@club.example"
        self.start()
        self.stop()
        self.organiser = ADMIN
        self.start()
        self.assertTrue(self.login(ADMIN))

    def test_malformed_input_is_refused(self):
        for method, path, body in (
                ("POST", "/login", {"token": 5}), ("GET", "/log?trip_id=x", None),
                ("GET", "/trips?past=maybe", None), ("POST", "/logout", {"everywhere": "yes"}),
                ("POST", "/trips/1/signup", {"over_limit": 1}),
                ("POST", "/trips/1/signup", {"member_id": 10**30})):
            self.assertEqual(self.call(method, path, body, self.admin)[0], 400, path)


if __name__ == "__main__":
    unittest.main()
