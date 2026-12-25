import json

from club.settings import StartupProblem
from support import ClubTest


class Days(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip(places=5)       # 2027-05-01T08:00Z
        self.url = f"/trips/{self.walk}"

    def test_default_and_last_day(self):
        v = self.ok("GET", self.url)
        self.assertEqual((v["days"], v["last_day"]), (1, "2027-05-01"))
        self.ok("PATCH", self.url, {"days": 3})
        self.assertEqual(self.ok("GET", self.url)["last_day"], "2027-05-03")
        row = self.ok("GET", "/trips")["trips"][0]
        self.assertEqual((row["days"], row["last_day"]), (3, "2027-05-03"))

    def test_validation(self):
        for bad in (0, 31, -1, 1.5, "2", True, None, []):
            self.refused(400, "PATCH", self.url, {"days": bad, "title": "X"})
            self.refused(400, "POST", "/trips", {"title": "T", "starts_at": "2027-07-01T08:00:00Z", "places": 3,
                                                 "days": bad})
        self.assertEqual(self.ok("GET", self.url)["title"], "Peak walk")
        made = self.ok("POST", "/trips", {"title": "T", "starts_at": "2027-07-01T08:00:00Z", "places": 3, "days": 30})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{made}")["last_day"], "2027-07-30")
        self.ok("PATCH", self.url, {"days": 1})
        self.ok("PATCH", self.url, {"days": 30})

    def test_changing_sends_no_mail(self):
        self.join(self.walk, self.ann)
        before = len(self.mails())
        self.ok("PATCH", self.url, {"days": 4})
        self.assertEqual(len(self.mails()), before)

    def test_the_readers_calendar(self):
        far = self.trip(places=5, starts_at="2027-05-01T14:00:00Z", title="Far")     # 15:00 London, 02:00 next day in Auckland
        self.ok("PATCH", f"/trips/{far}", {"days": 3})
        self.ok("PATCH", "/me", {"timezone": "Pacific/Auckland"}, who=self.bob)
        self.assertEqual(self.ok("GET", f"/trips/{far}", who=self.ann)["last_day"], "2027-05-03")
        self.assertEqual(self.ok("GET", f"/trips/{far}", who=self.bob)["last_day"], "2027-05-04")
        self.join(far, self.bob)
        self.join(far, self.ann)
        entry = lambda who: self.ok("GET", "/me/trips", who=who)["trips"][0]
        self.assertEqual((entry(self.bob)["date"], entry(self.bob)["days"], entry(self.bob)["last_day"]),
                         ("2027-05-02", 3, "2027-05-04"))
        self.assertEqual((entry(self.ann)["date"], entry(self.ann)["last_day"]), ("2027-05-01", "2027-05-03"))

    def test_me_trips_by_date_lists_every_day(self):
        self.ok("PATCH", self.url, {"days": 3})
        one = self.trip(places=5, starts_at="2027-05-10T08:00:00Z", title="One")
        for t in (self.walk, one):
            self.join(t, self.ann)
        titles = lambda d: [t["title"] for t in self.ok("GET", f"/me/trips?date={d}", who=self.ann)["trips"]]
        self.assertEqual([titles(d) for d in ("2027-04-30", "2027-05-01", "2027-05-02", "2027-05-03", "2027-05-04")],
                         [[], ["Peak walk"], ["Peak walk"], ["Peak walk"], []])
        self.assertEqual(titles("2027-05-10"), ["One"])
        self.assertEqual(titles("2027-05-11"), [])

    def test_copy_and_series_and_export(self):
        self.ok("PATCH", self.url, {"days": 4})
        copy = self.ok("POST", f"{self.url}/copy", {"starts_at": "2027-09-01T08:00:00Z", "with": ["arrangements"]})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{copy}")["days"], 4)
        ids = self.ok("POST", "/trips", {"title": "T", "starts_at": "2027-07-01T08:00:00Z", "places": 3, "days": 2,
                                         "repeat": {"every_days": 7, "times": 2}})["ids"]
        self.assertEqual([self.ok("GET", f"/trips/{i}")["days"] for i in ids], [2, 2])
        export = self.ok("GET", "/export")
        self.assertEqual([t["days"] for t in export["trips"] if t["id"] == self.walk], [4])
        for t in export["trips"]:
            del t["days"]
        (self.data / "state.json").unlink()
        (self.data / "old.json").write_text(json.dumps(export))
        self.open(IMPORT_FILE=str(self.data / "old.json"))
        self.assertEqual(self.ok("GET", self.url)["days"], 1)


class Setting(ClubTest):
    def test_values(self):
        for bad in ("yes", 1, 0, None, []):
            (self.data / "config.json").write_text(json.dumps({"one_trip_at_a_time": bad}))
            with self.assertRaises(StartupProblem) as caught:
                self.open()
            self.assertNotIn("\n", str(caught.exception))
        for good in (True, False):
            (self.data / "config.json").write_text(json.dumps({"one_trip_at_a_time": good}))
            self.open()


class Off(ClubTest):
    def test_default_allows_both(self):
        ann = self.member("Ann Lee")
        a, b = self.trip(), self.trip()
        self.join(a, ann)
        self.join(b, ann)
        self.assertEqual(self.standing(b, ann), {"status": "going"})


class OneAtATime(ClubTest):
    config = {"one_trip_at_a_time": True, "late_window_hours": 72}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy = self.members("Ann Lee", "Bob Ray", "Cy Dee")
        self.a = self.trip(places=5, starts_at="2027-05-01T08:00:00Z", title="Hut weekend")
        self.ok("PATCH", f"/trips/{self.a}", {"days": 2})                  # 1 and 2 May
        self.b = self.trip(places=1, starts_at="2027-05-02T08:00:00Z", title="Sunday walk")
        self.c = self.trip(places=5, starts_at="2027-05-03T08:00:00Z", title="Monday walk")

    def signup(self, trip, who, **body):
        return self.call("POST", f"/trips/{trip}/signup", body, who=who)

    def test_clash_is_refused_even_to_wait(self):
        self.join(self.a, self.ann)
        message = self.refused(409, "POST", f"/trips/{self.b}/signup", {}, who=self.ann)
        self.assertIn("Hut weekend", message)
        self.join(self.b, self.bob)
        self.refused(409, "POST", f"/trips/{self.b}/signup", {}, who=self.ann)       # it would have been waiting
        self.assertEqual(self.standing(self.b, self.ann), {"status": "none"})
        self.join(self.c, self.ann)                                                   # no common day
        self.refused(409, "POST", f"/trips/{self.b}/signup", {"member_id": self.ann})   # an organiser too

    def test_waiting_cancelled_and_dropped_do_not_count(self):
        self.join(self.b, self.bob)
        self.join(self.b, self.ann)                    # only waiting on b
        self.join(self.a, self.ann)                    # allowed: waiting does not count
        self.leave(self.a, self.ann)
        self.ok("POST", f"/trips/{self.a}/cancel", {})
        self.assertEqual(self.signup(self.c, self.ann)[0], 200)
        self.assertEqual(self.signup(self.b, self.cy)[0], 200)
        self.ok("POST", f"/trips/{self.a}/restore", {})
        self.assertEqual(self.standing(self.a, self.ann), {"status": "none"})

    def test_each_members_own_calendar(self):
        self.ok("PATCH", "/me", {"timezone": "Pacific/Auckland"}, who=self.bob)
        early = self.trip(places=5, starts_at="2027-06-01T08:00:00Z", title="Early")       # 20:00 on 1 June in Auckland
        late = self.trip(places=5, starts_at="2027-06-01T14:00:00Z", title="Late")        # 02:00 on 2 June in Auckland
        for who in (self.ann, self.bob):
            self.join(early, who)
        self.assertEqual(self.signup(late, self.bob)[0], 200)
        self.refused(409, "POST", f"/trips/{late}/signup", {}, who=self.ann)

    def test_places_pass_by_the_clashing(self):
        self.join(self.b, self.bob)
        for who in (self.ann, self.cy):
            self.join(self.b, who)
        self.join(self.a, self.ann)
        self.leave(self.b, self.bob)
        self.assertEqual(self.standing(self.b, self.cy), {"status": "going"})
        self.assertEqual(self.standing(self.b, self.ann), {"status": "waiting", "position": 1})
        self.assertEqual(self.mailed("moved"), ["cy"])

    def test_clash_ending_lets_them_have_the_free_place(self):
        self.join(self.b, self.bob)
        self.join(self.b, self.ann)
        self.join(self.a, self.ann)
        self.leave(self.b, self.bob)
        self.assertEqual(self.standing(self.b, self.ann), {"status": "waiting", "position": 1})
        self.leave(self.a, self.ann)
        self.assertEqual(self.standing(self.b, self.ann), {"status": "going"})

    def test_open_offer_cannot_be_accepted_by_someone_going_elsewhere(self):
        self.join(self.b, self.bob)
        self.join(self.b, self.ann)
        self.join(self.b, self.cy)
        self.set_time("2027-04-30T09:00:00Z")           # within 72 hours of Sunday's start
        self.leave(self.b, self.bob)                    # everyone waiting is asked
        self.assertEqual(sorted(self.mailed("offer")), ["ann", "cy"])
        self.assertEqual(self.standing(self.b, self.ann), {"status": "offered"})
        self.join(self.a, self.ann)
        self.assertEqual(self.standing(self.b, self.ann), {"status": "waiting", "position": 1})
        message = self.refused(409, "POST", f"/trips/{self.b}/accept", {}, who=self.ann)
        self.assertIn("Hut weekend", message)
        self.ok("POST", f"/trips/{self.b}/accept", {}, who=self.cy)
        self.assertEqual(self.standing(self.b, self.cy), {"status": "going"})

    def test_transfer_ignores_the_trip_left(self):
        self.join(self.a, self.ann)
        self.ok("POST", f"/trips/{self.a}/transfer", {"to": self.b}, who=self.ann)
        self.assertEqual(self.standing(self.b, self.ann), {"status": "going"})
        self.assertEqual(self.standing(self.a, self.ann), {"status": "none"})

    def test_transfer_to_a_clash_with_another_trip_is_refused(self):
        self.join(self.a, self.ann)
        self.join(self.c, self.ann)
        spare = self.trip(places=5, starts_at="2027-05-02T09:00:00Z", title="Spare")   # clashes with Hut weekend
        self.refused(409, "POST", f"/trips/{self.c}/transfer", {"to": spare}, who=self.ann)
        self.assertEqual(self.standing(self.c, self.ann), {"status": "going"})

    def test_nobody_loses_a_place_and_guests_are_fine(self):
        self.join(self.b, self.ann)
        self.join(self.c, self.ann)
        self.ok("PATCH", f"/trips/{self.c}", {"starts_at": "2027-05-02T12:00:00Z"})      # now clashes with b
        self.assertEqual([self.standing(t, self.ann)["status"] for t in (self.b, self.c)], ["going", "going"])
        self.assertEqual(self.signup(self.c, self.ann, guest_name="Gus")[0], 200)
        self.ok("PATCH", f"/trips/{self.c}", {"days": 5})
        self.assertEqual(self.standing(self.c, self.ann), {"status": "going"})

    def test_restoring_a_trip_keeps_both_places(self):
        self.join(self.b, self.ann)
        self.ok("POST", f"/trips/{self.b}/cancel", {})
        self.join(self.a, self.ann)
        self.ok("POST", f"/trips/{self.b}/restore", {})
        self.assertEqual([self.standing(t, self.ann)["status"] for t in (self.a, self.b)], ["going", "going"])

    def test_the_kept_places_are_refused_too(self):
        self.join(self.a, self.ann)
        self.ok("PATCH", f"/trips/{self.b}", {"places_kept": 1})
        self.refused(409, "POST", f"/trips/{self.b}/signup", {"member_id": self.ann, "use_kept": True})
