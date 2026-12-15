import json
import tempfile
import unittest
from pathlib import Path

from helpers import BOSS, Server


class ClubTestCase(unittest.TestCase):
    config = None

    def setUp(self):
        self.s = Server(config=self.config)
        self.addCleanup(self.s.stop)
        self.boss = self.s.login(BOSS)

    def member(self, name, email=None, organiser=False):
        email = email or f"{name.lower().replace(' ', '.')}@example.org"
        status, reply = self.s.call("POST", "/members", {"email": email, "name": name, "phone": "0123", "organiser": organiser}, self.boss)
        self.assertEqual(status, 201, reply)
        return reply["id"], self.s.login(email)

    def trip(self, places=2, starts="2027-05-10T08:00:00Z", **extra):
        status, reply = self.s.call("POST", "/trips", {"title": "Ben Nevis", "starts_at": starts, "places": places, **extra}, self.boss)
        self.assertEqual(status, 201, reply)
        return reply["id"]

    def signup(self, session, trip, **body):
        return self.s.call("POST", f"/trips/{trip}/signup", body, session)

    def drop(self, session, trip, **body):
        return self.s.call("POST", f"/trips/{trip}/dropout", body, session)

    def kinds(self, to=None):
        return [m["kind"] for m in self.s.mails(**({"to": to} if to else {}))]


class TestBasics(ClubTestCase):
    def test_login_flow_and_privacy(self):
        self.assertEqual(self.s.call("GET", "/trips")[0], 401)
        self.assertEqual(self.s.call("POST", "/login", {"token": "nope"})[1]["message"], "This link doesn't work. Ask for a new one.")
        before = len(self.s.mails())
        self.assertEqual(self.s.call("POST", "/login/request", {"email": "stranger@example.org"}), (200, {"ok": True}))
        self.assertEqual(len(self.s.mails()), before)

    def test_login_limit_three_an_hour_case_insensitive(self):
        for variant in ("Boss@Example.org", " boss@example.org", "BOSS@example.org", "boss@example.org"):
            self.s.call("POST", "/login/request", {"email": variant})
        self.assertEqual(len(self.s.mails(kind="login")), 3 + 0)  # one from setUp's login + two more
        self.s.set_time("2027-05-01T09:01:00Z")
        self.s.call("POST", "/login/request", {"email": BOSS})
        self.assertEqual(len(self.s.mails(kind="login")), 4)

    def test_link_valid_seven_days_reusable(self):
        self.s.call("POST", "/login/request", {"email": BOSS})
        token = self.s.mails(kind="login")[-1]["body"].split("token=")[1].split()[0]
        self.assertEqual(self.s.call("POST", "/login", {"token": token})[0], 200)
        self.assertEqual(self.s.call("POST", "/login", {"token": token})[0], 200)
        self.s.set_time("2027-05-09T08:00:01Z")
        self.assertEqual(self.s.call("POST", "/login", {"token": token})[0], 401)

    def test_members_rules(self):
        status, _ = self.s.call("POST", "/members", {"email": " BOSS@example.org", "name": "X"}, self.boss)
        self.assertEqual(status, 409)
        mid, session = self.member("Mary O'Brien")
        self.assertEqual(self.s.call("POST", "/members", {"email": "z@example.org", "name": "Z"}, session)[0], 403)
        self.assertEqual(self.s.call("DELETE", f"/members/{mid}", None, self.boss)[0], 200)
        self.assertEqual(self.s.call("DELETE", f"/members/{mid}", None, self.boss)[0], 200)
        self.assertEqual(self.s.call("GET", "/trips", None, session)[0], 401)
        status, reply = self.s.call("POST", "/members", {"email": "mary.o'brien@example.org", "name": "Mary B", "phone": ""}, self.boss)
        self.assertEqual((status, reply["id"]), (201, mid))
        # the last organiser cannot go
        self.assertEqual(self.s.call("DELETE", "/members/1", None, self.boss)[0], 409)
        self.assertEqual(self.s.call("PATCH", "/members/1", {"organiser": False}, self.boss)[0], 409)

    def test_trip_validation(self):
        for bad in ({"places": 0}, {"places": "3"}, {"title": " "}, {"starts_at": "2027-04-01T08:00:00Z"}, {"starts_at": "soon"}):
            body = {"title": "T", "starts_at": "2027-05-10T08:00:00Z", "places": 2, **bad}
            status, reply = self.s.call("POST", "/trips", body, self.boss)
            self.assertEqual(status, 400, bad)
            self.assertIn("message", reply)
            self.assertEqual(list(reply), ["message"])


