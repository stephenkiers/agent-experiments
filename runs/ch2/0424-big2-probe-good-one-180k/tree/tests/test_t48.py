from support import LATE, ClubTest

LATER = "2027-05-12T08:00:00Z"


class Transfer(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy, self.dan = self.members("Ann Lee", "Bob Ray", "Cy Dee", "Dan Fox")
        self.a = self.trip(places=2, title="First walk")
        self.b = self.trip(places=3, starts_at=LATER, title="Second walk")
        self.ua, self.ub = f"/trips/{self.a}", f"/trips/{self.b}"

    def go(self, who, to=None, trip=None, **more):
        return self.call("POST", f"/trips/{trip or self.a}/transfer", {"to": to or self.b, **more}, who=who)

    def test_going_to_going_with_guest_and_bed(self):
        self.ok("POST", f"{self.ua}/signup", {"guest_name": "Gus", "guest_diet": "vegan", "guest_allergies": ["nuts"],
                                              "bed": False}, who=self.ann)
        self.join(self.a, self.bob)
        self.join(self.a, self.cy)          # waiting
        self.assertEqual(self.go(self.ann), (200, {"status": "going"}))
        self.assertEqual(self.standing(self.a, self.ann), {"status": "none"})
        booking = [g for g in self.ok("GET", self.ub)["going"] if g["member_id"] == self.ann][0]
        self.assertEqual((booking["guest_name"], booking["bed"]), ("Gus", False))
        export = self.ok("GET", "/export")
        saved = [b for b in export["trips"][1]["going"] if b["member_id"] == self.ann][0]
        self.assertEqual((saved["guest_diet"], saved["guest_allergies"]), ("vegan", ["nuts"]))
        self.assertEqual(self.standing(self.a, self.cy), {"status": "going"})      # the place was passed on
        self.assertEqual(self.mailed("moved"), ["bob", "cy"])      # ann's seats were two
        self.assertEqual(self.mailed("transferred"), ["ann"])      # her own change gets her a copy (Change 87)
        self.assertEqual(self.mails("booked") + self.mails("waiting") + self.mails("dropped"), [])

    def test_waiting_and_going_to_waiting(self):
        self.ok("PATCH", self.ub, {"places": 1})
        self.join(self.b, self.dan)
        self.join(self.a, self.ann)
        self.join(self.a, self.bob)
        self.join(self.a, self.cy)
        self.join(self.a, self.dan)
        self.assertEqual(self.go(self.cy), (200, {"status": "waiting", "position": 1}))
        self.assertEqual(self.go(self.bob), (200, {"status": "waiting", "position": 2}))
        self.assertEqual(self.standing(self.a, self.dan), {"status": "going"})
        self.assertEqual(self.standing(self.b, self.cy), {"status": "waiting", "position": 1})

    def test_refused_by_the_other_trip_changes_nothing(self):
        self.ok("PATCH", self.ub, {"places": 1, "reserve_limit": 0})
        self.join(self.b, self.dan)
        for who in (self.ann, self.bob, self.cy):
            self.join(self.a, who)
        before = self.ok("GET", "/export")["trips"][0]
        for who in (self.cy, self.ann):
            status, reply = self.go(who)
            self.assertEqual(status, 409)
            self.assertTrue(reply["message"])
        self.assertEqual(self.ok("GET", "/export")["trips"][0], before)
        self.assertEqual(self.standing(self.a, self.cy), {"status": "waiting", "position": 1})

    def test_bad_calls(self):
        self.join(self.a, self.ann)
        for bad in (None, "2", True, 1.5, [], self.a):
            self.assertEqual(self.call("POST", f"{self.ua}/transfer", {"to": bad}, who=self.ann)[0], 400, bad)
        self.assertEqual(self.call("POST", f"{self.ua}/transfer", {}, who=self.ann)[0], 400)
        self.assertEqual(self.go(self.ann, to=99)[0], 404)
        self.assertEqual(self.go(self.ann, trip=99)[0], 404)
        self.assertEqual(self.go(self.ann, member_id=self.bob)[0], 403)
        self.assertEqual(self.go(1, member_id=99)[0], 404)
        self.assertEqual(self.standing(self.a, self.ann), {"status": "going"})

    def test_conflicts(self):
        self.assertEqual(self.go(self.ann)[0], 409)         # no booking here
        self.join(self.a, self.ann)
        self.join(self.b, self.ann)
        self.assertEqual(self.go(self.ann)[0], 409)         # already on the other
        self.leave(self.b, self.ann)
        c = self.trip(places=2, starts_at="2027-05-20T08:00:00Z", title="Third")
        self.ok("POST", f"/trips/{c}/cancel", {})
        self.assertEqual(self.go(self.ann, to=c)[0], 409)
        self.ok("POST", f"{self.ub}/cancel", {})
        self.assertEqual(self.go(self.ann)[0], 409)
        self.assertEqual(self.standing(self.a, self.ann), {"status": "going"})

    def test_started_trips(self):
        self.join(self.a, self.ann)
        self.at("2027-05-01T08:30:00Z")
        self.assertEqual(self.go(self.ann)[0], 409)
        self.assertEqual(self.go(self.ann, trip=self.b, to=self.a)[0], 409)
        self.at("2027-04-30T08:30:00Z")
        self.assertEqual(self.go(self.ann)[0], 200)

    def test_late_drop_still_shares(self):
        self.join(self.a, self.ann)
        self.join(self.a, self.bob)
        self.ok("POST", f"{self.ua}/costs", {"description": "Hut", "amount": "30"}, who=self.ann)
        self.set_time(LATE)
        self.assertEqual(self.go(self.bob)[0], 200)
        shares = {s["member_id"]: s["balance_pence"] for s in self.ok("GET", f"{self.ua}/settlement")["shares"]}
        self.assertEqual(shares, {self.ann: 1500, self.bob: -1500})

    def test_deposit_goes_along(self):
        self.join(self.a, self.ann)
        self.join(self.a, self.bob)
        self.ok("PATCH", self.ua, {"deposit": "10"})
        self.ok("PATCH", self.ub, {"deposit": "10"})
        for who in (self.ann, self.bob):
            self.ok("POST", f"{self.ua}/deposits", {"member_id": who, "held_by": 1, "amount": "10"})
        self.join(self.b, self.bob)
        self.ok("POST", f"{self.ub}/deposits", {"member_id": self.bob, "held_by": self.cy, "amount": "7"})
        self.leave(self.b, self.bob)
        self.go(self.ann)
        self.go(self.bob)
        there = {d["member_id"]: d for d in self.ok("GET", f"{self.ub}/deposits")["deposits"]}
        self.assertEqual((there[self.ann]["paid_pence"], there[self.bob]["paid_pence"]), (1000, 700))
        here = {d["member_id"]: d["paid_pence"] for d in self.ok("GET", f"{self.ua}/deposits")["deposits"]}
        self.assertEqual(here.get(self.ann, 0), 0)
        self.assertEqual(here[self.bob], 1000)        # theirs stayed: the other trip had one already

    def test_answers_stay_behind(self):
        for url in (self.ua, self.ub):
            self.ok("PATCH", url, {"questions": [{"text": "Train?"}]})
        self.join(self.a, self.ann)
        self.ok("PUT", f"{self.ua}/answers", {"answers": {"1": "9:15"}}, who=self.ann)
        self.go(self.ann)
        self.assertEqual(self.ok("GET", f"{self.ub}/answers", who=self.ann)["answers"], {})

    def test_organiser_for_someone(self):
        self.join(self.a, self.ann)
        self.join(self.a, self.bob)
        self.join(self.a, self.cy)
        self.assertEqual(self.go(1, member_id=self.ann), (200, {"status": "going"}))
        self.assertEqual(self.go(1, member_id=self.cy), (200, {"status": "going"}))
        self.assertEqual(self.mailed("transferred"), ["ann", "cy"])
        mail = self.mails("transferred")[0]
        self.assertIn("First walk", mail["body"])
        self.assertIn("Second walk", mail["body"])
        self.assertIn("You are going.", mail["body"])
        self.assertEqual(self.mails("booked") + self.mails("waiting") + self.mails("dropped"), [])
        self.assertEqual(self.mailed("moved"), ["cy"])      # what dropping out and signing up would do
        actions = [e["action"] for e in self.ok("GET", "/log")["log"]]
        self.assertEqual(actions.count("moved a member to another trip"), 2)

    def test_organiser_puts_someone_on_a_waiting_list(self):
        self.ok("PATCH", self.ub, {"places": 1})
        self.join(self.b, self.dan)
        self.join(self.a, self.ann)
        self.go(1, member_id=self.ann)
        self.assertIn("You are number 1 on the waiting list.", self.mails("transferred")[0]["body"])

    def test_own_transfer_sends_a_copy_to_the_mover(self):
        self.join(self.a, 1)
        self.assertEqual(self.go(1)[0], 200)
        self.assertEqual(self.mailed("transferred"), ["boss"])
        actions = [e["action"] for e in self.ok("GET", "/log")["log"]]
        self.assertNotIn("moved a member to another trip", actions)

    def test_guests_not_allowed_now_is_a_409(self):
        self.join(self.a, self.ann, guest="Gus")
        (self.data / "config.json").write_text('{"guest_limit": 0}')
        self.open()
        status, reply = self.go(self.ann)
        self.assertEqual(status, 409)
        self.assertEqual(self.standing(self.a, self.ann), {"status": "going"})
