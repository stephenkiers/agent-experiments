import json

from support import ClubTest


class DepositDate(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy, self.dan = self.members("Ann Lee", "Bob Ray", "Cy Dee", "Dan Fox")
        self.walk = self.trip(places=3)
        self.url = f"/trips/{self.walk}"
        self.ok("PATCH", self.url, {"deposit": "10", "deposit_by": "2027-04-10"})
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Zed")
        self.join(self.walk, self.cy)   # waiting

    def pay(self, member, amount, holder=1):
        return self.ok("POST", f"{self.url}/deposits", {"member_id": member, "held_by": holder, "amount": amount})

    def deposits(self, who=1):
        return self.ok("GET", f"{self.url}/deposits", who=who)

    def test_field_and_validation(self):
        self.assertEqual(self.ok("GET", self.url)["deposit_by"], "2027-04-10")
        self.assertEqual(self.ok("GET", "/trips")["trips"][0]["deposit_by"], "2027-04-10")
        for bad in ("2027-02-30", "soon", 5, True, "2027-4-1", [], "2027-04-10T00:00:00Z"):
            status, reply = self.call("PATCH", self.url, {"deposit_by": bad})
            self.assertEqual(status, 400, bad)
            self.assertTrue(reply["message"])
            self.refused(400, "POST", "/trips", {"title": "T", "starts_at": "2027-06-01T08:00:00Z", "places": 3,
                                                  "deposit_by": bad})
        made = self.ok("POST", "/trips", {"title": "T", "starts_at": "2027-06-01T08:00:00Z", "places": 3,
                                          "deposit_by": "2027-05-01"})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{made}")["deposit_by"], "2027-05-01")
        self.ok("PATCH", self.url, {"deposit_by": None})
        self.assertIsNone(self.ok("GET", self.url)["deposit_by"])
        self.assertIsNone(self.ok("GET", f"/trips/{self.trip()}")["deposit_by"])

    def test_not_copied(self):
        copy = self.ok("POST", f"{self.url}/copy", {"starts_at": "2027-09-01T08:00:00Z", "with": ["arrangements"], "dates": False})["id"]
        self.assertIsNone(self.ok("GET", f"/trips/{copy}")["deposit_by"])

    def test_late_mails_once(self):
        self.pay(self.ann, "4")
        self.at("2027-04-10T22:00:00Z")           # still the 10th in London
        self.assertEqual(self.mailed("deposit_late"), [])
        self.at("2027-04-10T23:00:00Z")           # the 11th
        self.assertEqual(sorted(self.mailed("deposit_late")), ["ann", "bob"])
        ann = [m for m in self.mails("deposit_late") if m["to"] == "ann@example.org"][0]
        bob = [m for m in self.mails("deposit_late") if m["to"] == "bob@example.org"][0]
        self.assertIn("£6.00", ann["body"])
        self.assertIn("£20.00", bob["body"])      # a guest: twice
        contacts = self.mails("deposit_late_contacts")
        self.assertEqual(len(contacts), 2)
        self.assertTrue(all(m["to"] == "boss@example.org" for m in contacts))
        self.assertTrue(any("Ann Lee" in m["body"] and "£6.00" in m["body"] for m in contacts))
        self.assertTrue(any("Bob Ray" in m["body"] for m in contacts))
        self.assertNotIn("example.org", ann["body"])
        self.at("2027-04-12T10:00:00Z")
        self.assertEqual(len(self.mails("deposit_late")), 2)
        self.assertEqual(len(self.mails("deposit_late_contacts")), 2)

    def test_paid_in_full_is_not_written_to_and_raise_does_not_repeat(self):
        self.pay(self.ann, "10")
        self.pay(self.bob, "5")
        self.at("2027-04-11T12:00:00Z")
        self.assertEqual(self.mailed("deposit_late"), ["bob"])
        self.ok("PATCH", self.url, {"deposit": "50"})        # ann is now short, but is written about once only
        self.at("2027-04-12T12:00:00Z")
        self.assertEqual(sorted(self.mailed("deposit_late")), ["ann", "bob"])   # ann not told before: told now
        self.ok("PATCH", self.url, {"deposit": "90"})
        self.at("2027-04-13T12:00:00Z")
        self.assertEqual(len(self.mails("deposit_late")), 2)

    def test_place_after_the_day_is_mailed_at_once(self):
        self.pay(self.ann, "10")
        self.pay(self.bob, "20")
        self.at("2027-04-11T12:00:00Z")
        self.assertEqual(self.mails("deposit_late"), [])
        self.leave(self.walk, self.bob)       # cy gets the place
        self.assertEqual(self.mailed("deposit_late"), ["cy"])
        self.assertEqual(len(self.mails("deposit_late_contacts")), 1)

    def test_waiting_get_nothing_and_a_full_deposit_on_arrival_none(self):
        self.pay(self.cy, "10")
        self.pay(self.ann, "10")
        self.pay(self.bob, "20")
        self.at("2027-04-11T12:00:00Z")
        self.assertEqual(self.mails("deposit_late"), [])
        self.leave(self.walk, self.bob)
        self.assertEqual(self.mails("deposit_late"), [])     # cy paid in full

    def test_new_date_starts_afresh(self):
        self.at("2027-04-11T12:00:00Z")
        self.assertEqual(len(self.mails("deposit_late")), 2)
        self.ok("PATCH", self.url, {"deposit_by": "2027-04-20"})
        self.at("2027-04-15T12:00:00Z")
        self.assertEqual(len(self.mails("deposit_late")), 2)
        self.pay(self.ann, "10")
        self.at("2027-04-21T12:00:00Z")
        self.assertEqual(sorted(self.mailed("deposit_late")), ["ann", "bob", "bob"])
        self.assertEqual(len(self.mails("deposit_late_contacts")), 3)
        self.ok("PATCH", self.url, {"deposit_by": "2027-04-20"})   # same date: no new round
        self.at("2027-04-22T12:00:00Z")
        self.assertEqual(len(self.mails("deposit_late")), 3)

    def test_member_zone(self):
        self.ok("PATCH", "/me", {"timezone": "Pacific/Auckland"}, who=self.ann)
        self.at("2027-04-10T12:30:00Z")           # the 11th in Auckland; the 10th in London
        self.assertEqual(self.mailed("deposit_late"), ["ann"])

    def test_nothing_without_deposit_or_when_cancelled_or_started(self):
        self.ok("PATCH", self.url, {"deposit": None})
        self.at("2027-04-11T12:00:00Z")
        self.assertEqual(self.mails("deposit_late"), [])
        self.ok("POST", f"{self.url}/cancel")
        self.ok("PATCH", self.url, {"deposit": 10})
        self.at("2027-04-12T12:00:00Z")
        self.assertEqual(self.mails("deposit_late"), [])
        self.ok("POST", f"{self.url}/restore")          # restored after the day: the mails go now
        self.assertEqual(sorted(self.mailed("deposit_late")), ["ann", "bob"])
        second = self.trip(places=2)
        self.join(second, self.dan)
        self.ok("PATCH", f"/trips/{second}", {"deposit": 10, "deposit_by": "2027-04-12"})
        self.at("2027-05-01T09:00:00Z")            # started
        self.assertEqual(len(self.mails("deposit_late")), 2)

    def test_late_flags(self):
        self.pay(self.ann, "10")
        self.assertEqual([row["late"] for row in self.deposits()["deposits"]], [False, False])
        self.at("2027-04-11T12:00:00Z")
        self.assertEqual([row["late"] for row in self.deposits()["deposits"]], [False, True])
        own = self.deposits(self.bob)
        self.assertEqual((own["late"], own["deposit_by"], own["due_pence"], own["paid_pence"]),
                         (True, "2027-04-10", 2000, 0))
        self.assertFalse(self.deposits(self.ann)["late"])
        self.pay(self.bob, "20")
        self.assertFalse(self.deposits(self.bob)["late"])
        self.pay(self.cy, "1")
        rows = self.deposits()["deposits"]
        self.assertEqual([(r["member_id"], r["late"]) for r in rows][-1], (self.cy, False))   # waiting

    def test_my_trips_missing(self):
        mine = lambda who: self.ok("GET", "/me/trips", who=who)["trips"][0]["deposit_missing_pence"]
        self.assertEqual((mine(self.ann), mine(self.bob), mine(self.cy)), (1000, 2000, 0))
        self.pay(self.ann, "4")
        self.pay(self.bob, "50")
        self.assertEqual((mine(self.ann), mine(self.bob)), (600, 0))
        self.ok("PATCH", self.url, {"deposit": None})
        self.assertEqual(mine(self.ann), 0)

    def test_nobody_loses_a_place(self):
        self.at("2027-04-11T12:00:00Z")
        trip = self.ok("GET", self.url)
        self.assertEqual([b["member_id"] for b in trip["going"]], [self.ann, self.bob])

    def test_export_and_old_export(self):
        self.at("2027-04-11T12:00:00Z")
        export = self.ok("GET", "/export")
        self.assertEqual(export["trips"][0]["deposit_by"], "2027-04-10")
        self.assertEqual(sorted(export["trips"][0]["deposit_told"]), [self.ann, self.bob])
        (self.data / "state.json").unlink()
        (self.data / "again.json").write_text(json.dumps(export))
        self.open(IMPORT_FILE=str(self.data / "again.json"))
        self.at("2027-04-12T12:00:00Z")
        self.assertEqual(len(self.mails("deposit_late")), 2)    # not written to twice
        del export["trips"][0]["deposit_by"]
        del export["trips"][0]["deposit_told"]
        (self.data / "state.json").unlink()
        (self.data / "old.json").write_text(json.dumps(export))
        self.open(IMPORT_FILE=str(self.data / "old.json"))
        self.assertIsNone(self.ok("GET", self.url)["deposit_by"])
