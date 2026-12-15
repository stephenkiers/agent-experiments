"""Behaviour tests for the club service.

They run each request through club.web.handle(), the same function the HTTP
handler calls, against a temporary DATA_DIR. The clock is moved by writing
now.txt, as the tests will do. Run with:

    python3 -m unittest discover -s tests -v
"""

import json
import os
import re
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from club.clock import Clock  # noqa: E402
from club.config import load_config  # noqa: E402
from club.errors import StartupError  # noqa: E402
from club.mail import OutboxSender  # noqa: E402
from club.service import Club  # noqa: E402
from club.web import handle  # noqa: E402
from club.wording import Wording  # noqa: E402

ORGANISER = "org@example.org"
TRIP_START = "2027-05-10T08:00:00Z"  # 09:00 British summer time, Monday 10 May 2027


class FlakySender:
    """A mail sender that fails while `fail` is set, to test retries."""

    def __init__(self):
        self.fail = True
        self.sent = []

    def send(self, message):
        if self.fail:
            raise OSError("the mail service is down")
        self.sent.append(message)


class ClubTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.data = os.path.join(self.tmp, "data")
        os.makedirs(self.data)
        self.set_now("2027-05-01T08:00:00Z")
        self.club = self.make_club()
        self.org = self.login(ORGANISER)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    # ---------------------------------------------------------- helpers

    def make_club(self, sender=None):
        config = load_config(self.data)
        wording = Wording(os.path.join(self.tmp, "templates"))
        wording.ensure_files()
        sender = sender or OutboxSender(os.path.join(self.data, "outbox"))
        return Club(self.data, config, sender, wording, Clock(self.data), ORGANISER)

    def set_now(self, text):
        path = os.path.join(self.data, "now.txt")
        with open(path + ".tmp", "w", encoding="utf-8") as handle_:
            handle_.write(text + "\n")
        os.replace(path + ".tmp", path)

    def call(self, method, path, body=None, token=None):
        raw = json.dumps(body).encode("utf-8") if body is not None else b""
        auth = f"Bearer {token}" if token else None
        return handle(self.club, method, path, auth, raw)

    def ok(self, method, path, body=None, token=None):
        status, reply = self.call(method, path, body, token)
        self.assertLess(status, 300, reply)
        return reply

    def refused(self, code, method, path, body=None, token=None):
        status, reply = self.call(method, path, body, token)
        self.assertGreaterEqual(status, 400, reply)
        self.assertEqual(reply.get("error"), code, reply)
        return reply

    def outbox(self):
        folder = os.path.join(self.data, "outbox")
        messages = []
        for name in sorted(os.listdir(folder)):
            if name.endswith(".json") and not name.startswith("."):
                with open(os.path.join(folder, name), encoding="utf-8") as handle_:
                    messages.append(json.load(handle_))
        return messages

    def mails(self, kind, to=None):
        return [m for m in self.outbox() if m["kind"] == kind and (to is None or m["to"] == to)]

    def login(self, email):
        self.ok("POST", "/login/request", {"email": email})
        link = self.mails("login", email)[-1]["body"]
        token = re.search(r"token=([\w-]+)", link).group(1)
        return self.ok("POST", "/login", {"token": token})["session"]

    def add_member(self, name, email, phone="", organiser=False):
        return self.ok("POST", "/members",
                       {"name": name, "email": email, "phone": phone, "organiser": organiser},
                       self.org)["id"]

    def make_trip(self, places=1, starts=TRIP_START, title="Coast walk"):
        return self.ok("POST", "/trips",
                       {"title": title, "starts_at": starts, "places": places}, self.org)["id"]


