import json
import os

from club import mail
from club.config import Config, ConfigError
from tests.helpers import ClubTest


class LoginTests(ClubTest):
    def test_link_session_and_unknown_addresses(self):
        before = len(self.mails())
        status, reply_unknown = self.call("POST", "/login/request", {"email": "who@example.com"})
        _, reply_known = self.call("POST", "/login/request", {"email": " BOSS@example.com "})
        self.assertEqual(reply_unknown, reply_known)
        self.assertEqual(len(self.mails()), before + 1)
        body = self.mails(kind="login")[-1]["body"]
        self.assertIn("https://club.example/login?token=", body)

    def test_at_most_three_links_an_hour(self):
        for _ in range(5):
            self.call("POST", "/login/request", {"email": "boss@example.com"}, expect=200)
        # one was sent by setUp's login, so only two more fit in the hour
        self.assertEqual(len(self.mails("boss@example.com", "login")), 3)
        self.set_time("2027-04-01T10:01:00Z")
        self.call("POST", "/login/request", {"email": "boss@example.com"}, expect=200)
        self.assertEqual(len(self.mails("boss@example.com", "login")), 4)

    def test_link_reusable_for_seven_days_session_for_ninety(self):
        self.call("POST", "/login/request", {"email": "boss@example.com"})
        token = self.mails(kind="login")[-1]["body"].split("token=")[1].split()[0]
        for _ in range(2):
            self.call("POST", "/login", {"token": token}, expect=200)
        session = self.call("POST", "/login", {"token": token})[1]["session"]
        self.set_time("2027-06-20T09:00:00Z")
        self.call("GET", "/trips", None, session, 200)
        self.call("POST", "/login", {"token": token}, expect=401)
        self.set_time("2027-07-01T09:00:00Z")
        self.call("GET", "/trips", None, session, 401)

    def test_bad_credentials(self):
        self.call("POST", "/login", {"token": "nope"}, expect=401)
        self.call("GET", "/trips", None, None, 401)
        self.call("GET", "/trips", None, "garbage", 401)

    def test_logout_ends_only_that_session(self):
        other = self.login("boss@example.com")
        self.call("POST", "/logout", None, self.boss, 200)
        self.call("GET", "/trips", None, self.boss, 401)
        self.call("GET", "/trips", None, other, 200)


class MemberTests(ClubTest):
    def test_permissions_and_duplicates(self):
        _, member = self.add_member("Ann Archer")
        self.call("POST", "/members", {"email": "x@example.com", "name": "X"}, member, 403)
        self.call("POST", "/trips", {"title": "t", "starts_at": "2027-06-01T08:00:00Z",
                                     "places": 2}, member, 403)
        self.call("POST", "/members", {"email": "A N N@Example.com", "name": "Dup"},
                  self.boss, 409)
        self.call("POST", "/members", {"email": "bad", "name": "Dup"}, self.boss, 400)

    def test_last_organiser_is_protected(self):
        boss_id = self.call("GET", "/me", None, self.boss)[1]["id"]
        self.call("DELETE", f"/members/{boss_id}", None, self.boss, 409)
        self.call("PATCH", f"/members/{boss_id}", {"organiser": False}, self.boss, 409)
        second, s2 = self.add_member("Ann Archer", organiser=True)
        self.call("DELETE", f"/members/{boss_id}", None, s2, 200)
        self.call("GET", "/trips", None, self.boss, 401)

    def test_removed_member_can_be_re_added_keeping_history(self):
        trip = self.add_trip(starts_at="2027-04-02T08:00:00Z")
        a, sa = self.add_member("Ann Archer")
        self.signup(trip, sa)
        self.set_time("2027-04-03T00:00:00Z")   # the trip is over: history must stay
        self.call("DELETE", f"/members/{a}", None, self.boss, 200)
        before = len(self.mails("ann@example.com", "login"))
        self.call("POST", "/login/request", {"email": "ann@example.com"}, expect=200)
        self.assertEqual(len(self.mails("ann@example.com", "login")), before)  # removed: no mail
        again = self.call("POST", "/members", {"email": "ann@example.com", "name": "Ann A"},
                          self.boss, 201)[1]["id"]
        self.assertEqual(again, a)
        self.assertEqual(self.trip(trip)["going"][0]["member_id"], a)  # history kept

    def test_contacts_get_replies(self):
        trip = self.add_trip()
        _, sa = self.add_member("Ann Archer")
        self.signup(trip, sa)
        self.assertEqual(self.mails("ann@example.com", "signed_up")[0]["reply_to"],
                         ["boss@example.com"])
        self.call("PATCH", f"/trips/{trip}", {"contacts": [999]}, self.boss, 400)
        self.call("PATCH", f"/trips/{trip}", {"contacts": []}, self.boss, 200)
        self.dropout(trip, sa)
        self.assertNotIn("reply_to", self.mails("ann@example.com", "dropped_out")[0])

    def test_audit_log(self):
        trip = self.add_trip()
        a, sa = self.add_member("Ann Archer")
        self.signup(trip, self.boss, member_id=a)
        self.dropout(trip, sa)
        entries = self.call("GET", f"/log?trip_id={trip}", None, self.boss, 200)[1]["log"]
        self.assertEqual([e["action"] for e in entries], ["dropped_out", "signed_up", "trip_created"])
        self.assertTrue(entries[1]["on_behalf"])
        self.assertEqual(entries[1]["actor_name"], "boss")
        self.call("GET", "/log", None, sa, 403)