class TestSignups(ClubTestCase):
    def test_full_trip_waiting_and_promotion(self):
        t = self.trip(places=1)
        _, a = self.member("Ann Able")
        bid, b = self.member("Bob Best")
        self.assertEqual(self.signup(a, t), (200, {"status": "going"}))
        self.assertEqual(self.signup(a, t), (200, {"status": "going"}))
        self.assertEqual(self.signup(b, t), (200, {"status": "waiting", "position": 1}))
        self.assertEqual(self.signup(b, t), (200, {"status": "waiting", "position": 1}))
        self.assertEqual(self.drop(a, t), (200, {"status": "none"}))
        self.assertEqual(self.drop(a, t), (200, {"status": "none"}))
        self.assertIn("promoted", self.kinds("bob.best@example.org"))
        view = self.s.call("GET", f"/trips/{t}", None, self.boss)[1]
        self.assertEqual([p["member_id"] for p in view["going"]], [bid])
        self.assertEqual(view["places_taken"], 1)

    def test_member_view_hides_details(self):
        t = self.trip(places=3)
        _, a = self.member("Mary O'Brien")
        _, b = self.member("Bob Best")
        self.signup(a, t, guest_name="Pat")
        view = self.s.call("GET", f"/trips/{t}", None, b)[1]
        self.assertNotIn("going", view)
        self.assertEqual(view["me"], {"status": "none"})
        view = self.s.call("GET", f"/trips/{t}", None, a)[1]
        self.assertEqual(view["going"], [{"name": "Mary O. + guest"}])
        self.assertEqual(view["places_taken"], 2)
        admin = self.s.call("GET", f"/trips/{t}", None, self.boss)[1]
        self.assertEqual(admin["going"][0]["guest_name"], "Pat")
        self.assertEqual(admin["going"][0]["phone"], "0123")

    def test_guest_rules(self):
        t = self.trip(places=2)
        _, a = self.member("Ann Able")
        _, b = self.member("Bob Best")
        self.signup(a, t)
        self.signup(b, t)
        status, reply = self.signup(a, t, guest_name="Pat")
        self.assertEqual(status, 409)
        self.assertEqual(self.s.call("GET", f"/trips/{t}", None, a)[1]["me"], {"status": "going"})
        self.drop(b, t)
        self.assertEqual(self.signup(a, t, guest_name="Pat"), (200, {"status": "going", "guest_name": "Pat"}))
        self.assertEqual(self.signup(a, t, guest_name="Sam")[0], 409)

    def test_guest_passed_over_keeps_turn(self):
        t = self.trip(places=2)
        _, a = self.member("Ann Able")
        _, b = self.member("Bob Best")
        _, c = self.member("Cy Clark")
        _, d = self.member("Di Dunn")
        self.signup(a, t); self.signup(b, t)
        self.assertEqual(self.signup(c, t, guest_name="G"), (200, {"status": "waiting", "position": 1, "guest_name": "G"}))
        self.assertEqual(self.signup(d, t)[1]["position"], 2)
        self.drop(a, t)
        view = self.s.call("GET", f"/trips/{t}", None, self.boss)[1]
        self.assertEqual([p["name"] for p in view["waiting"]], ["Cy Clark"])
        self.assertEqual(len(view["going"]), 2)
        self.assertEqual(self.s.call("GET", f"/trips/{t}", None, d)[1]["me"]["status"], "going")  # d fits one place
        self.drop(b, t)  # still only one free: Cy and guest keep waiting, first in line
        view = self.s.call("GET", f"/trips/{t}", None, self.boss)[1]
        self.assertEqual([p["name"] for p in view["waiting"]], ["Cy Clark"])
        self.drop(d, t)  # two free: Cy and guest move up together
        view = self.s.call("GET", f"/trips/{t}", None, self.boss)[1]
        self.assertEqual([p["name"] for p in view["going"]], ["Cy Clark"])
        self.assertEqual(view["places_taken"], 2)

    def test_organiser_acts_for_member_and_log(self):
        t = self.trip(places=1)
        mid, a = self.member("Ann Able")
        self.assertEqual(self.signup(a, t, member_id=1)[0], 403)
        self.assertEqual(self.signup(self.boss, t, member_id=mid), (200, {"status": "going"}))
        self.assertEqual(self.kinds("ann.able@example.org")[-1], "organiser_action")
        self.drop(self.boss, t, member_id=mid)
        log = self.s.call("GET", "/log", None, self.boss)[1]["log"]
        self.assertEqual([e["action"] for e in log if e["trip_id"] == t], ["trip_created", "signup", "dropout"])
        self.assertEqual(log[-1]["by"], BOSS)
        self.assertEqual(log[-1]["member"], "ann.able@example.org")
        self.assertEqual(set(log[-1]), {"at", "by", "action", "member", "trip_id"})

    def test_reduce_places_leaves_overfull(self):
        t = self.trip(places=2)
        _, a = self.member("Ann Able")
        _, b = self.member("Bob Best")
        _, c = self.member("Cy Clark")
        self.signup(a, t); self.signup(b, t)
        self.assertEqual(self.s.call("PATCH", f"/trips/{t}", {"places": 1}, self.boss)[0], 200)
        view = self.s.call("GET", f"/trips/{t}", None, self.boss)[1]
        self.assertEqual((view["places"], view["places_taken"]), (1, 2))
        self.assertEqual(self.signup(c, t)[1]["status"], "waiting")
        self.s.call("PATCH", f"/trips/{t}", {"places": 3}, self.boss)
        self.assertEqual(self.s.call("GET", f"/trips/{t}", None, c)[1]["me"]["status"], "going")

    def test_started_and_cancelled(self):
        t = self.trip()
        _, a = self.member("Ann Able")
        self.signup(a, t)
        self.s.set_time("2027-05-10T08:00:00Z")
        for call in (self.signup(a, t), self.drop(a, t)):
            self.assertEqual(call[0], 409)
            self.assertIn("started", call[1]["message"])
        self.assertEqual(self.s.call("GET", f"/trips/{t}", None, a)[1]["me"]["status"], "going")
        self.assertEqual(self.s.call("GET", "/trips", None, a)[1]["trips"], [])
        self.assertEqual(len(self.s.call("GET", "/trips?include_past=true", None, a)[1]["trips"]), 1)

    def test_cancel_mails_everyone_and_stays_listed(self):
        t = self.trip(places=1)
        _, a = self.member("Ann Able")
        _, b = self.member("Bob Best")
        self.signup(a, t); self.signup(b, t)
        status, reply = self.s.call("POST", f"/trips/{t}/cancel", {"reason": "Storm"}, self.boss)
        self.assertEqual((status, reply["cancelled"]), (200, True))
        mails = self.s.mails(kind="cancelled")
        self.assertEqual(len(mails), 2)
        self.assertIn("Storm", mails[0]["body"])
        self.assertEqual(mails[0]["reply_to"], [BOSS])
        self.assertTrue(self.s.call("GET", "/trips", None, a)[1]["trips"][0]["cancelled"])
        self.assertEqual(self.signup(a, t)[0], 409)

    def test_removed_member_frees_place(self):
        t = self.trip(places=1)
        aid, a = self.member("Ann Able")
        _, b = self.member("Bob Best")
        self.signup(a, t); self.signup(b, t)
        self.s.call("DELETE", f"/members/{aid}", None, self.boss)
        self.assertEqual(self.s.call("GET", f"/trips/{t}", None, b)[1]["me"]["status"], "going")
        self.assertNotIn("removed", self.kinds("ann.able@example.org"))
        self.assertEqual(self.kinds("ann.able@example.org"), ["login", "signup"])


