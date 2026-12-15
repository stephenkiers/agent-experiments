import os

from club import templates
from tests.helpers import ROOT, START, ClubTest


class LateWindowTests(ClubTest):
    def setUp(self):
        super().setUp()
        self.trip_id = self.add_trip(places=1)
        self.a, self.sa = self.add_member("Ann Archer")
        self.b, self.sb = self.add_member("Bob Brown")
        self.c, self.sc = self.add_member("Cy Clark")
        self.signup(self.trip_id, self.sa)
        self.signup(self.trip_id, self.sb)
        self.signup(self.trip_id, self.sc)

    def test_free_place_in_last_day_is_offered_not_given(self):
        self.set_time("2027-04-30T09:00:00Z")   # 23 hours before
        self.dropout(self.trip_id, self.sa)
        self.assertEqual(self.trip(self.trip_id, self.sb)["my_status"], "waiting")
        self.assertEqual(len(self.mails("bob@example.com", "offer")), 1)
        self.assertEqual(len(self.mails("cy@example.com", "offer")), 1)
        self.assertEqual(len(self.mails("boss@example.com", "organiser_notice")), 1)
        # a member not on the list may not jump the queue
        _, sd = self.add_member("Di Dunn")
        self.signup(self.trip_id, sd, expect=409)
        # the second person waiting is quicker
        self.call("POST", f"/trips/{self.trip_id}/accept", {}, self.sc, 200)
        self.assertEqual(self.trip(self.trip_id, self.sc)["my_status"], "going")
        self.call("POST", f"/trips/{self.trip_id}/accept", {}, self.sb, 409)
        self.call("POST", f"/trips/{self.trip_id}/accept", {}, sd, 409)

    def test_place_freed_earlier_is_still_given_automatically(self):
        self.set_time("2027-04-28T09:00:00Z")
        self.dropout(self.trip_id, self.sa)
        self.assertEqual(self.trip(self.trip_id, self.sb)["my_status"], "going")

    def test_empty_place_alert_once(self):
        self.set_time("2027-04-30T09:00:00Z")
        self.dropout(self.trip_id, self.sa)
        self.assertEqual(self.mails("boss@example.com", "empty_place_alert"), [])
        self.set_time("2027-05-01T02:30:00Z")
        self.tick()
        self.tick()
        self.assertEqual(len(self.mails("boss@example.com", "empty_place_alert")), 1)

    def test_window_opening_with_a_free_place_sends_the_offer(self):
        d = self.add_trip(places=2, title="Two")
        _, s1 = self.add_member("E E")
        _, s2 = self.add_member("F F")
        self.signup(d, s1, guest_name="G")        # takes both places
        self.signup(d, s2)
        self.dropout(d, s1, guest_only=True)      # one free; s2 fits and is promoted
        self.assertEqual(self.trip(d, s2)["my_status"], "going")