class MailFailureTests(ClubTest):
    def test_failed_mail_keeps_the_action_and_is_retried(self):
        broken = {"down": True, "sent": []}

        def sender(message):
            if broken["down"]:
                raise OSError("mail server down")
            broken["sent"].append(message)

        trip = self.add_trip()
        _, sa = self.add_member("Ann Archer")
        self.ctx.sender = sender
        self.signup(trip, sa)
        self.assertEqual(self.trip(trip)["places_taken"], 1)
        failures = self.call("GET", "/mail/failures", None, self.boss, 200)[1]["failures"]
        self.assertTrue(failures)
        self.assertEqual(failures[0]["attempts"], 1)
        broken["down"] = False
        self.tick()                      # not yet due
        self.assertEqual(broken["sent"], [])
        self.set_time("2027-04-01T09:16:00Z")
        self.tick()
        self.assertTrue(broken["sent"])
        self.assertEqual(self.call("GET", "/mail/failures", None, self.boss, 200)[1]["failures"], [])

    def test_gives_up_after_48_hours(self):
        def down(message):
            raise OSError("down")

        self.ctx.sender = down
        self.call("POST", "/members", {"email": "ann@example.com", "name": "Ann A"},
                  self.boss, 201)
        self.set_time("2027-04-04T09:00:00Z")
        self.tick()
        failures = self.call("GET", "/mail/failures", None, self.boss, 200)[1]["failures"]
        self.assertTrue(all(f["gave_up"] for f in failures))


class ConfigTests(ClubTest):
    def test_defaults_and_bad_values(self):
        config = Config.load(self.dir)
        self.assertEqual((config.late_window_hours, config.reminder_days, config.reminder_hour,
                          config.empty_place_alert_hours, config.timezone),
                         (24, 2, 9, 6, "Europe/London"))
        self.assertTrue(os.path.exists(os.path.join(self.dir, "config.json")))
        with open(os.path.join(self.dir, "config.json"), "w") as handle:
            json.dump({"reminder_hour": 25}, handle)
        with self.assertRaises(ConfigError):
            Config.load(self.dir)
        with open(os.path.join(self.dir, "config.json"), "w") as handle:
            json.dump({"club_contact": "club@example.com", "late_window_hours": 48}, handle)
        self.assertEqual(Config.load(self.dir).late_window_hours, 48)

    def test_swappable_sender(self):
        self.assertTrue(callable(mail.load_sender("outbox", self.dir)))
        with self.assertRaises(ValueError):
            mail.load_sender("nonsense", self.dir)


class RestartTests(ClubTest):
    def test_data_survives_restart(self):
        trip = self.add_trip()
        _, sa = self.add_member("Ann Archer")
        self.signup(trip, sa)
        self.start()
        self.assertEqual(self.trip(trip, sa)["my_status"], "going")
        self.call("GET", "/trips", None, sa, 200)
