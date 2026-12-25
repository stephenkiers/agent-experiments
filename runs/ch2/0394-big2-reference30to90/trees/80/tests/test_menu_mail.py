"""The menu by mail: POST and GET /trips/{id}/menu."""

import unittest

from support import AFTER, ClubTest


class MenuTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        self.url = f"/trips/{self.walk}/meals"
        self.menu = f"/trips/{self.walk}/menu"

    def add(self, **body):
        return self.ok("POST", self.url, {"kind": "dinner", **body})["id"]

    def lines(self, mail):
        return mail["body"].splitlines()


class SendTest(MenuTest):
    def test_the_menu_goes_to_those_going(self):
        self.join(self.walk, self.cat)
        self.ok("POST", f"/trips/{self.walk}/dropout", {}, who=self.cat)
        chilli = self.add(name="Chilli", date="2027-05-01")
        self.add(name="Soup", kind="lunch")
        self.ok("PATCH", f"{self.url}/{chilli}", {"cook": self.ann})
        self.ok("PUT", "/diet", {"allergies": ["soy", "Nuts"]}, who=self.ann)
        self.ok("PUT", "/diet", {"allergies": ["egg"]}, who=self.bob)
        self.assertEqual(self.ok("POST", self.menu, {"text": "  Enjoy  "}), {"sent": 2})
        self.assertEqual(self.mailed("menu"), ["ann", "bob"])
        ann, bob = self.mails("menu")
        self.assertIn("Peak walk", ann["subject"])
        self.assertEqual(self.lines(ann), ["Enjoy", "Saturday 1 May 2027: Chilli (dinner), cook Ann Lee",
                                           "Soup (lunch), no cook yet", "Allergies: egg, nuts, soy"])
        self.assertIn("cook Ann L.", bob["body"])

    def test_not_for_you_and_no_text(self):
        self.add(name="Soup", kind="lunch")
        meal = self.add(name="Cake", kind="snack")
        self.ok("POST", f"{self.url}/{meal}/attendance", {"eating": False}, who=self.ann)
        self.ok("POST", self.menu)
        ann, bob = self.mails("menu")
        self.assertEqual(self.lines(ann), ["Soup (lunch), no cook yet", "Cake (snack), no cook yet - not for you",
                                           "Allergies: none"])
        self.assertNotIn("not for you", bob["body"])

    def test_leader_may_send_and_members_may_not(self):
        self.add(name="Soup")
        self.refused(403, "POST", self.menu, who=self.ann)
        self.ok("PUT", f"/trips/{self.walk}/leader", {"member_id": self.ann})
        self.assertEqual(self.ok("POST", self.menu, who=self.ann), {"sent": 2})
        self.assertEqual(self.mailed("menu"), ["ann", "bob"])
        self.refused(403, "POST", self.menu, who=self.bob)

    def test_refusals(self):
        self.refused(409, "POST", self.menu)
        self.add(name="Soup")
        for text in ("", "   ", "x" * 501, 5, None, ["a"]):
            self.refused(400, "POST", self.menu, {"text": text})
        self.ok("POST", self.menu, {"text": "x" * 500})
        self.refused(404, "POST", "/trips/99/menu")
        self.assertEqual(len(self.mails("menu")), 2)
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.refused(409, "POST", self.menu)

    def test_can_be_sent_again_and_after_the_start(self):
        self.add(name="Soup")
        self.ok("POST", self.menu)
        self.set_time(AFTER)
        self.ok("POST", self.menu)
        self.assertEqual(len(self.mails("menu")), 4)

    def test_later_joiners_are_not_sent_it_and_answers_stay(self):
        self.add(name="Soup")
        self.ok("POST", self.menu)
        self.join(self.walk, self.cat)
        self.assertEqual(self.mailed("menu"), ["ann", "bob"])

    def test_contact_details_are_removed(self):
        self.add(name="Soup, ring 0700123456 or bob@example.org")
        self.ok("POST", self.menu, {"text": "mail bob@example.org"})
        ann = self.mails("menu")[0]
        self.assertNotIn("bob@example.org", ann["body"])


class AnswerByTest(MenuTest):
    config = {"meal_answers_close_day_before": True}

    def test_answer_by_line_while_open(self):
        self.add(name="Chilli", date="2027-05-01")
        self.add(name="Cake", kind="snack")
        self.ok("POST", self.menu)
        self.assertEqual(self.lines(self.mails("menu")[0])[:3], [
            "Saturday 1 May 2027: Chilli (dinner), no cook yet",
            "Answer by Saturday 1 May 2027 at 00:00", "Cake (snack), no cook yet"])
        self.set_time("2027-04-30T23:00:00Z")
        self.ok("POST", self.menu)
        self.assertNotIn("Answer by", self.mails("menu")[-1]["body"])


class ShowTest(MenuTest):
    def test_get_matches_the_mail_without_text(self):
        self.add(name="Soup")
        self.ok("POST", self.menu, {"text": "Hi"})
        got = self.ok("GET", self.menu, who=self.ann)["text"]
        self.assertEqual(got, self.mails("menu")[0]["body"].replace("Hi\n", "", 1))
        self.ok("GET", self.menu)
        self.refused(403, "GET", self.menu, who=self.cat)
        self.refused(404, "GET", "/trips/99/menu")

    def test_get_with_no_meals(self):
        self.refused(409, "GET", self.menu)


if __name__ == "__main__":
    unittest.main()
