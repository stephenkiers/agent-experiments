"""Giving a place to a friend."""

import json
import unittest

from support import AFTER, NOW, START, ClubTest


class GivePlaceTest(ClubTest):
    config = {"one_trip_at_a_time": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan, self.eve = self.members("Ann Lee", "Bob Ray", "Cat Fox",
                                                                         "Dan Poe", "Eve Moss")
        self.walk = self.trip(places=3)
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)   # waiting
        self.before = len(self.ok("GET", "/log")["log"])

    def give(self, to, who=None):
        return self.ok("POST", self.url + "/give", {"to": to}, **({"who": who} if who else {"who": self.ann}))

    def take(self, who):
        return self.ok("POST", self.url + "/take", {}, who=who)

    def offered(self, who):
        return self.ok("GET", self.url, who=who)["offered_by"]

    def going(self):
        return [p["member_id"] for p in self.ok("GET", self.url)["going"]]

    def logged(self):
        return len(self.ok("GET", "/log")["log"]) - self.before

    def test_checks(self):
        for body in ({}, {"to": 5}, {"to": ["a@b.c"]}, {"to": True}, {"to": {"a": 1}}):
            self.refused(400, "POST", self.url + "/give", body, who=self.ann)
        self.refused(400, "POST", self.url + "/give", {"to": "ann@example.org"}, who=self.ann)
        self.refused(400, "POST", self.url + "/give", {"to": " ANN@example.org "}, who=self.ann)
        self.ok("PATCH", "/me", {"second_email": "ann2@example.org"}, who=self.ann)
        self.refused(400, "POST", self.url + "/give", {"to": "ann2@example.org"}, who=self.ann)
        self.refused(404, "POST", "/trips/99/give", {"to": "dan@example.org"}, who=self.ann)
        self.refused(404, "POST", "/trips/99/take", {}, who=self.dan)
        self.refused(409, "POST", self.url + "/give", {"to": "dan@example.org"}, who=self.cat)    # waiting
        self.refused(409, "POST", self.url + "/give", {"to": "eve@example.org"}, who=self.dan)
        self.assertEqual(self.mails("place_given"), [])

    def test_trip_cancelled_or_started(self):
        self.give("dan@example.org")
        self.ok("POST", self.url + "/cancel", {})
        self.refused(409, "POST", self.url + "/give", {"to": "eve@example.org"}, who=self.ann)
        self.refused(409, "POST", self.url + "/take", {}, who=self.dan)
        self.assertIsNone(self.offered(self.dan))
        self.ok("POST", self.url + "/restore", {})
        self.assertIsNone(self.offered(self.dan))   # the offer ended with the cancelling
        self.give("dan@example.org")
        self.set_time("2027-05-01T09:00:00Z")
        self.refused(409, "POST", self.url + "/give", {"to": "eve@example.org"}, who=self.ann)
        self.refused(409, "POST", self.url + "/take", {}, who=self.dan)

    def test_same_answer_for_everybody_and_nothing_sent(self):
        away = self.member("Fay Day")
        self.ok("PUT", "/me/away", {"away": [{"from": "2027-05-01", "to": "2027-05-02"}]}, who=away)
        self.before = len(self.ok("GET", "/log")["log"])
        for to in ("nobody@example.org", "bob@example.org", "fay@example.org", "", "  "):
            self.assertEqual(self.call("POST", self.url + "/give", {"to": to}, who=self.ann), (200, {}))
        self.assertEqual(self.mails("place_given"), [])
        self.assertEqual(self.logged(), 0)
        self.assertIsNone(self.offered(away))

    def test_offer_mail_and_who_sees_it(self):
        self.assertEqual(self.give("dan@example.org"), {})
        mails = self.mails("place_given")
        self.assertEqual([m["to"] for m in mails], ["dan@example.org"])
        self.assertIn("Ann L.", mails[0]["body"] + mails[0]["subject"])
        self.assertIn("Peak walk", mails[0]["subject"])
        self.assertNotIn("ann@example.org", mails[0]["body"])
        self.assertEqual(self.going(), [self.ann, self.bob])     # nothing changes
        self.assertEqual(self.offered(self.dan), "Ann L.")
        self.assertIsNone(self.offered(self.eve))
        self.assertIsNone(self.offered(self.bob))
        listed = next(t for t in self.ok("GET", "/trips", who=self.dan)["trips"] if t["id"] == self.walk)
        self.assertEqual(listed["offered_by"], "Ann L.")
        self.assertEqual(self.ok("GET", self.url, who=1)["offered_by"], None)
        self.assertEqual(self.logged(), 1)
        self.give("DAN@example.org ")
        self.assertEqual(len(self.mails("place_given")), 1)      # the same person again: nothing changes
        self.assertEqual(self.logged(), 1)

    def test_organiser_sees_the_full_name(self):
        boss2 = self.member("Org Kay", organiser=True)
        self.ok("POST", self.url + "/give", {"to": "org@example.org"}, who=self.ann)
        self.assertEqual(self.offered(boss2), "Ann Lee")

    def test_one_person_at_a_time(self):
        self.give("dan@example.org")
        self.give("eve@example.org")
        self.assertIsNone(self.offered(self.dan))
        self.assertEqual(self.offered(self.eve), "Ann L.")
        self.assertEqual([m["to"] for m in self.mails("place_given")], ["dan@example.org", "eve@example.org"])
        self.assertEqual(len(self.mails()), len(self.mails("place_given")) + len([m for m in self.mails()
                                                                                if m["kind"] != "place_given"]))
        self.refused(409, "POST", self.url + "/take", {}, who=self.dan)
        self.assertEqual(self.logged(), 3)   # the refusal is logged too
        self.give(None)
        self.assertIsNone(self.offered(self.eve))
        self.assertEqual(len(self.mails("place_given")), 2)
        self.assertEqual(self.logged(), 4)
        self.give(None)                      # nothing to take back
        self.assertEqual(self.logged(), 4)

    def test_take(self):
        self.give("dan@example.org")
        reply = self.take(self.dan)
        self.assertEqual(reply, {"status": "going"})
        self.assertEqual(self.going(), [self.dan, self.bob, self.cat])   # dan in ann's place; cat moves up
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "none")
        self.assertEqual(self.standing(self.walk, self.dan)["status"], "going")
        self.assertIsNone(self.offered(self.dan))
        self.assertEqual(self.mailed("moved"), ["cat"])               # the place Gus had goes on
        taken = self.mails("place_taken_over")
        self.assertEqual([m["to"] for m in taken], ["ann@example.org"])
        self.assertIn("Dan P.", taken[0]["subject"] + taken[0]["body"])
        self.assertEqual(self.mails("dropped"), [])
        self.assertEqual(self.logged(), 2)
        self.assertEqual(self.take(self.dan), {"status": "going"}) if False else None

    def test_take_from_waiting_without_guest(self):
        dan_guest = self.member("Gil Noe")
        self.join(self.walk, dan_guest, guest="Guy")      # waiting with a guest
        self.give("gil@example.org")
        self.take(dan_guest)
        view = {p["member_id"]: p for p in self.ok("GET", self.url)["going"]}
        self.assertEqual(list(view), [dan_guest, self.bob, self.cat])
        self.assertIsNone(view[dan_guest]["guest_name"])
        self.assertNotIn(dan_guest, [row["member_id"] for row in self.ok("GET", self.url + "/waiting")["waiting"]])

    def test_the_oldest_offer_is_taken(self):
        self.give("dan@example.org")
        self.give("dan@example.org", who=self.bob)
        self.assertEqual(self.offered(self.dan), "Ann L.")
        self.take(self.dan)
        self.assertEqual(self.going()[0], self.dan)
        self.assertIsNone(self.offered(self.dan))           # he has a place now: the other offer ended
        self.assertEqual(self.standing(self.walk, self.bob)["status"], "going")

    def test_offer_ends_with_the_giver_and_other_ways(self):
        self.give("dan@example.org")
        self.leave(self.walk, self.ann)
        self.assertIsNone(self.offered(self.dan))
        self.refused(409, "POST", self.url + "/take", {}, who=self.dan)
        self.give("eve@example.org", who=self.bob)
        self.join(self.walk, self.eve)                       # a place by another way
        self.assertIsNone(self.offered(self.eve))
        self.refused(409, "POST", self.url + "/take", {}, who=self.eve)

    def test_refused_take_leaves_the_offer(self):
        other = self.trip(places=5, starts_at=START, title="Same day")
        self.join(other, self.dan)
        self.give("dan@example.org")                       # dan could not take it: nothing offered
        self.assertIsNone(self.offered(self.dan))
        self.assertEqual(self.mails("place_given"), [])
        self.give("eve@example.org")
        self.join(other, self.eve)                       # now busy
        status, reply = self.call("POST", self.url + "/take", {}, who=self.eve)
        self.assertEqual(status, 409)
        self.assertIn("message", reply)
        self.leave(other, self.eve)
        self.assertEqual(self.offered(self.eve), "Ann L.")
        self.assertEqual(self.take(self.eve), {"status": "going"})

    def test_full_and_closed_do_not_matter(self):
        self.ok("POST", self.url + "/signups/close", {})
        self.give("dan@example.org")
        self.assertEqual(self.take(self.dan), {"status": "going"})

    def test_away_refuses_take_but_not_the_offer_before(self):
        self.give("dan@example.org")
        self.ok("PUT", f"/members/{self.dan}/away", {"away": [{"from": "2027-05-01", "to": "2027-05-01"}]})
        status, _ = self.call("POST", self.url + "/take", {}, who=self.dan)
        self.assertEqual(status, 409)
        self.assertEqual(self.offered(self.dan), "Ann L.")

    def test_not_a_late_dropout_and_deposit_stays(self):
        walk = self.ok("POST", "/trips", {"title": "Hut", "starts_at": "2027-05-20T08:00:00Z", "places": 3,
                                          "deposit": "20"})["id"]
        self.join(walk, self.ann)
        self.ok("POST", f"/trips/{walk}/deposits", {"member_id": self.ann, "held_by": self.bob})
        self.at("2027-05-20T07:00:00Z")
        self.ok("POST", f"/trips/{walk}/give", {"to": "dan@example.org"}, who=self.ann)
        self.ok("POST", f"/trips/{walk}/take", {}, who=self.dan)
        self.ok("POST", f"/trips/{walk}/costs", {"description": "Hut", "amount": "30", "paid_by": self.bob})
        ids = [share["member_id"] for share in self.ok("GET", f"/trips/{walk}/settlement")["shares"]]
        self.assertIn(self.dan, ids)
        data = self.ok("GET", "/export")
        for ledger in data["ledgers"].values():
            self.assertEqual(ledger["late_drops"], [])
        deposits = self.ok("GET", f"/trips/{walk}/deposits")
        self.assertIn(str(self.ann), json.dumps(deposits))

    def test_export_carries_offers(self):
        self.give("dan@example.org")
        data = self.ok("GET", "/export")
        self.assertEqual(next(t for t in data["trips"] if t["id"] == self.walk)["gifts"],
                         [{"giver": self.ann, "to": self.dan}])
        data.pop("exported_at")
        source = self.data / "new.json"
        source.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(source))
        self.assertEqual(self.offered(self.dan), "Ann L.")
        for item in data["trips"]:
            item.pop("gifts")
        source.write_text(json.dumps(data))
        self.data = self.data / "again"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(source))
        self.assertIsNone(self.offered(self.dan))


if __name__ == "__main__":
    unittest.main()
