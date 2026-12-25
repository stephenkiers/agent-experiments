import json

from support import ClubTest, START, AFTER


class Leaders(ClubTest):
    config = {"guest_limit": 3}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy, self.dan, self.eve = self.members("Ann Lee", "Bob Ray", "Cy Dee", "Dan Fox", "Eve Kay")

    def walk(self, leader, goers=(), start=START, distance=None, title="Walk", guests=None):
        trip = self.trip(starts_at=start, title=title)
        for who in (leader, *goers):
            self.ok("POST", f"/trips/{trip}/signup", {"guests": guests.get(who, [])} if guests else {}, who=who)
        self.ok("PUT", f"/trips/{trip}/leader", {"member_id": leader})
        if distance is not None:
            self.ok("PATCH", f"/trips/{trip}", {"distance_km": distance})
        return trip

    def leaders(self, who=1, year=""):
        return self.ok("GET", f"/leaders{year}", who=who)

    def stars(self, trip, who, stars):
        self.ok("PUT", f"/trips/{trip}/feedback", {"stars": stars}, who=who)

    def register(self, trip, **body):
        self.ok("PUT", f"/trips/{trip}/register", body)

    # ----- /leaders ------------------------------------------------------------------------------

    def test_who_and_year(self):
        self.refused(403, "GET", "/leaders", who=self.bob)
        self.at(AFTER)
        self.assertEqual(self.leaders(), {"year": 2027, "leaders": [], "no_leader": 0})
        for bad in ("?year=27", "?year=abcd", "?year=", "?year=20277"):
            self.refused(400, "GET", f"/leaders{bad}")

    def test_figures_and_order(self):
        a = self.walk(self.bob, [self.cy, self.dan], distance=12.5)
        b = self.walk(self.ann, [self.cy], start="2027-05-08T08:00:00Z", distance=0.3)
        c = self.walk(self.bob, [self.cy], start="2027-05-15T08:00:00Z", distance=0.4)
        self.at("2027-05-16T08:00:00Z")
        shown = self.leaders()
        self.assertEqual([(l["member_id"], l["trips"], l["people"], l["no_shows"], l["distance_km"], l["average"])
                          for l in shown["leaders"]],
                         [(self.bob, 2, 3, 0, 12.9, None), (self.ann, 1, 1, 0, 0.3, None)])
        self.assertEqual(shown["leaders"][0]["name"], "Bob Ray")
        self.assertEqual(shown["no_leader"], 0)

    def test_only_started_uncancelled_trips_of_the_year(self):
        self.walk(self.bob, [self.cy])
        future = self.walk(self.bob, [self.cy], start="2027-06-01T08:00:00Z", title="Future")
        gone = self.walk(self.bob, [self.cy], start="2027-05-08T08:00:00Z", title="Gone")
        self.ok("POST", f"/trips/{gone}/cancel", {})
        self.at("2027-05-10T08:00:00Z")
        self.assertEqual([l["trips"] for l in self.leaders()["leaders"]], [1])
        self.assertEqual(self.leaders(year="?year=2026")["leaders"], [])
        self.assertEqual(self.leaders(year="?year=2027")["year"], 2027)

    def test_no_leader_and_absent_leader(self):
        self.walk(self.bob, [self.cy], title="Led")
        t = self.trip(starts_at="2027-05-08T08:00:00Z", title="Nobody")
        self.ok("POST", f"/trips/{t}/signup", {}, who=self.cy)
        absent = self.walk(self.dan, [self.cy], start="2027-05-15T08:00:00Z", title="Absent")
        self.at("2027-05-15T07:00:00Z")
        self.register(absent, present=[self.cy], absent=[self.dan])
        self.at("2027-05-16T08:00:00Z")
        shown = self.leaders()
        self.assertEqual([l["member_id"] for l in shown["leaders"]], [self.bob])
        self.assertEqual(shown["no_leader"], 2)
        self.register(absent, present=[self.cy, self.dan])
        shown = self.leaders()
        self.assertEqual([l["member_id"] for l in shown["leaders"]], [self.bob, self.dan])
        self.assertEqual(shown["no_leader"], 1)

    def test_people_and_no_shows_count_guests(self):
        t = self.walk(self.bob, [self.cy, self.dan], guests={self.bob: [{"name": "B1"}], self.cy: [{"name": "C1"}, {"name": "C2"}]})
        self.at("2027-05-01T07:00:00Z")
        self.register(t, present=[self.bob, self.cy], absent=[self.dan],
                      guests_absent=[{"member_id": self.cy, "name": "C2"}])
        self.at(AFTER)
        row = self.leaders()["leaders"][0]
        self.assertEqual((row["people"], row["no_shows"]), (3, 2))   # B1, Cy, C1 | C2, Dan

    def test_average_pools_stars(self):
        a = self.walk(self.bob, [self.cy, self.dan, self.eve], title="A")
        b = self.walk(self.bob, [self.cy], start="2027-05-08T08:00:00Z", title="B")
        self.at("2027-05-09T08:00:00Z")
        for who, n in ((self.cy, 5), (self.dan, 4), (self.eve, 4)):
            self.stars(a, who, n)
        self.stars(b, self.cy, 4)
        self.assertEqual(self.leaders()["leaders"][0]["average"], 4.3)      # 17 / 4 = 4.25 goes up
        self.stars(b, self.cy, 5)
        self.assertEqual(self.leaders()["leaders"][0]["average"], 4.5)

    # ----- /me/leading --------------------------------------------------------------------------

    def test_my_leading(self):
        self.assertEqual(self.ok("GET", "/me/leading", who=self.bob),
                         {"trips": 0, "people": 0, "no_shows": 0, "distance_km": 0, "average": None, "to_come": []})
        a = self.walk(self.bob, [self.cy, self.dan, self.eve], distance=10)
        later = self.walk(self.bob, [self.cy], start="2027-07-01T08:00:00Z", title="Later")
        soon = self.walk(self.bob, [], start="2027-06-01T08:00:00Z", title="Soon")
        self.at("2027-05-02T08:00:00Z")
        for who, n in ((self.cy, 5), (self.dan, 4)):
            self.stars(a, who, n)
        mine = self.ok("GET", "/me/leading", who=self.bob)
        self.assertEqual((mine["trips"], mine["people"], mine["distance_km"]), (1, 3, 10))
        self.assertIsNone(mine["average"])                       # fewer than 3 stars, not an organiser
        self.assertEqual(mine["to_come"], [
            {"id": soon, "title": "Soon", "starts_at": "2027-06-01T08:00:00Z", "date": "2027-06-01", "people_going": 1},
            {"id": later, "title": "Later", "starts_at": "2027-07-01T08:00:00Z", "date": "2027-07-01", "people_going": 2}])
        self.stars(a, self.eve, 4)
        self.assertEqual(self.ok("GET", "/me/leading", who=self.bob)["average"], 4.3)
        self.assertEqual(self.ok("GET", "/me/leading?year=2026", who=self.bob)["trips"], 0)
        self.assertEqual(len(self.ok("GET", "/me/leading?year=2026", who=self.bob)["to_come"]), 2)
        self.refused(400, "GET", "/me/leading?year=", who=self.bob)
        self.refused(400, "GET", "/me/leading?year=x", who=self.bob)

    def test_organiser_sees_average_with_few_stars(self):
        a = self.walk(1, [self.cy], title="Mine")
        self.at(AFTER)
        self.stars(a, self.cy, 4)
        self.assertEqual(self.ok("GET", "/me/leading")["average"], 4)