class LoginTest(ClubTest):
    def test_first_organiser_can_log_in(self):
        me = self.ok("GET", "/me", token=self.org)
        self.assertEqual(me["email"], ORGANISER)
        self.assertTrue(me["organiser"])

    def test_routes_need_a_login(self):
        self.refused("not_logged_in", "GET", "/trips")

    def test_login_links_are_rate_limited_and_silent_for_strangers(self):
        self.add_member("Ann Smith", "ann@example.org")
        for _ in range(4):
            self.assertEqual(self.ok("POST", "/login/request", {"email": " ANN@example.org "}), {})
        self.assertEqual(len(self.mails("login", "ann@example.org")), 3)
        self.assertEqual(self.ok("POST", "/login/request", {"email": "nobody@example.org"}), {})
        self.assertEqual(self.mails("login", "nobody@example.org"), [])

    def test_one_address_is_one_member(self):
        self.add_member("Ann Smith", "ann@example.org")
        self.refused("duplicate_email", "POST", "/members",
                     {"name": "Bea", "email": " ANN@Example.org ", "phone": ""}, self.org)

    def test_removed_member_is_switched_off_and_can_be_added_back(self):
        ann_id = self.add_member("Ann Smith", "ann@example.org")
        token = self.login("ann@example.org")
        self.ok("DELETE", f"/members/{ann_id}", token=self.org)
        self.refused("not_logged_in", "GET", "/me", token=token)
        self.ok("POST", "/login/request", {"email": "ann@example.org"})
        self.assertEqual(len(self.mails("login", "ann@example.org")), 1)  # only before removal
        again = self.ok("POST", "/members", {"name": "Ann Smith", "email": "ann@example.org",
                                              "phone": ""}, self.org)["id"]
        self.assertEqual(again, ann_id)  # the old record is switched back on

    def test_members_change_only_their_own_name_and_phone(self):
        ann_id = self.add_member("Ann Smith", "ann@example.org")
        token = self.login("ann@example.org")
        self.ok("PATCH", f"/members/{ann_id}", {"name": "Ann Jones", "phone": "0770"}, token)
        self.refused("not_allowed", "PATCH", f"/members/{ann_id}", {"hidden": True}, token)


class TripTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann_id = self.add_member("Ann Smith", "ann@example.org", "07700 900001")
        self.bea_id = self.add_member("Bea Jones", "bea@example.org", "07700 900002")
        self.carl_id = self.add_member("Carl Dunn", "carl@example.org", "07700 900003")
        self.ann = self.login("ann@example.org")
        self.bea = self.login("bea@example.org")
        self.carl = self.login("carl@example.org")

    def test_waiting_list_moves_up_when_someone_drops_out(self):
        self.make_trip(places=1)
        self.assertEqual(self.ok("POST", "/trips/1/signup", {}, self.ann), {"status": "going"})
        self.assertEqual(self.ok("POST", "/trips/1/signup", {}, self.bea),
                         {"status": "waiting", "position": 1})
        self.assertEqual(self.ok("POST", "/trips/1/signup", {}, self.bea),
                         {"status": "waiting", "position": 1})
        self.ok("POST", "/trips/1/dropout", {}, self.ann)
        self.assertEqual(self.ok("GET", "/trips/1", token=self.bea)["me"]["status"], "going")
        self.assertEqual(len(self.mails("promoted", "bea@example.org")), 1)
        self.assertEqual(len(self.mails("dropped_out", "ann@example.org")), 1)
        self.assertEqual(self.ok("POST", "/trips/1/dropout", {}, self.ann), {"status": "not_going"})

    def test_members_see_first_names_and_organisers_see_phones(self):
        self.make_trip(places=3)
        self.ok("POST", "/trips/1/signup", {}, self.ann)
        self.ok("POST", "/trips/1/signup", {}, self.bea)
        bea_view = self.ok("GET", "/trips/1", token=self.bea)
        self.assertEqual(bea_view["going"], [{"name": "Ann S."}])
        self.assertEqual(bea_view["places_taken"], 2)
        org_view = self.ok("GET", "/trips/1", token=self.org)
        self.assertEqual({p["name"]: p["phone"] for p in org_view["going"]},
                         {"Ann Smith": "07700 900001", "Bea Jones": "07700 900002"})
        carl_view = self.ok("GET", "/trips/1", token=self.carl)
        self.assertNotIn("going", carl_view)
        self.assertEqual(carl_view["me"]["status"], "none")

    def test_guests_take_a_place_and_waiting_guests_wait_together(self):
        self.make_trip(places=2)
        self.assertEqual(self.ok("POST", "/trips/1/signup", {"guest_name": "Pat"}, self.ann),
                         {"status": "going"})
        self.assertEqual(self.ok("POST", "/trips/1/signup", {"guest_name": "Sam"}, self.bea),
                         {"status": "waiting", "position": 1})
        self.assertEqual(self.ok("POST", "/trips/1/signup", {}, self.carl),
                         {"status": "waiting", "position": 2})
        self.refused("guest_limit", "POST", "/trips/1/signup", {"guest_name": "Lee"}, self.ann)
        # Taking Pat off frees one place: Bea needs two, so Carl (who needs one) goes first.
        self.assertEqual(self.ok("POST", "/trips/1/dropout", {"guest_only": True}, self.ann),
                         {"status": "going"})
        self.assertEqual(self.ok("GET", "/trips/1", token=self.carl)["me"]["status"], "going")
        org_view = self.ok("GET", "/trips/1", token=self.org)
        self.assertEqual([p["name"] for p in org_view["waiting"]], ["Bea Jones"])
        self.assertEqual(org_view["waiting"][0]["guest_name"], "Sam")
        self.refused("no_room_for_guest", "POST", "/trips/1/signup", {"guest_name": "Pat"}, self.ann)
        self.assertEqual(self.ok("GET", "/trips/1", token=self.ann)["me"]["guest_name"], None)

    def test_late_window_offers_places_and_the_first_to_accept_gets_it(self):
        self.make_trip(places=1)
        self.ok("POST", "/trips/1/signup", {}, self.ann)
        self.ok("POST", "/trips/1/signup", {}, self.bea)
        self.set_now("2027-05-09T10:00:00Z")  # within 24 hours of the start
        self.ok("POST", "/trips/1/dropout", {}, self.ann)
        self.assertEqual(self.ok("GET", "/trips/1", token=self.bea)["me"]["status"], "offered")
        self.assertEqual(len(self.mails("place_offered", "bea@example.org")), 1)
        self.assertTrue(any("dropped out" in m["body"] for m in self.mails("contact_news", ORGANISER)))
        carl_reply = self.ok("POST", "/trips/1/signup", {}, self.carl)
        self.assertEqual(carl_reply, {"status": "waiting", "position": 2, "place_free": True})
        self.assertEqual(self.ok("POST", "/trips/1/accept", {}, self.bea), {"status": "going"})
        self.assertEqual(len(self.mails("place_taken", "carl@example.org")), 1)
        self.refused("place_gone", "POST", "/trips/1/accept", {}, self.carl)

    def test_reminder_goes_once_at_nine_in_club_time(self):
        self.make_trip(places=2)
        self.ok("POST", "/trips/1/signup", {}, self.ann)
        self.set_now("2027-05-08T07:59:00Z")
        self.club.tick()
        self.assertEqual(self.mails("reminder", "ann@example.org"), [])
        self.set_now("2027-05-08T08:00:30Z")
        self.club.tick()
        self.club.tick()
        self.assertEqual(len(self.mails("reminder", "ann@example.org")), 1)

    def test_moving_a_trip_sends_a_fresh_reminder(self):
        self.make_trip(places=2)
        self.ok("POST", "/trips/1/signup", {}, self.ann)
        self.set_now("2027-05-08T08:00:30Z")
        self.club.tick()
        self.ok("PATCH", "/trips/1", {"starts_at": "2027-05-12T08:00:00Z"}, self.org)
        moved = self.mails("time_changed", "ann@example.org")
        self.assertEqual(len(moved), 1)
        self.assertIn("Wednesday 12 May 2027 at 09:00", moved[0]["body"])
        self.assertIn("Monday 10 May 2027 at 09:00", moved[0]["body"])
        self.set_now("2027-05-10T08:00:30Z")  # the reminder for the new date is due
        self.club.tick()
        self.assertEqual(len(self.mails("reminder", "ann@example.org")), 2)

    def test_cancelling_tells_everyone_and_keeps_the_trip_listed(self):
        self.make_trip(places=1)
        self.ok("POST", "/trips/1/signup", {}, self.ann)
        self.ok("POST", "/trips/1/signup", {}, self.bea)
        self.ok("POST", "/trips/1/cancel", {"reason": "Storm warning"}, self.org)
        for address in ("ann@example.org", "bea@example.org"):
            sent = self.mails("cancelled", address)
            self.assertEqual(len(sent), 1)
            self.assertIn("Storm warning", sent[0]["body"])
        trips = self.ok("GET", "/trips", token=self.ann)["trips"]
        self.assertTrue(trips[0]["cancelled"])
        self.refused("trip_cancelled", "POST", "/trips/1/signup", {}, self.carl)
        self.refused("trip_cancelled", "POST", "/trips/1/dropout", {}, self.ann)

    def test_members_cannot_do_organiser_work(self):
        self.refused("not_allowed", "POST", "/trips",
                     {"title": "x", "starts_at": TRIP_START, "places": 1}, self.ann)
        self.refused("not_allowed", "GET", "/log", token=self.ann)

    def test_organisers_can_sign_a_member_up_and_it_is_logged(self):
        self.make_trip(places=1)
        self.assertEqual(self.ok("POST", "/trips/1/signup", {"member_id": self.ann_id}, self.org),
                         {"status": "going"})
        self.assertEqual(len(self.mails("going", "ann@example.org")), 1)
        entries = self.ok("GET", "/log", token=self.org)["log"]
        signed = [e for e in entries if e["action"] == "signed_up"]
        self.assertEqual(signed[0]["member"], "ann@example.org")
        self.assertEqual(signed[0]["by"], ORGANISER)

    def test_erasing_a_member_shows_former_member_and_keeps_history(self):
        self.make_trip(places=2)
        self.ok("POST", "/trips/1/signup", {}, self.ann)
        self.ok("POST", f"/members/{self.ann_id}/erase", {}, self.org)
        going = self.ok("GET", "/trips/1", token=self.org)["going"]
        self.assertEqual(going, [])
        self.assertEqual(self.ok("GET", "/trips/1", token=self.org)["places_taken"], 0)
        self.refused("not_logged_in", "GET", "/me", token=self.ann)
        log_entries = self.ok("GET", "/log", token=self.org)["log"]
        self.assertTrue(any(e["action"] == "member_erased" and e["member"] is None for e in log_entries))

    def test_the_last_organiser_cannot_be_removed_or_demoted(self):
        self.refused("last_organiser", "DELETE", "/members/1", token=self.org)
        self.refused("last_organiser", "PATCH", "/members/1", {"organiser": False}, self.org)
        self.add_member("Cy Organiser", "cy@example.org", organiser=True)
        self.ok("PATCH", "/members/1", {"organiser": False}, self.org)
        self.refused("not_allowed", "POST", "/trips",
                     {"title": "x", "starts_at": TRIP_START, "places": 1}, self.org)


class MoreRulesTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann_id = self.add_member("Ann Smith", "ann@example.org")
        self.ann = self.login("ann@example.org")

    def test_contacts_are_told_when_a_place_is_still_empty_near_the_start(self):
        self.make_trip(places=2)
        self.ok("POST", "/trips/1/signup", {}, self.ann)
        self.set_now("2027-05-10T01:59:00Z")  # six hours before the start is 02:00 UTC
        self.club.tick()
        self.assertEqual(self.mails("empty_place", ORGANISER), [])
        self.set_now("2027-05-10T02:01:00Z")
        self.club.tick()
        alerts = self.mails("empty_place", ORGANISER)
        self.assertEqual(len(alerts), 1)
        self.assertIn("1 place is still free.", alerts[0]["body"])

    def test_removing_a_member_tells_contacts_but_not_the_member(self):
        self.make_trip(places=2)
        self.ok("POST", "/trips/1/signup", {}, self.ann)
        self.set_now("2027-05-09T10:00:00Z")  # inside the two-day notice window
        before = len(self.outbox())
        self.ok("DELETE", f"/members/{self.ann_id}", token=self.org)
        new_mail = self.outbox()[before:]
        self.assertFalse(any(m["to"] == "ann@example.org" and m["kind"] != "welcome" for m in new_mail))
        news = [m for m in new_mail if m["kind"] == "contact_news"]
        self.assertEqual(len(news), 1)
        self.assertIn("removed from the club", news[0]["body"])
        self.assertEqual(self.ok("GET", "/trips/1", token=self.org)["places_taken"], 0)

    def test_logout_ends_one_session_and_logout_all_ends_every_session(self):
        second = self.login("ann@example.org")
        self.ok("POST", "/logout", {}, self.ann)
        self.refused("not_logged_in", "GET", "/me", token=self.ann)
        self.assertEqual(self.ok("GET", "/me", token=second)["email"], "ann@example.org")
        self.ok("POST", "/logout/all", {}, second)
        self.refused("not_logged_in", "GET", "/me", token=second)

    def test_bad_json_and_unknown_routes_get_plain_errors(self):
        status, reply = handle(self.club, "POST", "/trips", f"Bearer {self.org}", b"{not json")
        self.assertEqual((status, reply["error"]), (400, "bad_request"))
        status, reply = handle(self.club, "GET", "/nothing-here", None, b"")
        self.assertEqual((status, reply["error"]), (404, "not_found"))

    def test_members_list_includes_switched_off_members(self):
        self.ok("DELETE", f"/members/{self.ann_id}", token=self.org)
        listed = {m["email"]: m["active"] for m in self.ok("GET", "/members", token=self.org)["members"]}
        self.assertEqual(listed, {ORGANISER: True, "ann@example.org": False})


