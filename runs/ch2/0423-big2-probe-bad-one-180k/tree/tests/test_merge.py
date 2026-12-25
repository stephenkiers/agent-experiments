"""The same person in the club twice."""

import unittest

from support import AFTER, NOW, START, ClubTest


class MergeTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.jo, self.work, self.ann, self.bob = self.members("Jo Kay", "Work Kay", "Ann Lee", "Bob Ray")
        self.walk = self.trip(places=10)

    def merge(self, double, into, who=1):
        return self.ok("POST", f"/members/{double}/merge", {"into": into}, who=who)

    def test_refusals(self):
        self.refused(403, "POST", f"/members/{self.work}/merge", {"into": self.jo}, who=self.ann)
        self.refused(400, "POST", f"/members/{self.work}/merge", {})
        for bad in ("2", 2.5, True, None, [2]):
            self.refused(400, "POST", f"/members/{self.work}/merge", {"into": bad})
        self.refused(400, "POST", f"/members/{self.work}/merge", {"into": self.work})
        self.refused(404, "POST", "/members/99/merge", {"into": self.jo})
        self.refused(404, "POST", f"/members/{self.work}/merge", {"into": 99})

    def test_caller_is_the_double(self):
        boss2 = self.member("Org Kay", organiser=True)
        self.refused(409, "POST", f"/members/{boss2}/merge", {"into": self.jo}, who=boss2)
        self.assertEqual(self.standing(self.walk, self.jo)["status"], "none")

    def test_removed_member_is_404(self):
        self.ok("DELETE", f"/members/{self.work}")
        self.refused(404, "POST", f"/members/{self.work}/merge", {"into": self.jo})
        self.refused(404, "POST", f"/members/{self.jo}/merge", {"into": self.work})

    def test_bookings_move_with_guest(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.work, guest="Gus")
        self.join(self.walk, self.bob)
        self.merge(self.work, self.jo)
        view = self.ok("GET", f"/trips/{self.walk}")
        self.assertEqual([item["member_id"] for item in view["going"]], [self.ann, self.jo, self.bob])
        self.assertEqual(self.standing(self.walk, self.jo)["status"], "going")
        self.assertEqual(self.mails("moved") + self.mails("dropped"), [])

    def test_double_gone_and_address_reusable(self):
        self.merge(self.work, self.jo)
        status, _ = self.call("GET", "/trips", who="work@example.org")
        self.assertEqual(status, 401)
        again = self.ok("POST", "/members", {"email": "work@example.org", "name": "New Work", "phone": "1",
                                              "organiser": False})
        self.assertEqual(self.call("GET", "/trips", who="work@example.org")[0], 200)
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}", who="work@example.org")["me"]["status"], "none")

    def test_details_filled_not_replaced(self):
        self.ok("PATCH", f"/members/{self.jo}", {"phone": ""})
        self.ok("PATCH", f"/members/{self.work}", {"phone": "0123", "known_as": "Jojo", "timezone": "Asia/Tokyo"})
        self.merge(self.work, self.jo)
        me = self.ok("GET", "/me", who=self.jo)
        self.assertEqual(me["name"], "Jo Kay")
        self.assertEqual(me["email"], "jo@example.org")
        self.assertEqual(me["phone"], "0123")
        self.assertEqual(me["known_as"], "Jojo")
        self.assertEqual(me["timezone"], "Asia/Tokyo")
        self.assertFalse(me["organiser"])

    def test_keeper_details_win(self):
        self.ok("PATCH", f"/members/{self.jo}", {"phone": "111", "known_as": "J"})
        self.ok("PATCH", f"/members/{self.work}", {"phone": "222", "known_as": "Jojo"})
        self.merge(self.work, self.jo)
        me = self.ok("GET", "/me", who=self.jo)
        self.assertEqual((me["phone"], me["known_as"]), ("111", "J"))

    def test_both_going_keeper_stays_and_place_passes_on(self):
        small = self.trip(places=2, title="Small")
        self.join(small, self.jo)
        self.join(small, self.work)
        self.join(small, self.ann)
        self.assertEqual(self.standing(small, self.ann)["status"], "waiting")
        self.merge(self.work, self.jo)
        self.assertEqual(self.standing(small, self.ann)["status"], "going")
        self.assertEqual(self.mailed("moved"), ["ann"])
        self.assertEqual(self.mails("dropout_alert"), [])
        self.assertEqual(self.standing(small, self.jo)["status"], "going")

    def test_going_one_stays(self):
        small = self.trip(places=1, title="Small")
        self.join(small, self.work)
        self.join(small, self.jo)
        self.assertEqual(self.standing(small, self.jo)["status"], "waiting")
        self.merge(self.work, self.jo)
        self.assertEqual(self.standing(small, self.jo)["status"], "going")
        view = self.ok("GET", f"/trips/{small}")
        self.assertEqual(len(view["going"]) + len(view["waiting"]), 1)

    def test_let_go_booking_frees_what_it_took(self):
        self.join(self.walk, self.jo)
        self.join(self.walk, self.work)
        self.ok("PATCH", f"/trips/{self.walk}", {"kit": [{"name": "Tent", "count": 2}]})
        self.merge(self.work, self.jo)
        view = self.ok("GET", f"/trips/{self.walk}")
        self.assertEqual([item["member_id"] for item in view["going"]], [self.jo])

    def test_log_names_keeper(self):
        self.merge(self.work, self.jo)
        entry = self.ok("GET", "/log")["log"][-1]
        self.assertEqual((entry["action"], entry["member"]), ("merged members", "jo@example.org"))

    def test_no_mail_to_either(self):
        self.join(self.walk, self.work)
        before = len(self.mails())
        self.merge(self.work, self.jo)
        new = [m["to"] for m in self.mails()[before:]]
        self.assertNotIn("jo@example.org", new)
        self.assertNotIn("work@example.org", new)

    def test_cost_split_adds_and_shared_by_names_once(self):
        self.join(self.walk, self.jo)
        self.join(self.walk, self.work)
        self.join(self.walk, self.ann)
        url = f"/trips/{self.walk}/costs"
        self.ok("POST", url, {"description": "Taxi", "amount": "10", "paid_by": self.work,
                              "split": [{"member_id": self.jo, "percent": 30},
                                        {"member_id": self.work, "percent": 20},
                                        {"member_id": self.ann, "percent": 50}]})
        self.merge(self.work, self.jo)
        cost = self.ok("GET", url)["costs"][0]
        self.assertEqual(cost["paid_by"], self.jo)
        self.assertEqual(sorted((p["member_id"], p["percent"]) for p in cost["split"]),
                         sorted([(self.jo, 50), (self.ann, 50)]))

    def test_settled_accounts(self):
        self.join(self.walk, self.jo)
        self.join(self.walk, self.work)
        self.join(self.walk, self.ann)
        url = f"/trips/{self.walk}/costs"
        self.ok("POST", url, {"description": "Fuel", "amount": "30", "paid_by": self.work})
        self.ok("POST", url, {"description": "Tea", "amount": "3", "paid_by": self.ann})
        self.set_time(AFTER)
        self.ok("POST", f"/trips/{self.walk}/settle", {})
        self.merge(self.work, self.jo)
        sheet = self.ok("GET", f"/trips/{self.walk}/settlement")
        ids = [share["member_id"] for share in sheet["shares"]]
        self.assertEqual(sorted(ids), sorted([self.jo, self.ann]))
        self.assertEqual(sum(share["balance_pence"] for share in sheet["shares"]), 0)
        for line in sheet["payments"]:
            self.assertNotEqual(line["from"], line["to"])
        mine = self.ok("GET", "/me/accounts", who=self.jo)
        self.assertTrue(mine)


class MergeLoginTest(ClubTest):
    environ = {}

    def log_in(self, email):
        self.ok("POST", "/login/request", {"email": email}, who=None)
        token = self.mails("login")[-1]["body"].split("token=")[1].split()[0]
        return {"Authorization": "Bearer " + self.ok("POST", "/login", {"token": token}, who=None)["session"]}

    def test_sessions_end(self):
        boss = self.log_in("boss@example.org")
        work = self.ok("POST", "/members", {"email": "work@example.org", "name": "Work Kay", "phone": "1",
                                            "organiser": False}, who=None, headers=boss)["id"]
        jo = self.ok("POST", "/members", {"email": "jo@example.org", "name": "Jo Kay", "phone": "1",
                                          "organiser": False}, who=None, headers=boss)["id"]
        head = self.log_in("work@example.org")
        self.assertEqual(self.call("GET", "/trips", who=None, headers=head)[0], 200)
        self.ok("POST", f"/members/{work}/merge", {"into": jo}, who=None, headers=boss)
        self.assertEqual(self.call("GET", "/trips", who=None, headers=head)[0], 401)
        self.ok("POST", "/login/request", {"email": "work@example.org"}, who=None)


if __name__ == "__main__":
    unittest.main()
