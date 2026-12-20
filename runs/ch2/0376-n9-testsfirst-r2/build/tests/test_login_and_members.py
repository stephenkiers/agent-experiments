import json, subprocess, sys

from support import BOSS, ROOT, ServerCase


class Login(ServerCase):
    def test_first_organiser_can_log_in(self):
        self.assertTrue(self.ok("GET", "/me", session=self.boss)["organiser"])

    def test_link_works_twice_and_for_seven_days(self):
        token = self.token(BOSS)
        self.clock("2027-05-08T07:59:00Z")
        self.ok("POST", "/login", {"token": token})
        self.ok("POST", "/login", {"token": token})
        self.clock("2027-05-08T08:01:00Z")
        self.refused("not_logged_in", "POST", "/login", {"token": token})

    def test_newer_link_leaves_older_one_working(self):
        old = self.token(BOSS)
        self.ok("POST", "/login/request", {"email": BOSS})
        self.wait_mail(BOSS, "login", 2)
        self.ok("POST", "/login", {"token": old})

    def test_unknown_address_gets_same_reply_and_no_mail(self):
        self.assertEqual(self.ok("POST", "/login/request", {"email": "who@example.com"}), {})
        self.pause()
        self.assertEqual(self.mail("who@example.com"), [])

    def test_only_three_links_an_hour(self):
        for _ in range(5):
            self.assertEqual(self.ok("POST", "/login/request", {"email": " BOSS@example.com"}), {})
        self.pause()
        self.assertEqual(len(self.mail(BOSS, "login")), 3)   # one of them from setUp
        self.clock("2027-05-01T09:01:00Z")
        self.ok("POST", "/login/request", {"email": BOSS})
        self.wait_mail(BOSS, "login", 4)

    def test_session_ends_after_ninety_days(self):
        self.clock("2027-07-30T07:00:00Z")
        self.ok("GET", "/me", session=self.boss)
        self.clock("2027-07-30T09:00:00Z")
        self.refused("not_logged_in", "GET", "/me", session=self.boss)

    def test_logout_one_device_and_everywhere(self):
        second, third = self.login(BOSS), None
        self.ok("POST", "/logout", {}, second)
        self.refused("not_logged_in", "GET", "/me", session=second)
        self.ok("GET", "/me", session=self.boss)
        self.ok("POST", "/logout/all", {}, self.boss)
        self.refused("not_logged_in", "GET", "/me", session=self.boss)


class Members(ServerCase):
    def test_new_member_is_welcomed(self):
        mary = self.member("Mary", "Oakes")
        self.wait_mail(mary.email, "welcome")

    def test_same_address_in_other_case_is_refused(self):
        self.member("Mary")
        self.refused("duplicate_email", "POST", "/members",
                     {"email": " Mary @Example.com ", "name": "Mary Two"}, self.boss)

    def test_member_cannot_add_members_or_change_own_email(self):
        mary = self.member("Mary")
        self.refused("not_allowed", "POST", "/members",
                     {"email": "x@example.com", "name": "X"}, mary.session)
        self.refused("not_allowed", "PATCH", f"/members/{mary.id}", {"email": "m2@example.com"}, mary.session)
        self.ok("PATCH", f"/members/{mary.id}", {"phone": "123"}, mary.session)

    def test_last_organiser_cannot_be_removed_or_demoted(self):
        me = self.ok("GET", "/me", session=self.boss)["member_id"]
        self.refused("last_organiser", "DELETE", f"/members/{me}", session=self.boss)
        self.refused("last_organiser", "PATCH", f"/members/{me}", {"organiser": False}, self.boss)

    def test_removed_member_is_logged_out_loses_links_and_gets_no_mail(self):
        mary = self.member("Mary")
        token, before = self.token(mary.email), len(self.mail(mary.email))
        self.ok("DELETE", f"/members/{mary.id}", session=self.boss)
        self.refused("not_logged_in", "GET", "/me", session=mary.session)
        self.refused("not_logged_in", "POST", "/login", {"token": token})
        self.pause()
        self.assertEqual(len(self.mail(mary.email)), before)

    def test_removed_members_place_passes_on_but_past_trip_keeps_them(self):
        mary, raj = self.member("Mary"), self.member("Raj")
        past = self.trip(starts_at="2027-05-02T09:00:00Z")
        self.signup(past, mary)
        self.clock("2027-05-03T09:00:00Z")
        future = self.trip()
        self.signup(future, mary)
        self.signup(future, raj)
        self.ok("DELETE", f"/members/{mary.id}", session=self.boss)
        self.assertEqual([p["member_id"] for p in self.view(future, self.boss)["going"]], [raj.id])
        self.assertEqual([p["member_id"] for p in self.view(past, self.boss)["going"]], [mary.id])

    def test_adding_a_removed_address_brings_the_old_record_back(self):
        mary = self.member("Mary")
        self.ok("DELETE", f"/members/{mary.id}", session=self.boss)
        again = self.ok("POST", "/members", {"email": mary.email, "name": "Mary Smith"}, self.boss)
        self.assertEqual(again["id"], mary.id)

    def test_erased_member_shows_as_former_member(self):
        mary = self.member("Mary")
        t = self.trip()
        self.signup(t, mary)
        self.clock("2027-05-16T09:00:00Z")
        self.ok("POST", f"/members/{mary.id}/erase", {}, self.boss)
        going = self.view(t, self.boss)["going"]
        self.assertEqual((going[0]["name"], going[0]["phone"]), ("Former member", ""))
        self.assertNotIn(mary.email, json.dumps(self.ok("GET", "/members", session=self.boss)))
        self.assertNotIn(mary.email, json.dumps(self.ok("GET", "/log", session=self.boss)))


class Startup(ServerCase):
    def test_settings_file_is_created_with_the_agreed_numbers(self):
        config = json.loads((self.data / "config.json").read_text())
        for key, value in {"late_window_hours": 24, "reminder_days": 2, "reminder_hour": 9,
                           "guest_limit": 1, "empty_place_alert_hours": 6,
                           "timezone": "Europe/London", "club_contact": None}.items():
            self.assertEqual(config[key], value, key)

    def run_server(self, **env):
        return subprocess.run([sys.executable, "server.py"], cwd=ROOT, env=dict(self.env(), **env),
                              capture_output=True, text=True, timeout=10)

    def test_mistake_in_settings_stops_the_start_and_says_why(self):
        self.stop()
        (self.data / "config.json").write_text('{"reminder_hour": 25}')
        result = self.run_server()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("reminder_hour", result.stderr)

    def test_unknown_mail_sender_stops_the_start(self):
        self.stop()
        result = self.run_server(MAIL_SENDER="no_such_module")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("MAIL_SENDER", result.stderr)

    def test_data_survives_a_restart(self):
        self.stop()
        self.start()
        self.ok("GET", "/me", session=self.boss)
