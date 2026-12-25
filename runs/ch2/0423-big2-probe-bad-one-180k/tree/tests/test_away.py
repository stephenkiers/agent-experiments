"""Times away."""

import json
import unittest

from support import NOW, START, ClubTest

MAY = [{"from": "2027-05-01", "to": "2027-05-14"}]


class AwayTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.walk = self.trip(places=1)
        self.june = self.trip(places=5, starts_at="2027-06-05T08:00:00Z", title="June")
        self.url = f"/trips/{self.walk}"

    def away(self, rows, who=None):
        return self.ok("PUT", "/me/away", {"away": rows}, **({"who": who} if who else {}))

    def listed(self, trip, who=1):
        return next(t for t in self.ok("GET", "/trips", who=who)["trips"] if t["id"] == trip)

    def test_checks(self):
        bad = [None, "x", {}, [{"from": "2027-05-01"}], [{"to": "2027-05-01"}], [5], [None],
               [{"from": "2027-02-30", "to": "2027-03-01"}], [{"from": "1 May", "to": "2027-05-02"}],
               [{"from": "2027-05-03", "to": "2027-05-02"}], [{"from": 20270501, "to": "2027-05-02"}],
               [{"from": "2027-05-01", "to": "2027-05-02"}] * 21]
        self.away(MAY, self.ann)
        for rows in bad:
            status, reply = self.call("PUT", "/me/away", {"away": rows}, who=self.ann)
            self.assertEqual(status, 400, rows)
            self.assertIn("message", reply)
        self.refused(400, "PUT", "/me/away", {}, who=self.ann)
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["away"], MAY)
        self.away([{"from": "2027-05-01", "to": "2027-05-02"}] * 20, self.ann)
        self.away([{"from": "2027-05-02", "to": "2027-05-02"}], self.ann)

    def test_replace_and_clear_and_shape(self):
        reply = self.away(MAY, self.ann)
        self.assertEqual(reply, {"away": MAY, "going": []})
        self.away([{"from": "2027-07-01", "to": "2027-07-02"}], self.ann)
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["away"], [{"from": "2027-07-01", "to": "2027-07-02"}])
        self.assertEqual(self.away([], self.ann)["away"], [])
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["away"], [])

    def test_me_shows_only_what_is_not_over_sorted(self):
        self.away([{"from": "2027-06-01", "to": "2027-06-09"}, {"from": "2027-03-01", "to": "2027-03-31"},
                   {"from": "2027-04-01", "to": "2027-04-01"}, {"from": "2027-06-01", "to": "2027-06-02"},
                   {"from": "2027-03-30", "to": "2027-04-02"}], self.ann)
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["away"],
                         [{"from": "2027-03-30", "to": "2027-04-02"}, {"from": "2027-04-01", "to": "2027-04-01"},
                          {"from": "2027-06-01", "to": "2027-06-02"}, {"from": "2027-06-01", "to": "2027-06-09"}])
        self.at("2027-04-02T12:00:00Z")
        self.assertEqual(len(self.ok("GET", "/me", who=self.ann)["away"]), 3)
        self.at("2027-04-03T12:00:00Z")
        self.assertEqual(len(self.ok("GET", "/me", who=self.ann)["away"]), 2)

    def test_organiser_sets_for_others(self):
        self.refused(403, "PUT", f"/members/{self.bob}/away", {"away": MAY}, who=self.ann)
        self.refused(404, "PUT", "/members/99/away", {"away": MAY})
        self.refused(400, "PUT", f"/members/{self.bob}/away", {"away": "x"})
        self.assertEqual(self.ok("PUT", f"/members/{self.bob}/away", {"away": MAY})["away"], MAY)
        self.assertEqual(self.ok("GET", "/me", who=self.bob)["away"], MAY)
        self.ok("DELETE", f"/members/{self.cat}")
        self.refused(404, "PUT", f"/members/{self.cat}/away", {"away": MAY})

    def test_cannot_sign_up_or_wait(self):
        self.away(MAY, self.ann)
        status, reply = self.call("POST", self.url + "/signup", {}, who=self.ann)
        self.assertEqual(status, 409)
        self.assertIn("2027-05-01", reply["message"])
        self.assertIn("2027-05-14", reply["message"])
        self.join(self.walk, self.bob)
        self.refused(409, "POST", self.url + "/signup", {}, who=self.ann)   # not even to wait
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "none")
        self.join(self.june, self.ann)
        self.ok("POST", self.url + "/signups", {"people": [{"member_id": self.ann}]})  # an organiser may
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "waiting")

    def test_edges_and_many_days(self):
        long_trip = self.ok("POST", "/trips", {"title": "Long", "starts_at": "2027-08-10T08:00:00Z", "places": 5,
                                               "days": 3})["id"]
        self.away([{"from": "2027-08-12", "to": "2027-08-20"}], self.ann)
        self.refused(409, "POST", f"/trips/{long_trip}/signup", {}, who=self.ann)
        self.away([{"from": "2027-08-13", "to": "2027-08-20"}], self.ann)
        self.join(long_trip, self.ann)
        self.away([{"from": "2027-08-01", "to": "2027-08-10"}], self.bob)
        self.refused(409, "POST", f"/trips/{long_trip}/signup", {}, who=self.bob)

    def test_the_members_own_calendar(self):
        late = self.trip(places=5, starts_at="2027-05-01T20:00:00Z", title="Late")   # 2 May in Auckland
        self.ok("PATCH", "/me", {"timezone": "Pacific/Auckland"}, who=self.ann)
        self.away([{"from": "2027-05-02", "to": "2027-05-02"}], self.ann)
        self.refused(409, "POST", f"/trips/{late}/signup", {}, who=self.ann)
        self.away([{"from": "2027-05-01", "to": "2027-05-01"}], self.ann)
        self.assertEqual(self.join(late, self.ann)["status"], "going")
        self.away([{"from": "2027-05-01", "to": "2027-05-01"}], self.bob)
        self.refused(409, "POST", f"/trips/{late}/signup", {}, who=self.bob)

    def test_waiting_keeps_position_and_is_passed_by(self):
        self.join(self.walk, self.dan)
        for one in (self.ann, self.bob, self.cat):
            self.join(self.walk, one)
        self.away(MAY, self.ann)
        self.away(MAY, self.bob)
        self.assertEqual(self.standing(self.walk, self.ann), self.standing(self.walk, self.ann))
        self.assertEqual(self.standing(self.walk, self.ann)["position"], 1)
        self.leave(self.walk, self.dan)
        self.assertEqual(self.standing(self.walk, self.cat)["status"], "going")
        self.assertEqual([self.standing(self.walk, one)["position"] for one in (self.ann, self.bob)], [1, 2])
        self.assertEqual(self.mailed("moved"), ["cat"])

    def test_back_in_line_when_the_time_ends_or_goes(self):
        self.join(self.walk, self.dan)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.away(MAY, self.ann)
        self.leave(self.walk, self.dan)
        self.assertEqual(self.standing(self.walk, self.bob)["status"], "going")
        self.leave(self.walk, self.bob)
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "waiting")   # free but passed by
        self.away([], self.ann)
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "going")

    def test_moving_the_trip_out_of_it(self):
        self.join(self.walk, self.dan)
        self.join(self.walk, self.ann)
        self.away([{"from": "2027-05-01", "to": "2027-05-01"}], self.ann)
        self.leave(self.walk, self.dan)
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "waiting")
        self.ok("PATCH", self.url, {"starts_at": "2027-05-08T08:00:00Z"})
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "going")

    def test_a_place_held_stays(self):
        self.join(self.walk, self.dan)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.leave(self.walk, self.dan)
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "going")
        # going already: nobody loses a place
        reply = self.away(MAY, self.ann)
        self.assertEqual(reply["going"], [{"id": self.walk, "title": "Peak walk"}])
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "going")

    def test_going_list_to_come_not_cancelled_soonest_first(self):
        third = self.trip(places=5, starts_at="2027-05-05T08:00:00Z", title="Third")
        gone = self.trip(places=5, starts_at="2027-05-06T08:00:00Z", title="Gone")
        for one in (self.june, third, gone, self.walk):
            self.join(one, self.ann)
        self.ok("POST", f"/trips/{gone}/cancel", {})
        reply = self.away([{"from": "2027-05-01", "to": "2027-06-30"}], self.ann)
        self.assertEqual([row["title"] for row in reply["going"]], ["Peak walk", "Third", "June"])
        self.assertEqual(self.ok("PUT", f"/members/{self.ann}/away", {"away": []})["going"], [])
        self.assertEqual(self.ok("PUT", f"/members/{self.ann}/away", {"away": MAY})["going"][0]["id"], self.walk)

    def test_flags_in_views(self):
        self.away(MAY, self.ann)
        self.assertTrue(self.listed(self.walk, self.ann)["away"])
        self.assertFalse(self.listed(self.june, self.ann)["away"])
        self.assertFalse(self.listed(self.walk, self.bob)["away"])
        self.assertTrue(self.ok("GET", self.url, who=self.ann)["away"])
        self.assertFalse(self.ok("GET", self.url, who=self.bob)["away"])
        ids = [t["id"] for t in self.ok("GET", "/trips?for_me=1", who=self.ann)["trips"]]
        self.assertEqual(ids, [self.june])
        ids = [t["id"] for t in self.ok("GET", "/trips?for_me=1", who=self.bob)["trips"]]
        self.assertEqual(ids, [self.walk, self.june])
        self.ok("POST", self.url + "/signups", {"people": [{"member_id": self.ann}]})
        ids = [t["id"] for t in self.ok("GET", "/trips?for_me=1", who=self.ann)["trips"]]
        self.assertEqual(ids, [self.walk, self.june])
        mine = {t["id"]: t["away"] for t in self.ok("GET", "/me/trips", who=self.ann)["trips"]}
        self.assertEqual(mine, {self.walk: True})
        self.join(self.june, self.ann)
        mine = {t["id"]: t["away"] for t in self.ok("GET", "/me/trips", who=self.ann)["trips"]}
        self.assertEqual(mine, {self.walk: True, self.june: False})

    def test_waiting_list_shows_it_to_organisers(self):
        self.join(self.walk, self.dan)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)
        self.away(MAY, self.cat)
        rows = self.ok("GET", self.url + "/waiting")["waiting"]
        self.assertEqual([(r["member_id"], r["away"]) for r in rows], [(self.bob, False), (self.cat, True)])
        self.refused(403, "GET", self.url + "/waiting", who=self.bob)

    def test_log_and_mail(self):
        before = len(self.ok("GET", "/log")["log"])
        self.away(MAY, self.ann)
        self.away(MAY, self.ann)
        self.ok("PUT", f"/members/{self.bob}/away", {"away": MAY})
        self.call("PUT", "/me/away", {"away": "x"}, who=self.ann)
        entries = self.ok("GET", "/log")["log"][before:]
        self.assertEqual(len(entries), 2)
        self.assertTrue(entries[0]["own"])
        self.assertFalse(entries[1]["own"])
        for entry in entries:
            self.assertNotIn("2027-05", json.dumps(entry))
        self.assertEqual(self.mails(), [])

    def test_merge_and_forget(self):
        self.away(MAY, self.ann)
        self.away([{"from": "2027-07-01", "to": "2027-07-02"}], self.bob)
        self.ok("POST", f"/members/{self.bob}/merge", {"into": self.ann})
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["away"],
                         MAY + [{"from": "2027-07-01", "to": "2027-07-02"}])
        self.away(MAY, self.cat)
        self.ok("DELETE", f"/members/{self.cat}")
        self.ok("POST", f"/members/{self.cat}/forget", {})
        member = next(m for m in self.ok("GET", "/export")["members"] if m["id"] == self.cat)
        self.assertEqual(member["away"], [])

    def test_export_and_old_export(self):
        self.away(MAY, self.ann)
        data = self.ok("GET", "/export")
        self.assertEqual(next(m for m in data["members"] if m["id"] == self.ann)["away"], MAY)
        data.pop("exported_at")
        for item in data["members"]:
            item.pop("away")
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(source))
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["away"], [])
        self.away(MAY, self.ann)
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["away"], MAY)


if __name__ == "__main__":
    unittest.main()
