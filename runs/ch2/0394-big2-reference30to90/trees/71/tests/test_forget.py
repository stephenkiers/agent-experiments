"""Forgetting somebody who has left: `POST /members/{id}/forget`."""

import json
import tempfile
import unittest
from pathlib import Path

from support import AFTER, BOSS, ClubTest, NOW

SECRETS = ["Annabel", "Quillfeather", "Bella", "annabel@example.org", "07123456789", "Zebedee", "0999 111 222",
           "Pollen", "Gustavo", "Loved-it-lots", "Crampons-answer", "annabel.old@example.org", "Europe/Paris"]


def broken(message):
    raise OSError("post is down")


class ForgetTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Annabel Quillfeather", phone="07123456789")
        self.bob, self.cy = self.members("Bob Ray", "Cy Poe")
        self.ok("PATCH", f"/members/{self.ann}", {"known_as": "Bella", "timezone": "Europe/Paris"})
        self.ok("PATCH", f"/members/{self.ann}", {"email": "annabel.old@example.org"})
        self.ok("PATCH", f"/members/{self.ann}", {"email": "annabel@example.org"})
        self.ok("PUT", f"/members/{self.ann}/emergency", {"name": "Zebedee", "phone": "0999 111 222"})
        self.ok("PUT", "/diet", {"diet": "vegan", "allergies": ["Pollen"], "notes": "none"}, who=self.ann)
        self.office.post.deliver = broken
        self.walk = self.trip()
        self.ok("PATCH", f"/trips/{self.walk}", {"questions": [{"text": "Crampons?"}]})
        self.ok("POST", f"/trips/{self.walk}/signup", {"guest_name": "Gustavo", "guest_diet": "vegan",
                                                       "guest_allergies": ["nuts"]}, who=self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cy)
        self.ok("PUT", f"/trips/{self.walk}/leader", {"member_id": self.ann})
        self.ok("PUT", f"/trips/{self.walk}/answers", {"answers": {"1": "Crampons-answer"}}, who=self.ann)
        self.ok("POST", f"/trips/{self.walk}/messages", {"to": "going", "text": "Meet at the gate"}, who=self.ann)
        self.ok("POST", f"/trips/{self.walk}/costs", {"description": "Hut", "amount": 30, "paid_by": self.bob})

    def finish_trip(self, pay=True):
        """The trip is over, its accounts settled, and (when `pay`) everything marked paid."""
        self.at(AFTER)
        self.ok("PUT", f"/trips/{self.walk}/feedback", {"stars": 4, "comment": "Loved-it-lots"}, who=self.ann)
        self.ok("POST", f"/trips/{self.walk}/settle", {})
        if pay:
            for p in self.ok("GET", f"/trips/{self.walk}/settlement")["payments"]:
                self.ok("POST", f"/trips/{self.walk}/settlement/paid", {"from": p["from"], "to": p["to"]})

    def leave(self):
        self.ok("DELETE", f"/members/{self.ann}")

    def forget(self, who=1, member=None):
        return self.call("POST", f"/members/{member or self.ann}/forget", None, who=who)

    def export_text(self):
        return json.dumps(self.ok("GET", "/export"))

    def figures(self):
        settlement = self.ok("GET", f"/trips/{self.walk}/settlement")
        return [{k: v for k, v in item.items() if "name" not in k} for item in settlement["shares"]], \
            [{k: v for k, v in item.items() if "name" not in k} for item in settlement["payments"]], \
            settlement["total_pence"]

    # ----- who and when ----------------------------------------------------------------------------

    def test_who_may_and_for_whom(self):
        self.finish_trip()
        self.leave()
        self.assertEqual(self.forget(who=self.bob)[0], 403)
        self.assertEqual(self.forget(who=None)[0], 401)
        self.assertIn("Annabel", self.export_text())
        self.refused(404, "POST", "/members/99/forget")
        self.refused(409, "POST", f"/members/{self.bob}/forget")
        self.assertEqual(self.forget()[0], 200)

    def test_refused_while_a_payment_is_not_paid(self):
        self.finish_trip(pay=False)
        self.leave()
        self.assertTrue(self.refused(409, "POST", f"/members/{self.ann}/forget"))
        self.assertIn("Annabel", self.export_text())
        payments = self.ok("GET", f"/trips/{self.walk}/settlement")["payments"]
        for p in payments:
            self.ok("POST", f"/trips/{self.walk}/settlement/paid", {"from": p["from"], "to": p["to"]})
        self.assertEqual(self.forget()[0], 200)

    def test_refused_while_accounts_are_not_settled(self):
        self.at(AFTER)
        self.leave()
        self.assertTrue(self.refused(409, "POST", f"/members/{self.ann}/forget"))  # shares the hut
        self.assertIn("Annabel", self.export_text())
        self.ok("POST", f"/trips/{self.walk}/settle", {})
        for p in self.ok("GET", f"/trips/{self.walk}/settlement")["payments"]:
            self.ok("POST", f"/trips/{self.walk}/settlement/paid", {"from": p["from"], "to": p["to"]})
        self.assertEqual(self.forget()[0], 200)

    def test_refused_for_a_deposit_paid_or_held(self):
        other = self.trip(title="Other")
        self.ok("PATCH", f"/trips/{other}", {"deposit": "10.00"})
        self.join(other, self.cy)
        self.ok("POST", f"/trips/{other}/deposits", {"member_id": self.cy, "held_by": self.ann})
        self.finish_trip()
        self.leave()
        self.assertTrue(self.refused(409, "POST", f"/members/{self.ann}/forget"))  # holds one
        self.ok("DELETE", f"/trips/{other}/deposits/{self.cy}")
        self.assertEqual(self.forget()[0], 200)

    def test_refused_for_the_organisers_address(self):
        self.finish_trip()
        self.leave()
        self.open(ORGANISER_EMAIL="annabel@example.org")
        self.assertTrue(self.refused(409, "POST", f"/members/{self.ann}/forget"))
        self.open(ORGANISER_EMAIL="Annabel.Old@example.org")  # an address she had before
        self.assertTrue(self.refused(409, "POST", f"/members/{self.ann}/forget"))
        self.assertIn("Annabel", self.export_text())

    # ----- what goes and what stays ------------------------------------------------------------------

    def test_what_goes_for_good(self):
        self.finish_trip()
        self.leave()
        before = self.figures()
        self.assertIn("annabel@example.org", [f["message"]["to"] for f in self.ok("GET", "/mail/failures")["failures"]])
        self.assertEqual(self.forget()[0], 200)
        text = self.export_text()
        for secret in SECRETS:
            self.assertNotIn(secret, text)
        self.assertTrue(self.ok("GET", "/mail/failures")["failures"])  # others' mail is kept
        self.assertNotIn("annabel", json.dumps(self.ok("GET", "/mail/failures")))
        self.assertIn("Guest", text)
        log = self.ok("GET", "/log")["log"]
        self.assertEqual((log[-1]["action"], log[-1]["member"], log[-1]["by"]),
                         ("forgot a member", "former member", BOSS))
        self.assertTrue(all("annabel" not in str(v) for entry in log for v in entry.values()))
        self.assertIn("former member", [e["member"] for e in log[:-1]])
        self.assertEqual(self.figures(), before)

    def test_what_stays(self):
        self.finish_trip()
        self.leave()
        self.forget()
        sheet = self.ok("GET", f"/trips/{self.walk}/messages")["messages"]
        self.assertEqual([(m["text"], m["from_name"]) for m in sheet], [("Meet at the gate", "Former member")])
        feedback = self.ok("GET", f"/trips/{self.walk}/feedback")
        self.assertIn("Former member", json.dumps(feedback))
        export = self.ok("GET", "/export")
        trip = next(t for t in export["trips"] if t["id"] == self.walk)
        self.assertEqual([(f["member_id"], f["stars"], f["comment"]) for f in trip["feedback"]], [(self.ann, 4, "")])
        booking = next(b for b in trip["going"] if b["member_id"] == self.ann)
        self.assertEqual((booking["guest_name"], booking["guest_diet"], booking["guest_allergies"]),
                         ("Guest", "none", []))
        self.assertNotIn("answers", booking)
        self.assertEqual([c["amount_pence"] for c in export["ledgers"][str(self.walk)]["costs"]], [3000])
        self.assertTrue(next(m for m in export["members"] if m["id"] == self.ann)["forgotten"])

    def test_the_name_reads_former_member_to_everyone(self):
        self.finish_trip()
        self.leave()
        self.forget()
        for who in (1, self.bob):
            settlement = self.ok("GET", f"/trips/{self.walk}/settlement", who=who)
            shown = {s["name"] for s in settlement["shares"]} | {p["from_name"] for p in settlement["payments"]} \
                | {p["to_name"] for p in settlement["payments"]}
            self.assertNotIn("Annabel", json.dumps(settlement))
            if who == 1:
                self.assertIn("Former member", shown)
            messages = self.ok("GET", f"/trips/{self.walk}/messages", who=who)["messages"]
            self.assertEqual(messages[0]["from_name"], "Former member")

    def test_still_not_a_member_and_forgetting_twice_changes_nothing(self):
        self.finish_trip()
        self.leave()
        members = self.ok("GET", "/stats")["members"]
        self.forget()
        saved = self.export_text()
        log = self.ok("GET", "/log")["log"]
        self.assertEqual(self.forget()[0], 200)
        self.assertEqual(self.ok("GET", "/log")["log"], log)
        self.assertEqual(self.ok("GET", "/stats")["members"], members)
        self.assertEqual(self.call("GET", "/me", who="annabel@example.org")[0], 401)
        self.assertEqual(self.export_text().replace(json.loads(saved)["exported_at"], ""),
                         saved.replace(json.loads(saved)["exported_at"], ""))

    def test_joining_again_is_somebody_new(self):
        self.finish_trip()
        self.leave()
        self.forget()
        again = self.ok("POST", "/members", {"email": "annabel@example.org", "name": "Anna B", "organiser": False})["id"]
        self.assertNotEqual(again, self.ann)
        self.assertEqual(self.ok("GET", f"/members/{again}/history")["count"], 0)
        self.assertEqual(self.ok("GET", "/stats")["members"], 4)
        self.assertEqual(self.forget()[0], 200)
        self.assertEqual(self.ok("GET", f"/members/{again}/history")["count"], 0)

    def test_export_loads_again_and_still_shows_former_member(self):
        self.finish_trip()
        self.leave()
        self.forget()
        exported = self.ok("GET", "/export")
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "export.json"
        path.write_text(json.dumps(exported))
        fresh = tempfile.TemporaryDirectory()
        self.addCleanup(fresh.cleanup)
        self.data = Path(fresh.name)
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        settlement = self.ok("GET", f"/trips/{self.walk}/settlement")
        self.assertIn("Former member", [s["name"] for s in settlement["shares"]])
        self.assertNotIn("Annabel", json.dumps(self.ok("GET", "/export")))
        self.assertEqual(self.forget()[0], 200)

    def test_a_guest_brought_to_a_cancelled_trip_goes_too(self):
        other = self.trip(title="Other")
        self.ok("POST", f"/trips/{other}/signup", {"guest_name": "Gustavo"}, who=self.ann)
        self.ok("POST", f"/trips/{other}/cancel", {})
        self.finish_trip()
        self.leave()
        self.assertEqual(self.forget()[0], 200)
        self.assertNotIn("Gustavo", self.export_text())

    def test_somebody_merged_away_can_be_forgotten(self):
        double = self.member("Dora Twin", phone="07555")
        self.ok("POST", f"/members/{double}/merge", {"into": self.bob})
        self.assertIn("dora@example.org", self.export_text())  # the log still has it
        self.assertEqual(self.forget(member=double)[0], 200)
        self.assertNotIn("dora@example.org", self.export_text())
        self.assertEqual(self.forget(member=double)[0], 200)
        self.refused(404, "POST", f"/members/{double + 1}/forget")


if __name__ == "__main__":
    unittest.main()