class ReminderTests(ClubTest):
    def test_reminder_two_days_before_at_nine_club_time_once(self):
        trip = self.add_trip()   # 2027-05-01 08:00Z = 09:00 BST -> reminder 2027-04-29 09:00 BST
        _, sa = self.add_member("Ann Archer")
        self.signup(trip, sa)
        self.set_time("2027-04-29T07:59:00Z")
        self.tick()
        self.assertEqual(self.mails(kind="reminder"), [])
        self.set_time("2027-04-29T08:00:00Z")
        self.tick()
        self.tick()
        mails = self.mails(kind="reminder")
        self.assertEqual(len(mails), 1)
        self.assertIn("Saturday 1 May 2027 at 09:00", mails[0]["body"])
        self.assertIn("drop out", mails[0]["body"])
        self.start()                                  # restart: still only once
        self.assertEqual(len(self.mails(kind="reminder")), 1)

    def test_late_signup_gets_reminder_at_once_and_waiting_gets_none(self):
        trip = self.add_trip(places=1)
        _, sa = self.add_member("Ann Archer")
        _, sb = self.add_member("Bob Brown")
        self.set_time("2027-04-30T12:00:00Z")
        self.signup(trip, sa)
        self.signup(trip, sb)
        self.assertEqual([m["to"] for m in self.mails(kind="reminder")], ["ann@example.com"])

    def test_reminder_due_while_down_goes_on_restart(self):
        trip = self.add_trip()
        _, sa = self.add_member("Ann Archer")
        self.signup(trip, sa)
        self.set_time("2027-04-29T20:00:00Z")
        self.start()
        self.assertEqual(len(self.mails(kind="reminder")), 1)

    def test_moving_the_trip_gives_a_fresh_reminder(self):
        trip = self.add_trip()
        _, sa = self.add_member("Ann Archer")
        self.signup(trip, sa)
        self.set_time("2027-04-29T09:00:00Z")
        self.tick()
        self.call("PATCH", f"/trips/{trip}", {"starts_at": "2027-05-10T08:00:00Z"},
                  self.boss, 200)
        self.assertEqual(len(self.mails("ann@example.com", "trip_changed")), 1)
        self.set_time("2027-05-08T08:00:00Z")
        self.tick()
        self.assertEqual(len(self.mails(kind="reminder")), 2)

    def test_cancelled_trip_gets_no_reminder_but_everyone_is_told(self):
        trip = self.add_trip(places=1)
        _, sa = self.add_member("Ann Archer")
        _, sb = self.add_member("Bob Brown")
        self.signup(trip, sa)
        self.signup(trip, sb)
        self.call("POST", f"/trips/{trip}/cancel", {"reason": "storm"}, self.boss, 200)
        self.call("POST", f"/trips/{trip}/cancel", {}, self.boss, 200)
        self.assertEqual(len(self.mails(kind="trip_cancelled")), 2)
        self.assertIn("storm", self.mails("bob@example.com", "trip_cancelled")[0]["body"])
        self.set_time("2027-04-29T12:00:00Z")
        self.tick()
        self.assertEqual(self.mails(kind="reminder"), [])
        listed = self.call("GET", "/trips", None, sa, 200)[1]["trips"]
        self.assertTrue(listed[0]["cancelled"])


class TripListTests(ClubTest):
    def test_upcoming_sorted_and_past_hidden(self):
        late = self.add_trip(starts_at="2027-06-01T08:00:00Z", title="Late")
        soon = self.add_trip(starts_at="2027-05-01T08:00:00Z", title="Soon")
        self.set_time("2027-05-02T00:00:00Z")
        ids = [t["id"] for t in self.call("GET", "/trips", None, self.boss, 200)[1]["trips"]]
        self.assertEqual(ids, [late])
        ids = [t["id"] for t in
               self.call("GET", "/trips?include_past=true", None, self.boss, 200)[1]["trips"]]
        self.assertEqual(ids, [soon, late])

    def test_validation(self):
        for body in ({"title": "", "starts_at": START, "places": 2},
                     {"title": "x", "starts_at": "2020-01-01T00:00:00Z", "places": 2},
                     {"title": "x", "starts_at": "nonsense", "places": 2},
                     {"title": "x", "starts_at": START, "places": 0},
                     {"title": "x", "starts_at": START, "places": "3"}):
            self.call("POST", "/trips", body, self.boss, 400)


class TemplateTests(ClubTest):
    def test_shipped_files_match_builtin_wording(self):
        for kind, (subject, body) in templates.DEFAULTS.items():
            with open(os.path.join(ROOT, "templates", kind + ".txt")) as handle:
                self.assertEqual(handle.read(), f"Subject: {subject}\n\n{body}", kind)

    def test_faulty_template_falls_back(self):
        folder = os.path.join(self.dir, "t")
        os.makedirs(folder)
        with open(os.path.join(folder, "welcome.txt"), "w") as handle:
            handle.write("Subject: Hi\n\nHello {nmae}\n")
        subject, body = templates.render(folder, "welcome", {"name": "Ann"})
        self.assertIn("Hello Ann", body)
        self.assertEqual(templates.render(folder, "login", {"name": "A", "link": "L",
                                                            "valid_days": 7})[0][:4], "Your")
