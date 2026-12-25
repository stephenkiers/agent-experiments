"""The same person listed twice: `POST /members/{id}/merge`."""

import unittest

from support import AFTER, ClubTest


def parts(*pairs):
    return [{"member_id": member, "percent": percent} for member, percent in pairs]


class MergeTest(ClubTest):
    config = {"dropout_alert_days": 3}

    def setUp(self):
        super().setUp()
        self.jo, self.work, self.cat, self.dan = self.members("Jo Lee", "Work Lee", "Cat Fox", "Dan Poe")
        self.trip_url = lambda trip: f"/trips/{trip}"

    def merge(self, double=None, into=None, who=1):
        return self.call("POST", f"/members/{double or self.work}/merge", {"into": into or self.jo}, who=who)

    def merged(self, **kwargs):
        status, reply = self.merge(**kwargs)
        self.assertEqual(status, 200, reply)
        return reply

    def export(self):
        return self.ok("GET", "/export")

    # ----- who may, and what is refused ------------------------------------------------------------

    def test_members_may_not_and_nothing_changes(self):
        self.assertEqual(self.merge(who=self.cat)[0], 403)
        self.assertEqual(len(self.export()["members"]), 5)

    def test_refusals(self):
        url = f"/members/{self.work}/merge"
        for body in ({}, {"into": None}, {"into": "2"}, {"into": True}, {"into": self.work}):
            self.assertTrue(self.refused(400, "POST", url, body), body)
        self.refused(404, "POST", url, {"into": 99})
        self.refused(404, "POST", "/members/99/merge", {"into": self.jo})
        boss_double = self.ok("POST", "/members", {"email": "b2@example.org", "name": "B Two", "organiser": True})["id"]
        self._emails[boss_double] = "b2@example.org"
        self.assertTrue(self.refused(409, "POST", f"/members/{boss_double}/merge", {"into": self.jo},
                                     who=boss_double))
        self.ok("DELETE", f"/members/{self.dan}")
        self.refused(404, "POST", url, {"into": self.dan})
        self.refused(404, "POST", f"/members/{self.dan}/merge", {"into": self.jo})

    # ----- the member ----------------------------------------------------------------------------------

    def test_double_goes_and_stay_takes_what_is_missing(self):
        self.ok("PATCH", f"/members/{self.work}", {"timezone": "Europe/Paris", "known_as": "Joey"})
        self.ok("PUT", f"/members/{self.work}/emergency", {"name": "Mum", "phone": "07"})
        self.ok("PATCH", f"/members/{self.jo}", {"phone": ""})
        self.ok("PUT", "/diet", {"diet": "vegan"}, who=self.work)
        self.merged()
        export = self.export()
        self.assertNotIn(self.work, [m["id"] for m in export["members"]])
        stay = next(m for m in export["members"] if m["id"] == self.jo)
        self.assertEqual((stay["name"], stay["email"], stay["phone"]), ("Jo Lee", "jo@example.org", "0700"))
        self.assertEqual((stay["timezone"], stay["known_as"]), ("Europe/Paris", "Joey"))
        self.assertEqual(stay["emergency"], {"name": "Mum", "phone": "07"})
        self.assertEqual(export["diets"][str(self.jo)]["diet"], "vegan")
        self.assertEqual(self.ok("GET", "/stats")["members"], 4)
        self.assertEqual(self.ok("GET", "/log")["log"][-1]["member"], "jo@example.org")

    def test_stay_keeps_own_details_and_diet(self):
        self.ok("PATCH", f"/members/{self.work}", {"known_as": "Joey"})
        self.ok("PATCH", f"/members/{self.jo}", {"known_as": "Jojo"})
        self.ok("PUT", "/diet", {"diet": "vegan"}, who=self.work)
        self.ok("PUT", "/diet", {"diet": "vegetarian"}, who=self.jo)
        self.merged()
        stay = next(m for m in self.export()["members"] if m["id"] == self.jo)
        self.assertEqual((stay["known_as"], stay["phone"]), ("Jojo", "0700"))
        self.assertEqual(self.export()["diets"][str(self.jo)]["diet"], "vegetarian")
        self.assertFalse(stay["organiser"])

    def test_address_no_longer_logs_in_and_may_be_used_again(self):
        self.merged()
        self.assertEqual(self.call("GET", "/me", who=self.work)[0], 401)
        again = self.ok("POST", "/members", {"email": "work@example.org", "name": "New Work"})["id"]
        self._emails[again] = "work@example.org"
        self.assertEqual(self.ok("GET", "/me", who=again)["name"], "New Work")

    def test_logged_in_double_is_logged_out(self):
        self.open(AUTH="links")

        def session(address):
            self.ok("POST", "/login/request", {"email": address}, who=None)
            token = self.mails("login")[-1]["body"].split("token=")[1].split()[0]
            return token, self.ok("POST", "/login", {"token": token}, who=None)["session"]

        def as_(key):
            return {"Authorization": f"Bearer {key}"}

        _, boss = session("boss@example.org")
        token, double = session("work@example.org")
        self.assertEqual(self.call("GET", "/me", who=None, headers=as_(double))[0], 200)
        status, reply = self.call("POST", f"/members/{self.work}/merge", {"into": self.jo}, who=None,
                                  headers=as_(boss))
        self.assertEqual(status, 200, reply)
        self.assertEqual(self.call("GET", "/me", who=None, headers=as_(double))[0], 401)
        self.assertEqual(self.call("POST", "/login", {"token": token}, who=None)[0], 401)
        self.ok("POST", "/login/request", {"email": "work@example.org"}, who=None)
        self.assertEqual(len(self.mails("login")), 2)

    # ----- trips -----------------------------------------------------------------------------------------

    def test_double_only_booking_becomes_the_stays_in_the_same_place(self):
        walk = self.trip(places=3)
        self.join(walk, self.cat)
        self.join(walk, self.work, guest="Gus")
        self.join(walk, self.dan)
        self.merged()
        shown = self.ok("GET", f"/trips/{walk}", who=self.jo)
        self.assertEqual(self.standing(walk, self.jo)["status"], "going")
        going = self.export()["trips"][0]
        self.assertEqual([b["member_id"] for b in going["going"]], [self.cat, self.jo])
        self.assertEqual(going["going"][1]["guest_name"], "Gus")
        self.assertEqual([b["member_id"] for b in going["waiting"]], [self.dan])
        self.assertEqual(self.mails(), [])
        self.assertTrue(shown)

    def test_both_going_keeps_the_stays_and_passes_the_place_on(self):
        walk = self.trip(places=3)
        self.join(walk, self.jo)
        self.join(walk, self.work, guest="Gus")
        self.join(walk, self.cat)
        self.join(walk, self.dan)
        self.assertEqual(self.standing(walk, self.dan)["status"], "waiting")
        self.ok("POST", f"/trips/{walk}/dropout", {}, who=self.cat)
        self.merged()
        trip = self.export()["trips"][0]
        self.assertEqual([(b["member_id"], b["guest_name"]) for b in trip["going"]],
                         [(self.jo, None), (self.dan, None)])
        self.assertEqual(trip["waiting"], [])
        self.assertEqual(self.mailed("moved"), ["dan"])
        for mail in self.mails():
            self.assertNotIn(mail["to"], ("jo@example.org", "work@example.org"))
        self.assertEqual(self.mailed("dropout_alert"), [])

    def test_the_one_going_beats_the_one_waiting(self):
        walk = self.trip(places=1)
        self.join(walk, self.jo)
        self.join(walk, self.work)
        self.ok("POST", f"/trips/{walk}/dropout", {}, who=self.jo)  # the double moves up
        self.join(walk, self.jo)
        self.assertEqual(self.standing(walk, self.jo)["status"], "waiting")
        self.merged()
        trip = self.export()["trips"][0]
        self.assertEqual([b["member_id"] for b in trip["going"]], [self.jo])
        self.assertEqual(trip["waiting"], [])

    def test_both_waiting_keeps_the_stays_and_the_order_of_others(self):
        walk = self.trip(places=1)
        self.join(walk, self.cat)
        for member in (self.work, self.dan, self.jo):
            self.join(walk, member)
        self.merged()
        trip = self.export()["trips"][0]
        self.assertEqual([b["member_id"] for b in trip["waiting"]], [self.dan, self.jo])

    def test_answers_marks_kit_and_duties(self):
        walk = self.ok("POST", "/trips", {
            "title": "Q", "starts_at": "2027-05-01T08:00:00Z", "places": 5,
            "kit": [{"name": "Helmet", "count": 3}],
            "questions": [{"text": "Shoe size?"}, {"text": "Boots?"}]})["id"]
        self.join(walk, self.jo)
        self.join(walk, self.work)
        questions = [q["id"] for q in self.ok("GET", f"/trips/{walk}", who=self.jo)["questions"]]
        self.ok("PUT", f"/trips/{walk}/answers", {"answers": {str(questions[0]): "42"}}, who=self.work)
        self.ok("PUT", f"/trips/{walk}/answers",
                {"answers": {str(questions[0]): "43", str(questions[1]): "yes"}}, who=self.jo)
        self.ok("POST", f"/trips/{walk}/kit/take", {"name": "Helmet", "count": 1}, who=self.work)
        self.merged()
        booking = self.export()["trips"][0]["going"][0]
        self.assertEqual(booking["member_id"], self.jo)
        self.assertEqual(booking["answers"], {str(questions[0]): "43", str(questions[1]): "yes"})
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["kit"][0]["free"], 3)

    def test_a_cancelled_trip_and_a_past_one_follow(self):
        walk = self.trip()
        past = self.trip(starts_at="2027-04-02T08:00:00Z")
        self.join(walk, self.work)
        self.join(past, self.work)
        self.ok("POST", f"/trips/{walk}/cancel", {})
        self.at("2027-04-03T08:00:00Z")
        self.merged()
        for trip in self.export()["trips"]:
            lists = trip["going"] + (trip.get("booked_at_cancel") or {}).get("going", [])
            self.assertTrue(lists)
            self.assertEqual({b["member_id"] for b in lists}, {self.jo})
        self.ok("POST", f"/trips/{walk}/restore")
        self.assertEqual(self.standing(walk, self.jo)["status"], "going")

    # ----- money -------------------------------------------------------------------------------------------

    def test_costs_shares_and_payments(self):
        walk = self.trip()
        for member in (self.jo, self.work, self.cat):
            self.join(walk, member)
        url = f"/trips/{walk}"
        self.ok("POST", f"{url}/costs", {"description": "Taxi", "amount": 30, "paid_by": self.work})
        self.ok("POST", f"{url}/costs", {"description": "Pie", "amount": 10,
                                         "split": parts((self.jo, 20), (self.work, 30), (self.cat, 50))})
        self.ok("POST", f"{url}/costs", {"description": "Tea", "amount": 6,
                                         "shared_by": [self.work, self.jo, self.cat]})
        self.at(AFTER)
        self.ok("POST", f"{url}/settle", {})
        before = {s["member_id"]: s for s in self.ok("GET", f"{url}/settlement")["shares"]}
        self.merged()
        settlement = self.ok("GET", f"{url}/settlement")
        shares = {s["member_id"]: s for s in settlement["shares"]}
        self.assertEqual(sorted(shares), sorted([1, self.jo, self.cat]))
        for key in ("owes_pence", "paid_pence", "balance_pence"):
            self.assertEqual(shares[self.jo][key], before[self.jo][key] + before[self.work][key])
        self.assertEqual(shares[self.cat], before[self.cat])
        self.assertEqual(settlement["total_pence"], 4600)
        for payment in settlement["payments"]:
            self.assertNotEqual(payment["from"], payment["to"])
        costs = self.ok("GET", f"{url}/costs")["costs"]
        self.assertEqual([c["paid_by"] for c in costs], [self.jo, 1, 1])
        self.assertEqual(costs[1]["split"], parts((self.jo, 50), (self.cat, 50)))
        self.assertEqual(costs[2]["shared_by"], [self.jo, self.cat])

    def test_a_payment_between_the_two_goes_and_others_stay(self):
        walk = self.trip()
        for member in (self.jo, self.work, self.cat, self.dan):
            self.join(walk, member)
        url = f"/trips/{walk}"
        self.ok("POST", f"{url}/costs", {"description": "Taxi", "amount": 40, "paid_by": self.work})
        self.ok("POST", f"{url}/costs", {"description": "Pie", "amount": 10, "paid_by": self.cat,
                                         "split": parts((self.jo, 100))})
        self.at(AFTER)
        self.ok("POST", f"{url}/settle", {})
        payments = self.ok("GET", f"{url}/settlement")["payments"]
        self.assertTrue(payments)
        self.merged()
        after = self.ok("GET", f"{url}/settlement")["payments"]
        self.assertTrue(all(p["from"] != p["to"] and {p["from"], p["to"]} != {self.jo, self.work}
                            for p in after))
        self.assertEqual(sum(p["amount_pence"] for p in after if p["to"] == self.cat),
                         sum(p["amount_pence"] for p in payments if p["to"] == self.cat))

    def test_deposits_and_feedback_of_the_stay_count(self):
        walk = self.trip()
        other = self.trip(title="Other")
        for trip in (walk, other):
            self.ok("PATCH", f"/trips/{trip}", {"deposit": "10.00"})
            self.join(trip, self.jo)
            self.join(trip, self.work)
        deposits = f"/trips/{walk}/deposits"
        self.ok("POST", deposits, {"member_id": self.work, "held_by": self.cat, "amount": "4.00"})
        self.ok("POST", deposits, {"member_id": self.jo, "held_by": self.dan, "amount": "6.00"})
        self.ok("POST", f"/trips/{other}/deposits", {"member_id": self.work, "held_by": self.work, "amount": "3.00"})
        self.at(AFTER)
        self.ok("PUT", f"/trips/{walk}/feedback", {"stars": 2, "comment": "meh"}, who=self.work)
        self.ok("PUT", f"/trips/{walk}/feedback", {"stars": 5, "comment": "great"}, who=self.jo)
        self.ok("PUT", f"/trips/{other}/feedback", {"stars": 3, "comment": "ok"}, who=self.work)
        self.merged()
        trips = {t["id"]: t for t in self.export()["trips"]}
        self.assertEqual([(f["member_id"], f["stars"]) for f in trips[walk]["feedback"]], [(self.jo, 5)])
        self.assertEqual([(f["member_id"], f["stars"]) for f in trips[other]["feedback"]], [(self.jo, 3)])
        ledgers = self.export()["ledgers"]
        self.assertEqual(ledgers[str(walk)]["deposits"], {str(self.jo): {"amount_pence": 600, "held_by": self.dan}})
        self.assertEqual(ledgers[str(other)]["deposits"], {str(self.jo): {"amount_pence": 300, "held_by": self.jo}})

    def test_leader_and_log_follow(self):
        walk = self.trip()
        self.join(walk, self.work)
        self.ok("PUT", f"/trips/{walk}/leader", {"member_id": self.work})
        self.merged()
        self.assertEqual(self.export()["trips"][0]["leader_id"], self.jo)
        self.assertEqual(self.mailed("leader_gone"), [])
        self.assertEqual(self.ok("GET", "/log")["log"][-1]["action"], "merged a member into another")


    def test_a_car_and_its_riders_follow(self):
        walk = self.trip()
        for member in (self.work, self.cat):
            self.join(walk, member)
        car = self.ok("POST", f"/trips/{walk}/cars", {"seats": 3, "from": "The pub",
                                                      "leaves_at": "2027-05-01T06:00:00Z"}, who=self.work)["id"]
        self.ok("POST", f"/trips/{walk}/cars/{car}/ride", {}, who=self.cat)
        self.merged()
        cars = self.export()["trips"][0]["cars"]
        self.assertEqual((len(cars), cars[0]["driver_id"]), (1, self.jo))
        self.assertEqual([r["member_id"] for r in cars[0]["riders"]], [self.cat])
        self.assertEqual(self.mails("car_gone"), [])


if __name__ == "__main__":
    unittest.main()
