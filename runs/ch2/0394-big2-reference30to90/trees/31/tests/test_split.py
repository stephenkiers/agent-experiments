"""A cost shared unevenly, by percent."""

import json
import unittest

from support import AFTER, ClubTest


def parts(*pairs):
    return [{"member_id": member, "percent": percent} for member, percent in pairs]


class SplitTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        self.join(self.walk, self.cat)
        self.url = f"/trips/{self.walk}"

    def cost(self, pence, split, who=None):
        body = {"description": "Taxi", "amount": pence / 100, "split": split}
        return self.ok("POST", f"{self.url}/costs", body, who=who or self.ann)["id"]

    def owes(self):
        shares = self.ok("GET", f"{self.url}/settlement")["shares"]
        return {s["member_id"]: s["owes_pence"] for s in shares}

    def listed(self):
        return self.ok("GET", f"{self.url}/costs")["costs"][0]["split"]

    def test_only_those_listed_pay_and_guests_take_no_part(self):
        split = parts((self.bob, 70), (self.cat, 30))
        self.cost(1000, split)
        self.assertEqual(self.owes(), {self.ann: 0, self.bob: 700, self.cat: 300})
        self.assertEqual(self.listed(), split)

    def test_left_over_pennies_go_to_the_first_listed(self):
        self.cost(101, parts((self.cat, 33), (self.bob, 33), (self.ann, 34)))
        self.assertEqual(self.owes(), {self.cat: 34, self.bob: 33, self.ann: 34})

    def test_change_and_clear(self):
        cost = self.cost(1000, None)
        url = f"{self.url}/costs/{cost}"
        self.assertIsNone(self.listed())
        self.ok("PATCH", url, {"split": parts((self.cat, 100))}, who=self.ann)
        self.ok("PATCH", url, {"description": "Cab"}, who=self.ann)
        self.assertEqual(self.owes()[self.cat], 1000)
        self.ok("PATCH", url, {"split": None}, who=self.ann)
        self.assertIsNone(self.listed())
        self.assertEqual(self.owes(), {self.ann: 250, self.bob: 500, self.cat: 250})

    def test_bad_splits_are_refused_and_change_nothing(self):
        cost = self.cost(1000, parts((self.bob, 100)))
        before = self.ok("GET", f"{self.url}/costs")
        a, b = self.ann, self.bob
        for bad in [[], {}, "x", 0, [a], [{"member_id": a}], parts((a, 99)), parts((a, 50), (b, 51)),
                    parts((a, 0), (b, 100)), parts((a, 101)), parts((a, 50.0), (b, 50)),
                    parts((a, True), (b, 99)), parts((str(a), 100)), parts((a, 50), (a, 50)),
                    parts((self.dan, 100)), parts((999, 100))]:
            with self.subTest(bad=bad):
                body = {"description": "x", "amount": 1, "split": bad}
                self.assertTrue(self.refused(400, "POST", f"{self.url}/costs", body))
                self.refused(400, "PATCH", f"{self.url}/costs/{cost}", {"amount": 2, "split": bad})
        self.assertEqual(self.ok("GET", f"{self.url}/costs"), before)

    def test_someone_listed_who_drops_out_still_owes_and_can_see_it(self):
        self.cost(1000, parts((self.cat, 100)))
        self.leave(self.walk, self.cat)
        mine = self.ok("GET", f"{self.url}/settlement", who=self.cat)
        self.assertEqual(mine["shares"][0]["owes_pence"], 1000)

    def test_mails_on_settling(self):
        self.cost(1000, parts((self.bob, 70), (self.cat, 30)))
        self.set_time(AFTER)
        self.ok("POST", f"{self.url}/settle")
        self.assertEqual(sorted(m["subject"] for m in self.mails("owe")),
                         ["You owe £3.00 for Peak walk", "You owe £7.00 for Peak walk"])

    def test_export_carries_it_and_old_exports_still_load(self):
        split = parts((self.bob, 70), (self.cat, 30))
        self.cost(1000, split)
        export = self.ok("GET", "/export")
        cost = export["ledgers"][str(self.walk)]["costs"][0]
        self.assertEqual(cost["split"], split)
        for name, expected in [("new", split), ("old", None)]:
            if name == "old":
                del cost["split"]
            path = self.data / f"{name}.json"
            path.write_text(json.dumps(export))
            (self.data / "state.json").unlink()
            self.open(IMPORT_FILE=str(path))
            self.assertEqual(self.listed(), expected)
        self.assertEqual(self.owes(), {self.ann: 250, self.bob: 500, self.cat: 250})


if __name__ == "__main__":
    unittest.main()
