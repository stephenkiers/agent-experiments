import json

from support import ClubTest


class NeedsTrips(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy = self.members("Ann Lee", "Bob Ray", "Cy Dee")
        self.a = self.trip(places=5, starts_at="2027-04-10T08:00:00Z", title="A")
        self.b = self.trip(places=5, starts_at="2027-04-12T08:00:00Z", title="B")
        self.c = self.trip(places=5, starts_at="2027-04-14T08:00:00Z", title="C")
        self.ok("PATCH", f"/trips/{self.a}", {"grade": "hard"})
        self.ok("PATCH", f"/trips/{self.c}", {"grade": "moderate"})
        for trip in (self.a, self.b, self.c):
            self.join(trip, self.ann)
        self.join(self.a, self.bob)
        self.at("2027-04-14T07:00:00Z")
        self.ok("PUT", f"/trips/{self.c}/register", {"absent": [self.ann]})
        self.at("2027-04-20T12:00:00Z")    # Ann has 2 walks (A, B), Bob 1, Cy 0
        self.ridge = self.trip(places=1, starts_at="2027-06-01T08:00:00Z", title="Ridge")
        self.url = f"/trips/{self.ridge}"

    def ridge_view(self, who):
        return self.ok("GET", self.url, who=who)

    def sign(self, who, member=None, **body):
        if member is not None:
            body["member_id"] = member
        return self.call("POST", f"{self.url}/signup", body, who=who)

    def test_defaults_and_fields(self):
        v = self.ridge_view(self.ann)
        self.assertEqual((v["needs_trips"], v["needs_trips_grade"], v["walks_missing"]), (0, None, 0))
        self.assertEqual(self.ok("GET", "/trips")["trips"][0]["needs_trips"], 0)

    def test_validation(self):
        for bad in (-1, 1.5, "2", True, None, []):
            self.refused(400, "PATCH", self.url, {"needs_trips": bad, "title": "X"})
            self.refused(400, "POST", "/trips", {"title": "T", "starts_at": "2027-07-01T08:00:00Z", "places": 3,
                                                 "needs_trips": bad})
        for bad in ("extreme", 3, True, []):
            self.refused(400, "PATCH", self.url, {"needs_trips_grade": bad, "title": "X"})
            self.refused(400, "POST", "/trips", {"title": "T", "starts_at": "2027-07-01T08:00:00Z", "places": 3,
                                                 "needs_trips_grade": bad})
        self.assertEqual(self.ridge_view(1)["title"], "Ridge")
        made = self.ok("POST", "/trips", {"title": "T", "starts_at": "2027-07-01T08:00:00Z", "places": 3,
                                          "needs_trips": 4, "needs_trips_grade": "easy"})["id"]
        v = self.ok("GET", f"/trips/{made}")
        self.assertEqual((v["needs_trips"], v["needs_trips_grade"]), (4, "easy"))
        self.ok("PATCH", f"/trips/{made}", {"needs_trips_grade": None})
        self.assertEqual(self.ok("GET", f"/trips/{made}")["needs_trips_grade"], None)
        self.assertEqual(self.ok("GET", f"/trips/{made}")["needs_trips"], 4)

    def test_refused_with_too_few_walks(self):
        self.ok("PATCH", self.url, {"needs_trips": 2})
        message = self.refused(409, "POST", f"{self.url}/signup", {}, who=self.bob)
        self.assertIn("2", message)
        self.assertIn("1", message)
        self.refused(409, "POST", f"{self.url}/signup", {}, who=self.cy)
        self.assertEqual(self.sign(self.ann)[0], 200)
        self.assertEqual(self.standing(self.ridge, self.bob), {"status": "none"})

    def test_waiting_is_refused_too(self):
        self.ok("PATCH", self.url, {"needs_trips": 2})
        self.join(self.ridge, self.ann)
        self.assertEqual(self.sign(self.bob)[0], 409)
        self.assertEqual(self.sign(self.cy)[0], 409)

    def test_grade_counts_that_grade_or_harder(self):
        self.ok("PATCH", self.url, {"needs_trips": 1, "needs_trips_grade": "moderate"})   # Ann: A hard counts
        self.assertEqual(self.sign(self.ann)[0], 200)
        self.assertEqual(self.sign(self.bob)[0], 200)        # Bob has A (hard)
        self.ok("PATCH", self.url, {"needs_trips": 2, "needs_trips_grade": "hard"})
        self.assertEqual(self.ridge_view(self.ann)["walks_missing"], 1)      # B has no grade
        self.ok("PATCH", self.url, {"needs_trips": 2, "needs_trips_grade": None})
        self.assertEqual(self.ridge_view(self.ann)["walks_missing"], 0)

    def test_organisers_are_not_refused(self):
        self.ok("PATCH", self.url, {"needs_trips": 5})
        self.assertEqual(self.sign(1, member=self.cy)[0], 200)
        self.assertEqual(self.sign(1)[0], 200)

    def test_guest_needs_no_walks_and_guest_can_be_added_later(self):
        self.ok("PATCH", self.url, {"needs_trips": 2})
        self.ok("PATCH", self.url, {"places": 4})
        self.assertEqual(self.sign(self.ann, guest_name="Gus")[0], 200)
        self.ok("PATCH", self.url, {"needs_trips": 0})
        self.join(self.ridge, self.cy)
        self.ok("PATCH", self.url, {"needs_trips": 9})
        self.assertEqual(self.sign(self.cy, guest_name="Zed")[0], 200)       # adding a guest is not looked at
        self.assertEqual(self.sign(self.cy)[0], 200)                         # repeat of a booking
        self.assertEqual(self.standing(self.ridge, self.cy)["status"], "going")

    def test_raising_puts_nobody_off_and_waiting_can_be_given_a_place(self):
        self.join(self.ridge, self.ann)
        self.join(self.ridge, self.cy)                   # waits (one place)
        self.ok("PATCH", self.url, {"needs_trips": 9})
        self.assertEqual(self.standing(self.ridge, self.cy), {"status": "waiting", "position": 1})
        self.leave(self.ridge, self.ann)
        self.assertEqual(self.standing(self.ridge, self.cy), {"status": "going"})

    def test_walks_missing_and_for_me(self):
        self.ok("PATCH", self.url, {"needs_trips": 3})
        other = self.trip(places=5, starts_at="2027-06-02T08:00:00Z", title="Easy")
        self.assertEqual([self.ridge_view(m)["walks_missing"] for m in (self.ann, self.bob, self.cy, 1)],
                         [1, 2, 3, 3])
        self.assertEqual(self.ok("GET", f"/trips/{self.ridge}", who=self.ann)["walks_missing"], 1)
        names = lambda q, who: [t["title"] for t in self.ok("GET", f"/trips{q}", who=who)["trips"]]
        self.assertEqual(names("", self.cy), ["Ridge", "Easy"])
        self.assertEqual(names("?for_me=1", self.cy), ["Easy"])
        self.assertEqual(names("?for_me=1", 1), ["Easy"])        # the plain difference for organisers too
        self.assertEqual(names("?for_me=0", self.cy), ["Ridge", "Easy"])
        self.refused(400, "GET", "/trips?for_me=yes", who=self.cy)
        self.ok("PATCH", f"/trips/{other}", {"grade": "easy"})
        self.assertEqual(names("?for_me=1&grade=easy", self.cy), ["Easy"])
        self.assertEqual(names("?for_me=1&grade=hard", self.cy), [])
        self.ok("PATCH", f"/trips/{self.ridge}", {"needs_trips": 1})
        self.join(self.ridge, self.ann)
        self.ok("PATCH", f"/trips/{self.ridge}", {"needs_trips": 9})
        self.assertEqual(names("?for_me=1", self.ann), ["Ridge", "Easy"])      # booked: stays
        self.assertEqual(names("?for_me=1&past=1", self.ann), ["A", "B", "C", "Ridge", "Easy"])

    def test_for_me_with_series(self):
        made = self.ok("POST", "/trips", {"title": "S", "starts_at": "2027-07-01T08:00:00Z", "places": 3,
                                          "needs_trips": 3, "repeat": {"every_days": 7, "times": 2}})["ids"]
        self.assertEqual(self.ok("GET", f"/trips?series={made[0]}&for_me=1", who=self.cy)["trips"], [])
        self.assertEqual(len(self.ok("GET", f"/trips?series={made[0]}&for_me=1", who=1)["trips"]), 0)
        self.assertEqual(len(self.ok("GET", f"/trips?series={made[0]}", who=self.cy)["trips"]), 2)
        self.ok("PATCH", f"/trips/{made[1]}", {"needs_trips": 0})
        self.assertEqual([t["id"] for t in self.ok("GET", f"/trips?series={made[0]}&for_me=1", who=self.cy)["trips"]],
                         [made[1]])

    def test_register_put_right_counts_at_once(self):
        self.ok("PATCH", self.url, {"needs_trips": 2})
        self.assertEqual(self.ridge_view(self.ann)["walks_missing"], 0)
        self.ok("PUT", f"/trips/{self.b}/register", {"absent": [self.ann]})
        self.assertEqual(self.ridge_view(self.ann)["walks_missing"], 1)
        self.assertEqual(self.sign(self.ann)[0], 409)
        self.ok("PUT", f"/trips/{self.b}/register", {"present": [self.ann]})
        self.assertEqual(self.ridge_view(self.ann)["walks_missing"], 0)
        self.assertEqual(self.sign(self.ann)[0], 200)

    def test_copy_and_export(self):
        self.ok("PATCH", self.url, {"needs_trips": 3, "needs_trips_grade": "hard"})
        copy = self.ok("POST", f"{self.url}/copy", {"starts_at": "2027-09-01T08:00:00Z", "with": ["arrangements"]})["id"]
        v = self.ok("GET", f"/trips/{copy}")
        self.assertEqual((v["needs_trips"], v["needs_trips_grade"]), (3, "hard"))
        export = self.ok("GET", "/export")
        mine = [t for t in export["trips"] if t["id"] == self.ridge][0]
        self.assertEqual((mine["needs_trips"], mine["needs_trips_grade"]), (3, "hard"))
        for t in export["trips"]:
            del t["needs_trips"], t["needs_trips_grade"]
        (self.data / "state.json").unlink()
        (self.data / "old.json").write_text(json.dumps(export))
        self.open(IMPORT_FILE=str(self.data / "old.json"))
        v = self.ridge_view(self.cy)
        self.assertEqual((v["needs_trips"], v["needs_trips_grade"], v["walks_missing"]), (0, None, 0))

    def test_transfer_is_a_sign_up_too(self):
        self.ok("PATCH", self.url, {"needs_trips": 2})
        other = self.trip(places=5, starts_at="2027-06-02T08:00:00Z", title="Other")
        self.join(other, self.bob)
        self.refused(409, "POST", f"/trips/{other}/transfer", {"to": self.ridge}, who=self.bob)
        self.assertEqual(self.standing(other, self.bob), {"status": "going"})
        self.ok("POST", f"/trips/{other}/transfer", {"to": self.ridge, "member_id": self.bob})
        self.assertEqual(self.standing(self.ridge, self.bob), {"status": "going"})