class MailTest(ClubTest):
    def test_mail_that_fails_is_kept_and_retried(self):
        sender = FlakySender()
        self.club = self.make_club(sender)
        self.add_member("Ann Smith", "ann@example.org")
        failures = self.ok("GET", "/mail/failures", token=self.org)["failures"]
        self.assertEqual([(f["kind"], f["retrying"]) for f in failures], [("welcome", True)])
        sender.fail = False
        self.set_now("2027-05-01T08:02:00Z")
        self.club.tick()
        self.assertEqual(self.ok("GET", "/mail/failures", token=self.org)["failures"], [])
        self.assertEqual([m["kind"] for m in sender.sent], ["welcome"])

    def test_a_broken_template_falls_back_to_the_standard_wording(self):
        with open(os.path.join(self.tmp, "templates", "going.txt"), "w", encoding="utf-8") as handle_:
            handle_.write("Hello $nmae, no subject line here\n")
        self.add_member("Ann Smith", "ann@example.org")
        self.make_trip(places=1)
        self.ok("POST", "/trips/1/signup", {}, self.login("ann@example.org"))
        sent = self.mails("going", "ann@example.org")
        self.assertEqual(sent[0]["subject"], "You're going on Coast walk")


class StartupTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.data = os.path.join(self.tmp, "data")
        os.makedirs(self.data)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_a_mistake_in_config_stops_the_start(self):
        with open(os.path.join(self.data, "config.json"), "w", encoding="utf-8") as handle_:
            json.dump({"guest_limit": 5, "bogus": 1}, handle_)
        with self.assertRaises(StartupError) as caught:
            load_config(self.data)
        self.assertIn("guest_limit", str(caught.exception))
        self.assertIn("bogus", str(caught.exception))

    def test_the_first_start_needs_the_organiser_email(self):
        config = load_config(self.data)
        wording = Wording(os.path.join(self.tmp, "templates"))
        with self.assertRaises(StartupError):
            Club(self.data, config, OutboxSender(os.path.join(self.data, "outbox")), wording,
                 Clock(self.data), None)

    def test_first_start_creates_the_default_config(self):
        load_config(self.data)
        with open(os.path.join(self.data, "config.json"), encoding="utf-8") as handle_:
            config = json.load(handle_)
        self.assertEqual(config["late_window_hours"], 24)
        self.assertEqual(config["timezone"], "Europe/London")


if __name__ == "__main__":
    unittest.main()
