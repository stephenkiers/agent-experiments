import json

from support import AFTER, START, ClubTest


class Merge(ClubTest):
    def setUp(self):
        super().setUp()
        self.jo = self.person("jo@home.example", "Jo Smith", "0711")      # stays
        self.jw = self.person("jo@work.example", "Joanna S.", "0722")     # the double
        self.ann, self.bo = self.members("Ann Lee", "Bo Ray")
        self.walk = self.trip(places=4)
        self.url = f"/trips/{self.walk}"

    def person(self, email, name, phone="0700"):
        member_id = self.ok("POST", "/members", {"email": email, "name": name, "phone": phone})["id"]
        self._emails[member_id] = email
        return member_id

    def merge(self, double=None, into=None, who=1, **body):
        body = {"into": self.jo if into is None else into, **body}
        return self.call("POST", f"/members/{double or self.jw}/merge", body, who=who)

    def merged(self):
        status, reply = self.merge()
        self.assertEqual((status, reply), (200, {}))

    def going(self, trip=None, who=1):
        return [(b["member_id"]) for b in self.ok("GET", f"/trips/{trip or self.walk}", who=who)["going"]]

    # ----- refusals ------------------------------------------------------------------------------

    def test_who_may_and_what_is_refused(self):
        self.assertEqual(self.merge(who=self.ann)[0], 403)
        for bad in (None, "2", 2.5, True, [2], {}):
            status, reply = self.call("POST", f"/members/{self.jw}/merge", {} if bad is None else {"into": bad})
            self.assertEqual(status, 400, bad)
            self.assertTrue(reply["message"])
        self.assertEqual(self.merge(into=self.jw)[0], 400)
        self.assertEqual(self.merge(double=99)[0], 404)
        self.assertEqual(self.merge(into=99)[0], 404)
        self.ok("DELETE", f"/members/{self.bo}")
        self.assertEqual(self.merge(double=self.bo)[0], 404)
        self.assertEqual(self.merge(into=self.bo)[0], 404)
        boss2 = self.person("boss2@example.org", "Bea Org")
        status, reply = self.call("POST", "/members", {"email": "o2@example.org", "name": "Ola Org", "phone": "1",
                                                      "organiser": True})
        o2 = reply["id"]
        self._emails[o2] = "o2@example.org"
        status, reply = self.merge(double=o2, who=o2)
        self.assertEqual(status, 409)
        self.assertTrue(reply["message"])
        self.assertIn(o2, self.office.record.members)

    # ----- the member ----------------------------------------------------------------------------

    def test_double_goes_and_keeper_keeps_own_details(self):
        self.merged()
        listed = self.office.record.members
        self.assertNotIn(self.jw, listed)
        self.assertEqual((listed[self.jo].name, listed[self.jo].email, listed[self.jo].phone),
                         ("Jo Smith", "jo@home.example", "0711"))
        self.assertEqual(self.call("GET", f"/members/{self.jw}/history")[0], 404)
        self.assertEqual(self.merge()[0], 404)
        self.assertEqual(self.call("GET", "/trips", who="jo@work.example")[0], 401)

    def test_gaps_are_taken_over(self):
        keeper = self.person("k@x.example", "Kay Keep", "")
        double = self.person("d@x.example", "Dee Double", "0733")
        self.ok("PATCH", f"/members/{double}", {"timezone": "Europe/Paris", "known_as": "Dee"})
        self.ok("PUT", f"/members/{double}/emergency", {"name": "Mum", "phone": "999"})
        self.assertEqual(self.merge(double=double, into=keeper)[0], 200)
        record = self.office.record.members[keeper]
        self.assertEqual((record.phone, record.timezone, record.known_as), ("0733", "Europe/Paris", "Dee"))
        self.assertEqual(record.emergency, {"name": "Mum", "phone": "999"})
        self.assertEqual(record.entered_name, "Kay Keep")

    def test_set_details_of_keeper_are_not_replaced(self):
        keeper = self.person("k@x.example", "Kay Keep", "0744")
        double = self.person("d@x.example", "Dee Double", "0733")
        self.ok("PATCH", f"/members/{keeper}", {"timezone": "Europe/Rome", "known_as": "Kay"})
        self.ok("PATCH", f"/members/{double}", {"timezone": "Europe/Paris", "known_as": "Dee"})
        self.merge(double=double, into=keeper)
        record = self.office.record.members[keeper]
        self.assertEqual((record.phone, record.timezone, record.known_as), ("0744", "Europe/Rome", "Kay"))

    def test_diet_taken_only_when_keeper_never_said(self):
        record = self.office.record
        from club.meal_records import Diet
        record.diets[self.jw] = Diet("vegan", [], "")
        self.merged()
        self.assertEqual(record.diets[self.jo].diet, "vegan")
        self.assertNotIn(self.jw, record.diets)
        other = self.person("o@x.example", "Olly One")
        double = self.person("o2@x.example", "Olly Two")
        record.diets[other] = Diet("none", [], "")
        record.diets[double] = Diet("vegan", [], "")
        self.merge(double=double, into=other)
        self.assertEqual(record.diets[other].diet, "none")

    def test_organiser_status_does_not_change(self):
        status, reply = self.call("POST", "/members", {"email": "o2@example.org", "name": "Ola Org", "phone": "1",
                                                      "organiser": True})
        o2 = reply["id"]
        self.assertEqual(self.merge(double=o2)[0], 200)
        self.assertFalse(self.office.record.members[self.jo].organiser)

    def test_address_free_again_and_sessions_gone(self):
        self.office.access.sessions["tok"] = {"member_id": self.jw, "started_at": "2027-04-01T12:00:00Z"}
        self.office.access.links["lnk"] = {"member_id": self.jw, "issued_at": "2027-04-01T12:00:00Z", "used": False}
        self.office.access.sessions["keep"] = {"member_id": self.jo, "started_at": "2027-04-01T12:00:00Z"}
        self.merged()
        self.assertNotIn("tok", self.office.access.sessions)
        self.assertNotIn("lnk", self.office.access.links)
        self.assertIn("keep", self.office.access.sessions)
        new = self.ok("POST", "/members", {"email": "jo@work.example", "name": "New Jo", "phone": "1"})["id"]
        self.assertGreater(new, 0)

    def test_log_entry(self):
        self.ok("POST", f"{self.url}/cancel", {})
        self.merged()
        entry = self.ok("GET", "/log")["log"][-1]
        self.assertEqual(entry["member"], "jo@home.example")
        self.assertEqual(entry["by"], "boss@example.org")
        self.assertEqual(len([e for e in self.ok("GET", "/log")["log"] if "merged" in e["action"]]), 1)
        self.assertEqual(self.merge()[0], 404)
        self.assertEqual(len([e for e in self.ok("GET", "/log")["log"] if "merged" in e["action"]]), 1)

    def test_no_mail_to_the_two(self):
        self.join(self.walk, self.jw)
        self.join(self.walk, self.jo)
        before = len(self.mails())
        self.merged()
        self.assertEqual([m for m in self.mails()[before:] if m["to"] in ("jo@home.example", "jo@work.example")], [])
        self.assertEqual(self.mails("dropout_alert"), [])

    # ----- bookings ------------------------------------------------------------------------------

    def test_booking_moves_with_guest_and_order(self):
        walk = self.trip(places=2, title="Small")
        self.join(walk, self.ann)
        self.join(walk, self.bo)
        self.join(walk, self.jw, guest="Gus")
        other = self.trip(places=5, title="Roomy")
        self.join(other, self.jw, guest="Gus")
        self.merged()
        self.assertEqual(self.ok("GET", f"/trips/{walk}/waiting")["waiting"][0]["member_id"], self.jo)
        self.assertEqual(self.ok("GET", f"/trips/{other}", who=1)["going"][0]["member_id"], self.jo)
        self.assertEqual(self.office.record.trips[other].going[0].guest_name, "Gus")

    def test_both_going_keeper_stays_and_waiting_moves_up(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.jw, guest="Gus")
        self.join(self.walk, self.jo)              # four places: ann, jw+guest, jo
        self.join(self.walk, self.bo)              # bo waits? 4 places: ann1 + jw2 + jo1 = 4, so bo waits
        self.assertEqual(self.standing(self.walk, self.bo)["status"], "waiting")
        before = len(self.mails())
        self.merged()
        self.assertEqual(sorted(self.going()), sorted([self.ann, self.jo, self.bo]))
        self.assertEqual(self.standing(self.walk, self.bo)["status"], "going")
        new = [m["kind"] for m in self.mails()[before:]]
        self.assertIn("moved", new)
        self.assertEqual(self.mails("dropout_alert"), [])
        self.assertEqual(self.mailed("moved")[-1], "bo")

    def test_keeper_going_double_waiting(self):
        self.join(self.walk, self.jo)
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bo)                      # four places full
        self.join(self.walk, self.jw)                      # waits
        self.merged()
        self.assertEqual(sorted(self.going()), sorted([self.jo, self.ann, self.bo]))
        self.assertEqual(self.ok("GET", f"{self.url}/waiting")["waiting"], [])

    def test_both_waiting_keeper_stays_at_own_place(self):
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bo, guest="Gee")
        third = self.person("third@x.example", "Tim Third")
        self.join(self.walk, third)
        self.join(self.walk, self.jo)
        self.join(self.walk, self.jw)
        self.merged()
        order = [w["member_id"] for w in self.ok("GET", f"{self.url}/waiting")["waiting"]]
        self.assertEqual(order, [third, self.jo])

    def test_keeper_waiting_double_going_double_stays_going(self):
        self.join(self.walk, self.jw)
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bo)                      # four places full: jw, ann+Gus, bo
        self.join(self.walk, self.jo)                      # waits
        self.assertEqual(self.standing(self.walk, self.jo)["status"], "waiting")
        self.merged()
        self.assertIn(self.jo, self.going())
        self.assertEqual(self.ok("GET", f"{self.url}/waiting")["waiting"], [])

    def test_what_the_let_go_booking_took_is_freed(self):
        self.join(self.walk, self.jw)
        self.join(self.walk, self.jo)
        self.ok("PATCH", self.url, {"kit": [{"name": "Rope", "count": 2}],
                                    "duties": [{"name": "Tea", "people": 2}]})
        self.ok("POST", f"{self.url}/duties", {"name": "Tea"}, who=self.jw)
        self.ok("PUT", f"{self.url}/leader", {"member_id": self.jw})
        self.ok("POST", f"{self.url}/cars", {"seats": 2, "from": "Station", "leaves_at": "2027-05-01T06:00:00Z"},
                who=self.jw)
        self.merged()
        self.assertEqual(self.ok("GET", f"{self.url}/duties")["duties"][0]["done_by"], [])
        self.assertEqual(self.ok("GET", f"{self.url}/cars")["cars"], [])
        self.assertIsNone(self.office.record.trips[self.walk].leader_id)

    def test_what_the_staying_booking_took_is_theirs(self):
        self.join(self.walk, self.jw)
        self.ok("PATCH", self.url, {"duties": [{"name": "Tea", "people": 2}]})
        self.ok("POST", f"{self.url}/duties", {"name": "Tea"}, who=self.jw)
        self.ok("PUT", f"{self.url}/leader", {"member_id": self.jw})
        self.ok("POST", f"{self.url}/cars", {"seats": 2, "from": "Station", "leaves_at": "2027-05-01T06:00:00Z"},
                who=self.jw)
        self.merged()
        done = self.ok("GET", f"{self.url}/duties")["duties"][0]["done_by"]
        self.assertEqual([d["member_id"] for d in done], [self.jo])
        self.assertEqual(self.ok("GET", f"{self.url}/cars")["cars"][0]["driver_id"], self.jo)
        self.assertEqual(self.office.record.trips[self.walk].leader_id, self.jo)

    def test_keepers_answer_counts_and_mark(self):
        self.ok("PATCH", self.url, {"questions": [{"text": "Pasta?", "choices": ["yes", "no"]}]})
        self.join(self.walk, self.jw)
        self.join(self.walk, self.jo)
        trip = self.office.record.trips[self.walk]
        trip.answers = {self.jw: {1: "no"}, self.jo: {1: "yes"}}
        self.merged()
        self.assertEqual(trip.answers, {self.jo: {1: "yes"}})

    def test_double_only_answer_moves(self):
        self.ok("PATCH", self.url, {"questions": [{"text": "Pasta?", "choices": ["yes", "no"]}]})
        self.join(self.walk, self.jw)
        self.office.record.trips[self.walk].answers = {self.jw: {1: "no"}}
        self.merged()
        self.assertEqual(self.office.record.trips[self.walk].answers, {self.jo: {1: "no"}})

    def test_register_marks(self):
        self.join(self.walk, self.jw)
        self.join(self.walk, self.jo)
        trip = self.office.record.trips[self.walk]
        trip.booking_of(self.jw).present = True
        trip.booking_of(self.jo).present = False
        self.merged()
        self.assertEqual([(b.member_id, b.present) for b in trip.going if b.member_id == self.jo], [(self.jo, False)])
        self.assertEqual(len(trip.going), 1)

    def test_past_and_cancelled_trips(self):
        past = self.trip(places=4, title="Past", starts_at="2027-04-10T08:00:00Z")
        self.join(past, self.jw)
        self.join(past, self.jo)
        self.join(self.walk, self.jw, guest="Gus")
        self.join(self.walk, self.ann)
        self.ok("POST", f"{self.url}/cancel", {})
        self.at("2027-04-20T08:00:00Z")
        self.merged()
        self.assertEqual(self.going(past), [self.jo])
        self.assertEqual(self.going(), [self.jo, self.ann])

    def test_other_trips_ids_everywhere(self):
        self.join(self.walk, self.jw)
        self.ok("PATCH", self.url, {"contacts": [1]})
        self.merged()
        export = self.ok("GET", "/export")
        self.assertEqual([m["id"] for m in export["members"]], [1, self.jo, self.ann, self.bo])
        self.assertNotIn("jo@work.example", json.dumps(export["trips"]))

    # ----- money ---------------------------------------------------------------------------------

    def test_costs_split_shared_and_deposits(self):
        self.join(self.walk, self.jw)
        self.join(self.walk, self.jo)
        self.join(self.walk, self.ann)
        c1 = self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": "10",
                                                   "split": [{"member_id": self.jw, "percent": 30},
                                                             {"member_id": self.jo, "percent": 20},
                                                             {"member_id": self.ann, "percent": 50}]},
                     who=1)["id"]
        c2 = self.ok("POST", f"{self.url}/costs", {"description": "Gas", "amount": "6",
                                                   "shared_by": [self.jw, self.jo, self.ann],
                                                   "paid_by": self.jw})["id"]
        trip = self.office.record.trips[self.walk]
        ledger = self.office.record.ledgers[self.walk]
        self.merged()
        costs = {c.id: c for c in ledger.costs}
        self.assertEqual(sorted((p["member_id"], p["percent"]) for p in costs[c1].split),
                         sorted([(self.ann, 50), (self.jo, 50)]))
        self.assertEqual(sorted(costs[c2].shared_by), sorted([self.jo, self.ann]))
        self.assertEqual(costs[c2].paid_by, self.jo)
        self.assertIsNotNone(trip)

    def test_deposits_keeper_counts(self):
        self.join(self.walk, self.jw)
        self.join(self.walk, self.jo)
        ledger = self.office.record.ledgers.setdefault(self.walk, __import__("club.ledger", fromlist=["Ledger"]).Ledger())
        ledger.deposits = {self.jw: {"amount_pence": 500, "held_by": self.jw},
                           self.jo: {"amount_pence": 300, "held_by": self.ann}}
        self.merged()
        self.assertEqual(ledger.deposits, {self.jo: {"amount_pence": 300, "held_by": self.ann}})

    def test_settled_accounts(self):
        for m in (self.jw, self.jo, self.ann, self.bo):
            self.join(self.walk, m)
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": "8", "paid_by": self.jw})
        self.ok("POST", f"{self.url}/costs", {"description": "Food", "amount": "4", "paid_by": self.ann})
        self.at(AFTER)
        self.ok("POST", f"{self.url}/settle")
        before = self.ok("GET", f"{self.url}/settlement")
        shares_before = {s["member_id"]: s for s in before["shares"]}
        self.merged()
        after = self.ok("GET", f"{self.url}/settlement")
        shares = {s["member_id"]: s for s in after["shares"]}
        self.assertNotIn(self.jw, shares)
        # one booking stays (the keeper's), but the sums of both entries are added
        for field in ("owes_pence", "paid_pence", "balance_pence"):
            self.assertEqual(shares[self.jo][field], shares_before[self.jo][field] + shares_before[self.jw][field])
        self.assertEqual(shares[self.ann], shares_before[self.ann])
        for p in after["payments"]:
            self.assertNotIn(self.jw, (p["from"], p["to"]))
        others = lambda ps: [p for p in ps if self.jw not in (p["from"], p["to"]) and self.jo not in (p["from"], p["to"])]
        self.assertEqual(others(after["payments"]), others(before["payments"]))
        self.assertEqual(sum(s["balance_pence"] for s in after["shares"]), 0)

    def test_settled_payments_of_the_double_go_to_the_keeper_and_paid_stays(self):
        for m in (self.jw, self.ann):
            self.join(self.walk, m)
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": "8", "paid_by": self.ann})
        self.at(AFTER)
        self.ok("POST", f"{self.url}/settle")
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.ann}, who=self.jw)
        self.merged()
        [payment] = self.ok("GET", f"{self.url}/settlement")["payments"]
        self.assertEqual((payment["from"], payment["to"], payment["paid"]), (self.jo, self.ann, True))
        self.assertEqual(payment["from_name"], "Jo Smith")

    def test_payment_between_the_two_is_gone(self):
        for m in (self.jw, self.jo):
            self.join(self.walk, m)
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": "8", "paid_by": self.jw})
        self.at(AFTER)
        self.ok("POST", f"{self.url}/settle")
        self.assertEqual(len(self.ok("GET", f"{self.url}/settlement")["payments"]), 1)
        self.merged()
        after = self.ok("GET", f"{self.url}/settlement")
        self.assertEqual(after["payments"], [])
        self.assertEqual(len(after["shares"]), 1)
        self.assertEqual(after["shares"][0]["balance_pence"], 0)

    def test_unsettled_costs_follow_the_keeper(self):
        for m in (self.jw, self.ann):
            self.join(self.walk, m)
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": "8", "paid_by": self.jw})
        self.merged()
        shares = {s["member_id"]: s for s in self.ok("GET", f"{self.url}/settlement")["shares"]}
        self.assertEqual(shares[self.jo]["paid_pence"], 800)

    # ----- other keepings -------------------------------------------------------------------------

    def test_feedback_keeper_counts(self):
        self.join(self.walk, self.jw)
        self.join(self.walk, self.jo)
        trip = self.office.record.trips[self.walk]
        trip.feedback = [{"member_id": self.jw, "stars": 1, "comment": "no", "at": "2027-05-02T08:00:00Z"},
                         {"member_id": self.jo, "stars": 5, "comment": "yes", "at": "2027-05-02T09:00:00Z"}]
        self.merged()
        self.assertEqual([(f["member_id"], f["stars"]) for f in trip.feedback], [(self.jo, 5)])

    def test_feedback_only_double_moves(self):
        self.join(self.walk, self.jw)
        trip = self.office.record.trips[self.walk]
        trip.feedback = [{"member_id": self.jw, "stars": 4, "comment": "", "at": "2027-05-02T08:00:00Z"}]
        self.merged()
        self.assertEqual(trip.feedback[0]["member_id"], self.jo)
        self.at(AFTER)
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}/feedback", who=self.jo)["mine"]["stars"], 4)

    def test_messages_and_old_positions_and_contacts(self):
        self.join(self.walk, self.jw)
        self.ok("POST", f"{self.url}/messages", {"text": "hello"})
        trip = self.office.record.trips[self.walk]
        trip.messages[0]["from_id"] = self.jw
        trip.contacts = [1, self.jw]
        trip.created_by = self.jw
        self.office.record.old_waiting_positions[f"{self.walk}:{self.jw}"] = 2
        self.merged()
        self.assertEqual(trip.messages[0]["from_id"], self.jo)
        self.assertEqual(trip.contacts, [1, self.jo])
        self.assertEqual(trip.created_by, self.jo)
        self.assertEqual(self.office.record.old_waiting_positions, {f"{self.walk}:{self.jo}": 2})

    def test_state_saved(self):
        self.join(self.walk, self.jw)
        self.merged()
        self.open()
        self.assertNotIn(self.jw, self.office.record.members)
        self.assertEqual(self.going(), [self.jo])