class Thanks(ClubTest):
    config = {"leader_thanks_days": 2}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy, self.dan, self.eve = self.members("Ann Lee", "Bob Ray", "Cy Dee", "Dan Fox", "Eve Kay")
        self.trip_id = self.trip()
        for who in (self.bob, self.cy, self.dan, self.eve):
            self.ok("POST", f"/trips/{self.trip_id}/signup", {}, who=who)
        self.ok("PUT", f"/trips/{self.trip_id}/leader", {"member_id": self.bob})

    def thanks(self):
        return self.mails("leader_thanks")

    def test_sent_once_on_the_day_and_hour(self):
        self.at("2027-05-03T07:59:00Z")        # 08:59 in London
        self.assertEqual(self.thanks(), [])
        self.at("2027-05-03T08:00:00Z")        # 09:00
        mails = self.thanks()
        self.assertEqual(len(mails), 1)
        self.assertEqual(mails[0]["to"], "bob@example.org")
        self.assertIn("Peak walk", mails[0]["subject"])
        self.assertIn("People: 3", mails[0]["body"].splitlines())
        self.assertNotIn("Stars:", mails[0]["body"])
        self.at("2027-05-10T08:00:00Z")
        self.assertEqual(len(self.thanks()), 1)

    def test_stars_line_from_three(self):
        self.at(AFTER)
        for who, n in ((self.cy, 5), (self.dan, 4), (self.eve, 4)):
            self.ok("PUT", f"/trips/{self.trip_id}/feedback", {"stars": n}, who=who)
        self.at("2027-05-03T08:00:00Z")
        self.assertIn("Stars: 4.3", self.thanks()[0]["body"].splitlines())

    def test_two_stars_no_line(self):
        self.at(AFTER)
        for who, n in ((self.cy, 5), (self.dan, 4)):
            self.ok("PUT", f"/trips/{self.trip_id}/feedback", {"stars": n}, who=who)
        self.at("2027-05-03T08:00:00Z")
        self.assertNotIn("Stars:", self.thanks()[0]["body"])

    def test_too_late_is_not_sent(self):
        self.at("2027-06-10T08:00:00Z")       # more than 30 days after the due hour
        self.assertEqual(self.thanks(), [])

    def test_last_day_of_a_longer_trip(self):
        self.ok("PATCH", f"/trips/{self.trip_id}", {"days": 3})
        self.at("2027-05-04T08:00:00Z")
        self.assertEqual(self.thanks(), [])
        self.at("2027-05-05T08:00:00Z")
        self.assertEqual(len(self.thanks()), 1)

    def test_nobody_absent_cancelled_or_left(self):
        t2 = self.trip(title="No leader")
        self.ok("POST", f"/trips/{t2}/signup", {}, who=self.cy)
        self.at("2027-05-01T07:00:00Z")
        self.ok("PUT", f"/trips/{self.trip_id}/register", {"present": [self.cy], "absent": [self.bob]})
        self.at("2027-05-03T08:00:00Z")
        self.assertEqual(self.thanks(), [])

    def test_left_the_club(self):
        self.ok("DELETE", f"/members/{self.bob}")
        self.at("2027-05-03T08:00:00Z")
        self.assertEqual(self.thanks(), [])

    def test_register_put_right_later_sends_no_second_mail(self):
        self.at("2027-05-01T07:00:00Z")
        self.ok("PUT", f"/trips/{self.trip_id}/register", {"present": [self.bob, self.cy, self.dan], "absent": [self.eve]})
        self.at("2027-05-03T08:00:00Z")
        self.assertIn("People: 2", self.thanks()[0]["body"].splitlines())
        self.ok("PUT", f"/trips/{self.trip_id}/register", {"present": [self.bob, self.cy, self.dan, self.eve]})
        self.at("2027-05-04T08:00:00Z")
        self.assertEqual(len(self.thanks()), 1)
        self.assertEqual(self.ok("GET", "/leaders")["leaders"][0]["people"], 3)

    def test_export_carries_thanked_and_old_export_loads(self):
        self.at("2027-05-03T08:00:00Z")
        exported = self.ok("GET", "/export")
        self.assertTrue(next(t for t in exported["trips"] if t["id"] == self.trip_id)["leader_thanked"])
        for t in exported["trips"]:
            t.pop("leader_thanked")
        source = self.data / "old.json"
        source.write_text(json.dumps(exported))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.open(IMPORT_FILE=str(source))
        self.assertEqual(self.ok("GET", f"/trips/{self.trip_id}")["title"], "Peak walk")

    def test_setting_values(self):
        for bad in (0, 31, 1.5, "3", True, -1):
            (self.data / "config.json").write_text(json.dumps({"leader_thanks_days": bad}))
            with self.assertRaises(Exception):
                self.open()
        for good in (1, 30, None):
            (self.data / "config.json").write_text(json.dumps({"leader_thanks_days": good}))
            self.open()


class Off(ClubTest):
    def test_nothing_without_the_setting(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        trip = self.trip()
        self.ok("POST", f"/trips/{trip}/signup", {}, who=bob)
        self.ok("PUT", f"/trips/{trip}/leader", {"member_id": bob})
        self.at("2027-05-10T08:00:00Z")
        self.assertEqual(self.mails("leader_thanks"), [])
