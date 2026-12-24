"""Change 4: close sign-ups before the start."""

from club.settings import StartupProblem
from support import START, ClubTest


class SignupClosesTest(ClubTest):
    config = {"signup_closes_hours": 12}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(places=1)

    def test_signup_is_open_until_the_closing_hour(self):
        self.set_time("2027-04-30T20:00:00Z")  # exactly 12 hours before 08:00
        self.assertEqual(self.join(self.walk, self.ann)["status"], "going")

    def test_signup_after_closing_is_refused_with_a_message(self):
        self.set_time("2027-04-30T20:00:01Z")
        self.assertTrue(self.refused(409, "POST", f"/trips/{self.walk}/signup", {}, who=self.ann))
        self.assertEqual(self.standing(self.walk, self.ann), {"status": "none"})
        self.refused(409, "POST", f"/trips/{self.walk}/signup", {"member_id": self.bob})

    def test_dropping_out_and_accepting_still_work(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.set_time("2027-04-30T21:00:00Z")
        self.join(self.walk, self.ann)  # repeating a sign-up changes nothing
        self.leave(self.walk, self.ann)
        self.assertEqual(self.standing(self.walk, self.bob)["status"], "offered")
        self.assertEqual(self.ok("POST", f"/trips/{self.walk}/accept", who=self.bob)["status"], "going")

    def test_accepting_an_offered_place_after_closing(self):
        walk = self.trip(places=2)
        self.join(walk, self.ann, guest="Gus")
        self.join(walk, self.bob)
        self.join(walk, self.cat)
        self.set_time("2027-04-30T21:00:00Z")
        self.leave(walk, self.ann)
        self.assertEqual(self.standing(walk, self.bob)["status"], "offered")
        self.assertEqual(self.ok("POST", f"/trips/{walk}/accept", who=self.bob)["status"], "going")
        self.assertEqual(self.ok("POST", f"/trips/{walk}/accept", who=self.cat)["status"], "going")

    def test_guest_cannot_be_added_after_closing(self):
        walk = self.trip(places=4)
        self.join(walk, self.ann)
        self.set_time("2027-04-30T21:00:00Z")
        self.refused(409, "POST", f"/trips/{walk}/signup", {"guest_name": "Gus"}, who=self.ann)

    def test_default_keeps_signups_open_until_the_start(self):
        (self.data / "config.json").unlink()
        self.open()
        self.set_time("2027-05-01T07:59:00Z")
        self.assertEqual(self.join(self.walk, self.ann)["status"], "going")

    def test_bad_values_stop_the_server(self):
        for bad in ["soon", -1, True, None, [1]]:
            with self.subTest(bad=bad):
                (self.data / "config.json").write_text('{"signup_closes_hours": %s}' % __import__("json").dumps(bad))
                with self.assertRaises(StartupProblem) as caught:
                    self.open()
                self.assertNotIn("\n", str(caught.exception))
