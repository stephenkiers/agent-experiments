"""Change 4: close sign-ups before the start."""

from club.settings import StartupProblem
from support import LATE, START, ClubTest


class SignupClosesTest(ClubTest):
    config = {"signup_closes_hours": 24}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")

    def test_open_until_the_closing_time(self):
        walk = self.trip()
        self.at("2027-04-30T07:59:00Z")
        self.join(walk, self.ann)
        self.at("2027-04-30T08:00:00Z")
        self.join(walk, self.bob)

    def test_refused_after_it(self):
        walk = self.trip()
        self.at("2027-04-30T08:01:00Z")
        message = self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=self.ann)
        self.assertTrue(message)
        self.assertEqual(self.standing(walk, self.ann)["status"], "none")

    def test_refused_for_the_waiting_list_too(self):
        walk = self.trip(places=1)
        self.join(walk, self.ann)
        self.at("2027-04-30T09:00:00Z")
        self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=self.bob)

    def test_signing_up_again_without_change_is_still_fine(self):
        walk = self.trip()
        self.join(walk, self.ann)
        self.at("2027-04-30T09:00:00Z")
        self.assertEqual(self.join(walk, self.ann)["status"], "going")

    def test_dropping_out_and_accepting_a_place_still_work(self):
        walk = self.trip(places=1)
        self.join(walk, self.ann)
        self.join(walk, self.bob)
        self.at(LATE)                       # inside the late window: a free place is offered, not given
        self.leave(walk, self.ann)
        self.assertEqual(self.standing(walk, self.bob)["status"], "offered")
        self.ok("POST", f"/trips/{walk}/accept", who=self.bob)
        self.assertEqual(self.standing(walk, self.bob)["status"], "going")
        self.leave(walk, self.bob)

    def test_off_by_default(self):
        self.config = {}
        self.setUp()
        walk = self.trip()
        self.at("2027-05-01T07:59:00Z")
        self.join(walk, self.ann)

    def test_bad_settings_stop_the_start(self):
        for bad in ["24", -1, True, None, [1]]:
            with self.subTest(bad=bad):
                (self.data / "config.json").write_text('{"signup_closes_hours": %s}' % __import__("json").dumps(bad))
                with self.assertRaises(StartupProblem) as caught:
                    self.open()
                self.assertNotIn("\n", str(caught.exception))
        (self.data / "config.json").write_text('{"signup_closes_hours": 1.5}')
        self.open()