class TestLateWindow(ClubTestCase):
    def test_free_place_is_offered_not_given(self):
        t = self.trip(places=1, starts="2027-05-01T20:00:00Z")  # 12h away: late
        _, a = self.member("Ann Able")
        _, b = self.member("Bob Best")
        _, c = self.member("Cy Clark")
        self.signup(a, t); self.signup(b, t); self.signup(c, t)
        self.drop(a, t)
        self.assertEqual(self.s.call("GET", f"/trips/{t}", None, b)[1]["me"], {"status": "offered", "position": 1})
        self.assertEqual(len(self.s.mails(kind="late_place_free")), 3)  # boss, b, c
        for m in self.s.mails(kind="late_place_free", to=BOSS):
            self.assertNotIn("Bob", m["body"])
        self.assertEqual(self.s.call("POST", f"/trips/{t}/accept", {}, c), (200, {"status": "going"}))
        self.assertEqual(self.s.call("POST", f"/trips/{t}/accept", {}, b)[0], 409)
        self.assertEqual(self.s.call("GET", f"/trips/{t}", None, b)[1]["me"], {"status": "waiting", "position": 1})
        self.assertEqual(len(self.s.mails(kind="late_place_taken")), 1)

    def test_outsider_can_take_late_place(self):
        t = self.trip(places=1, starts="2027-05-01T20:00:00Z")
        _, a = self.member("Ann Able")
        _, d = self.member("Di Dunn")
        self.signup(a, t)
        self.drop(a, t)
        self.assertEqual(self.signup(d, t), (200, {"status": "going"}))


