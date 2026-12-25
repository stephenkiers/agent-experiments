"""The menu by mail."""

import unittest

from support import AFTER, ClubTest


def food(item):
    return {"item": item, "per_person": 100, "unit": "g", "allergens": []}


class MenuTest(ClubTest):
    config = {"meal_answers_close_day_before": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.walk = self.trip(places=5)
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        self.join(self.walk, self.dan)
        self.leave(self.walk, self.dan)
        self.join(self.walk, self.cat)

    def meal(self, name, kind="dinner", date=None):
        body = {"name": name, "kind": kind, "ingredients": [food("Rice")]}
        if date:
            body["date"] = date
        return self.ok("POST", f"{self.url}/meals", body)["id"]

    def lines(self, who):
        return self.ok("GET", self.url + "/menu", who=who)["text"].split("\n")

    def test_who_and_checks(self):
        self.refused(409, "POST", self.url + "/menu", {})   # no meals
        self.refused(409, "GET", self.url + "/menu")
        self.meal("Soup", "lunch")
        self.refused(403, "POST", self.url + "/menu", {}, who=self.ann)
        self.refused(404, "POST", "/trips/99/menu", {})
        self.refused(404, "GET", "/trips/99/menu")
        self.refused(403, "GET", self.url + "/menu", who=self.dan)
        for bad in ("", "   ", "x" * 501, 5, None, ["a"]):
            self.refused(400, "POST", self.url + "/menu", {"text": bad})
        self.assertEqual(self.mails("menu"), [])
        self.ok("POST", self.url + "/menu", {"text": "x" * 500})
        self.ok("POST", self.url + "/cancel", {})
        self.refused(409, "POST", self.url + "/menu", {})

    def test_leader_may_send(self):
        self.meal("Soup", "lunch")
        self.ok("PUT", self.url + "/leader", {"member_id": self.ann})
        self.assertEqual(self.ok("POST", self.url + "/menu", {}, who=self.ann), {"sent": 3})

    def test_the_mail(self):
        first = self.meal("Chilli", "dinner", "2027-05-01")
        self.meal("Soup", "lunch")
        self.ok("POST", f"{self.url}/meals/{first}/volunteer", {"role": "cook"}, who=self.ann)
        self.ok("PUT", "/diet", {"allergies": ["nuts"]}, who=self.bob)
        self.ok("POST", self.url + "/signup", {"guest_name": "Gus", "guest_allergies": ["Egg"]}, who=self.bob)
        self.assertEqual(self.ok("POST", self.url + "/menu", {"text": " Enjoy "}), {"sent": 3})
        self.assertEqual(sorted(self.mailed("menu")), ["ann", "bob", "cat"])
        mail = next(m for m in self.mails("menu") if m["to"] == "cat@example.org")
        self.assertIn("Peak walk", mail["subject"])
        body = mail["body"]
        self.assertLess(body.index("Enjoy"), body.index("Saturday 1 May 2027: Chilli (dinner), cook Ann L."))
        self.assertLess(body.index("Chilli"), body.index("Soup (lunch), no cook yet"))
        self.assertLess(body.index("Soup"), body.index("Allergies: egg, nuts"))
        self.assertNotIn("bob@example.org", body)

    def test_not_for_you_and_answer_by(self):
        first = self.meal("Chilli", "dinner", "2027-05-01")
        self.ok("POST", f"{self.url}/meals/{first}/attendance", {"eating": False}, who=self.cat)
        self.ok("POST", self.url + "/menu", {})
        cat = next(m for m in self.mails("menu") if m["to"] == "cat@example.org")["body"]
        ann = next(m for m in self.mails("menu") if m["to"] == "ann@example.org")["body"]
        self.assertIn("Chilli (dinner), no cook yet - not for you\nAnswer by Saturday 1 May 2027 at 00:00", cat)
        self.assertNotIn("not for you", ann)
        self.assertIn("Allergies: none", ann)

    def test_no_answer_by_without_the_setting_or_when_passed(self):
        self.meal("Chilli", "dinner", "2027-05-01")
        self.set_time("2027-05-01T10:00:00Z")
        self.assertNotIn("Answer by", "\n".join(self.lines(self.cat)))
        (self.data / "config.json").write_text("{}")
        self.open()
        self.set_time("2027-04-01T12:00:00Z")
        self.assertNotIn("Answer by", "\n".join(self.lines(self.cat)))

    def test_get_matches_without_text(self):
        self.meal("Soup", "lunch")
        self.ok("POST", self.url + "/menu", {"text": "Hi all"})
        mail = next(m for m in self.mails("menu") if m["to"] == "cat@example.org")["body"]
        text = self.ok("GET", self.url + "/menu", who=self.cat)["text"]
        self.assertEqual(text, mail.replace("Hi all\n\n", ""))
        self.assertIn("Soup (lunch), no cook yet", text)

    def test_often_after_start_and_no_changes(self):
        self.meal("Soup", "lunch")
        self.ok("POST", self.url + "/menu", {})
        self.set_time(AFTER)
        self.assertEqual(self.ok("POST", self.url + "/menu", {}), {"sent": 3})
        self.assertEqual(len(self.mails("menu")), 6)
        self.assertTrue(self.ok("GET", self.url + "/meals", who=self.cat)["meals"][0]["eating"])

    def test_later_joiners_not_sent_and_log(self):
        self.meal("Soup", "lunch")
        self.ok("POST", self.url + "/menu", {})
        self.join(self.walk, self.dan)
        self.assertNotIn("dan", self.mailed("menu"))
        log = self.ok("GET", "/log")["log"]
        self.assertEqual([e["action"] for e in log if e["action"] == "sent the menu"], ["sent the menu"])


if __name__ == "__main__":
    unittest.main()
