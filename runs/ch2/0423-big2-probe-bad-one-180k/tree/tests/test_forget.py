"""Forget somebody who has left."""

import json
import unittest

from support import AFTER, NOW, START, ClubTest

QS = [{"text": "Car?", "choices": ["Yes", "No"], "required": False}]
SECRETS = ["Zelda", "Quimby", "zelda", "Zed", "0799123", "Gwendolyn", "peanuts", "Ring Mum", "0788999"]


class ForgetTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Lee")
        self.zel = self.member("Zelda Quimby", phone="0799123")
        self.ok("PATCH", f"/members/{self.zel}", {"known_as": "Zed"})
        self.ok("PUT", f"/members/{self.zel}/emergency", {"name": "Ring Mum", "phone": "0788999"})
        self.ok("PUT", "/diet", {"diet": "vegan", "allergies": ["peanuts"]}, who=self.zel)
        self.ok("PATCH", f"/members/{self.zel}", {"email": "zelda.q@example.org"})
        self._emails[self.zel] = "zelda.q@example.org"
        self.walk = self.ok("POST", "/trips", {"title": "Peak walk", "starts_at": START, "places": 10,
                                               "questions": QS})["id"]
        self.join(self.walk, self.ann)
        self.join(self.walk, self.zel, guest="Gwendolyn Fry")
        self.ok("PUT", f"/trips/{self.walk}/answers", {"answers": {"1": "Yes"}}, who=self.zel)
        self.ok("POST", f"/trips/{self.walk}/messages", {"text": "Bring gaiters"})
        self.ok("POST", f"/trips/{self.walk}/costs", {"description": "Hut", "amount": "30", "paid_by": self.ann})
        self.set_time(AFTER)
        self.ok("PUT", f"/trips/{self.walk}/feedback", {"stars": 4, "comment": "Zelda was here"}, who=self.zel)

    def settle_and_pay(self):
        self.ok("POST", f"/trips/{self.walk}/settle", {})
        for line in self.ok("GET", f"/trips/{self.walk}/settlement")["payments"]:
            if line["from"] == self.zel:
                self.ok("POST", f"/trips/{self.walk}/settlement/paid", {"to": line["to"]}, who=self.zel)

    def forget(self, who=1, member=None):
        return self.call("POST", f"/members/{member or self.zel}/forget", {}, who=who)

    def everything(self):
        return json.dumps(self.ok("GET", "/export"))

    def test_refusals(self):
        self.refused(403, "POST", f"/members/{self.zel}/forget", {}, who=self.ann)
        self.refused(404, "POST", "/members/99/forget", {})
        self.refused(409, "POST", f"/members/{self.zel}/forget", {})
        self.refused(409, "POST", f"/members/{self.ann}/forget", {})

    def test_open_accounts_refuse(self):
        self.ok("DELETE", f"/members/{self.zel}")
        self.refused(409, "POST", f"/members/{self.zel}/forget", {})   # a cost she shares, not settled
        self.assertIn("Zelda", self.everything())
        self.ok("POST", f"/trips/{self.walk}/settle", {})
        self.refused(409, "POST", f"/members/{self.zel}/forget", {})   # a payment not marked paid
        self.assertIn("Zelda", self.everything())

    def test_deposit_unsettled_refuses(self):
        other = self.trip(starts_at="2027-06-01T08:00:00Z", title="Later")
        self.join(other, self.zel)
        self.ok("POST", f"/trips/{other}/deposits", {"member_id": self.zel, "held_by": self.ann, "amount": "5"})
        self.settle_and_pay()
        self.set_time("2027-06-02T08:00:00Z")
        self.ok("DELETE", f"/members/{self.zel}")
        self.refused(409, "POST", f"/members/{self.zel}/forget", {})
        self.ok("DELETE", f"/trips/{other}/deposits/{self.zel}")
        self.assertEqual(self.forget()[0], 200)

    def test_forgets(self):
        self.settle_and_pay()
        before = self.ok("GET", f"/trips/{self.walk}/settlement")
        self.ok("DELETE", f"/members/{self.zel}")
        self.assertEqual(self.forget(), (200, {}))
        text = self.everything()
        for secret in SECRETS:
            self.assertNotIn(secret, text, secret)
        after = self.ok("GET", f"/trips/{self.walk}/settlement")
        self.assertEqual(after["total_pence"], before["total_pence"])
        self.assertEqual([(s["member_id"], s["owes_pence"], s["paid_pence"]) for s in after["shares"]],
                         [(s["member_id"], s["owes_pence"], s["paid_pence"]) for s in before["shares"]])
        self.assertIn("Former member", {s["name"] for s in after["shares"]})
        view = json.dumps(self.ok("GET", f"/trips/{self.walk}", who=self.ann))
        self.assertIn("Former member", view)
        self.assertNotIn("Zelda", view)
        self.assertIn("Bring gaiters", self.everything())

    def test_stays(self):
        self.settle_and_pay()
        self.ok("DELETE", f"/members/{self.zel}")
        self.forget()
        trip = self.ok("GET", f"/trips/{self.walk}")
        self.assertEqual(len(trip["going"]), 2)
        self.assertEqual(sum(1 for item in trip["going"] if item.get("guest_name") == "Guest"), 1)
        record = self.ok("GET", "/export")
        walk = next(t for t in record["trips"] if t["id"] == self.walk)
        self.assertEqual(walk["feedback"][0]["stars"], 4)
        self.assertEqual(walk["feedback"][0]["comment"], "")
        self.assertNotIn(str(self.zel), walk["answers"])

    def test_log_and_twice(self):
        self.settle_and_pay()
        self.ok("DELETE", f"/members/{self.zel}")
        self.forget()
        log = self.ok("GET", "/log")["log"]
        self.assertEqual(log[-1]["action"], "forgot a member")
        self.assertEqual(log[-1]["member"], "former member")
        self.assertTrue(all(entry["member"] != "zelda@example.org" for entry in log))
        self.assertEqual(self.forget(), (200, {}))
        self.assertEqual(len(self.ok("GET", "/log")["log"]), len(log))

    def test_rejoining_is_somebody_new(self):
        self.settle_and_pay()
        self.ok("DELETE", f"/members/{self.zel}")
        self.forget()
        new = self.ok("POST", "/members", {"email": "zelda.q@example.org", "name": "Zelda Quimby", "phone": "1",
                                           "organiser": False})["id"]
        self.assertNotEqual(new, self.zel)
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}", who="zelda.q@example.org")["me"]["status"], "none")

    def test_merged_double_can_be_forgotten(self):
        other = self.member("Work Quimby")
        self.settle_and_pay()
        self.ok("POST", f"/members/{other}/merge", {"into": self.ann})
        self.assertEqual(self.forget(member=other)[0], 200)

    def test_export_loads(self):
        self.settle_and_pay()
        self.ok("DELETE", f"/members/{self.zel}")
        self.forget()
        data = self.ok("GET", "/export")
        data.pop("exported_at")
        source = self.data / "export.json"
        source.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(source))
        view = json.dumps(self.ok("GET", f"/trips/{self.walk}", who=self.ann))
        self.assertIn("Former member", view)
        for secret in SECRETS:
            self.assertNotIn(secret, self.everything())

    def test_organiser_address_refused(self):
        self.ok("DELETE", f"/members/{self.zel}")
        self.ok("POST", f"/trips/{self.walk}/settle", {})
        # the one named in ORGANISER_EMAIL cannot be forgotten, nor can an address they once had
        self.open(ORGANISER_EMAIL="zelda@example.org")
        self.refused(409, "POST", f"/members/{self.zel}/forget", {})


if __name__ == "__main__":
    unittest.main()