class TestMailAndTime(ClubTestCase):
    def test_reminder_on_time_once_and_after_move(self):
        t = self.trip(places=2, starts="2027-05-10T08:00:00Z")
        _, a = self.member("Ann Able")
        self.signup(a, t)
        self.s.set_time("2027-05-08T07:59:00Z")  # 09:00 BST is 08:00Z
        self.assertFalse(self.s.wait_for(lambda: self.s.mails(kind="reminder"), 1))
        self.s.set_time("2027-05-08T08:00:00Z")
        self.assertTrue(self.s.wait_for(lambda: len(self.s.mails(kind="reminder")) == 1, 2))
        mail = self.s.mails(kind="reminder")[0]
        self.assertIn("Mon 10 May 2027 at 09:00", mail["body"])
        self.s.set_time("2027-05-08T12:00:00Z")
        self.assertFalse(self.s.wait_for(lambda: len(self.s.mails(kind="reminder")) > 1, 1))
        # late sign-up gets one straight away
        _, b = self.member("Bob Best")
        self.signup(b, t)
        self.assertEqual(len(self.s.mails(kind="reminder", to="bob.best@example.org")), 1)

    def test_reminder_sent_after_restart(self):
        t = self.trip(places=2, starts="2027-05-10T08:00:00Z")
        _, a = self.member("Ann Able")
        self.signup(a, t)
        self.s.stop()
        self.s.set_time("2027-05-09T08:00:00Z")
        self.s.start()
        self.assertTrue(self.s.wait_for(lambda: len(self.s.mails(kind="reminder")) == 1, 2))
        self.s.stop(); self.s.start()
        self.assertFalse(self.s.wait_for(lambda: len(self.s.mails(kind="reminder")) > 1, 1))

    def test_title_change_mail_and_sender_failure(self):
        t = self.trip()
        _, a = self.member("Ann Able")
        self.signup(a, t)
        before = len(self.s.mails(kind="trip_changed"))
        self.s.call("PATCH", f"/trips/{t}", {"title": "Snowdon"}, self.boss)
        self.assertEqual(len(self.s.mails(kind="trip_changed")), before + 1)
        self.s.call("PATCH", f"/trips/{t}", {"places": 5}, self.boss)
        self.assertEqual(len(self.s.mails(kind="trip_changed")), before + 1)

    def test_template_edit_and_breakage(self):
        t = self.trip()
        _, a = self.member("Ann Able")
        path = Path(__file__).resolve().parent.parent / "templates" / "signup.txt"
        original = path.read_text()
        self.addCleanup(path.write_text, original)
        path.write_text("Subject: Hi {name}\n\nSee you at {title}\n")
        self.signup(a, t)
        mail = self.s.mails(kind="signup")[0]
        self.assertEqual((mail["subject"], mail["body"]), ("Hi Ann Able", "See you at Ben Nevis\n"))
        path.write_text("Subject: {nonsense}\n\nbody")
        self.drop(a, t); self.signup(a, t)
        self.assertIn("You're going on Ben Nevis", self.s.mails(kind="signup")[1]["subject"])


class TestFailingSender(unittest.TestCase):
    def test_failed_mail_is_listed_and_retried(self):
        folder = Path(tempfile.mkdtemp())
        (folder / "flaky_sender.py").write_text(
            "import os, json\nsent=[]\n"
            "def send(message):\n"
            "    if os.path.exists(os.environ['DATA_DIR'] + '/down'):\n        raise OSError('mail service down')\n"
            "    open(os.environ['DATA_DIR'] + '/sent.jsonl', 'a').write(json.dumps(message) + '\\n')\n")
        data = Path(tempfile.mkdtemp())
        (data / "down").write_text("")
        s = Server(data_dir=data, extra_env={"MAIL_SENDER": "flaky_sender", "PYTHONPATH": str(folder)})
        self.addCleanup(s.stop)
        s.call("POST", "/login/request", {"email": BOSS})
        failures = None
        # nobody can log in without mail, so read the failure list through the data folder instead
        state = json.loads((data / "state.json").read_text())
        self.assertEqual(state["mail_queue"][0]["attempts"], 1)
        (data / "down").unlink()
        s.set_time("2027-05-01T08:16:00Z")
        self.assertTrue(s.wait_for(lambda: (data / "sent.jsonl").exists()))
        self.assertEqual(json.loads((data / "state.json").read_text())["mail_queue"], [])


if __name__ == "__main__":
    unittest.main()
