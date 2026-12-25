import json
from support import ClubTest, HOME
from club.settings import StartupProblem
from club.startup import open_club


class NoBedAlert(ClubTest):
    config = {"no_bed_alert": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.ok("PUT", f"/trips/{self.walk}/rooms", {"rooms": [{"name": "Oak", "beds": 2}]})

    def test_told_once_per_person(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.assertEqual(self.mails("no_bed"), [])
        self.join(self.walk, self.cat)
        mails = self.mails("no_bed")
        self.assertEqual([m["to"] for m in mails], [BOSS_ADDR])
        self.assertIn("Cat Fox", mails[0]["body"])
        self.assertIn("Peak walk", mails[0]["subject"] + mails[0]["body"])
        self.join(self.walk, self.cat)
        self.ok("PATCH", f"/trips/{self.walk}", {"title": "Peak walk 2"})
        self.assertEqual(len(self.mails("no_bed")), 1)

    def test_again_after_gaining_and_losing_a_bed(self):
        for m in (self.ann, self.bob, self.cat):
            self.join(self.walk, m)
        self.leave(self.walk, self.ann)       # Cat gets the bed
        self.ok("POST", f"/trips/{self.walk}/cabins/together", {"member_ids": [self.bob, self.cat]})
        self.ok("PUT", f"/trips/{self.walk}/rooms", {"rooms": [{"name": "Oak", "beds": 1}]})
        self.assertEqual(len(self.mails("no_bed")), 2)

    def test_no_rooms_no_mail(self):
        t = self.trip(places=1)
        self.join(t, self.ann)
        self.assertEqual(self.mails("no_bed"), [])

    def test_cancelled_trip(self):
        self.ok("POST", f"/trips/{self.walk}/cancel", {})
        self.join_after = None
        self.assertEqual(self.mails("no_bed"), [])


class NoBedOff(ClubTest):
    def test_default_off(self):
        a, b = self.members("Ann Lee", "Bob Ray")
        t = self.trip()
        self.ok("PUT", f"/trips/{t}/rooms", {"rooms": [{"name": "Oak", "beds": 1}]})
        self.join(t, a)
        self.join(t, b)
        self.assertEqual(self.mails("no_bed"), [])

    def test_bad_values(self):
        for bad in ("yes", 1, None):
            (self.data / "config.json").write_text(json.dumps({"no_bed_alert": bad}))
            with self.assertRaises(StartupProblem):
                open_club({"DATA_DIR": str(self.data)}, HOME)


BOSS_ADDR = "boss@example.org"
