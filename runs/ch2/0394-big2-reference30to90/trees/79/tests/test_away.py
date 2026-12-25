"""Times away: `PUT /me/away`, `PUT /members/{id}/away`, and what being away does to trips."""

import json
import unittest

from support import ClubTest, START

MAY = [{"from": "2027-05-01", "to": "2027-05-14"}]


class AwayTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Fox", "Cat Day")

    def away(self, member, periods, **kwargs):
        return self.ok("PUT", "/me/away", {"away": periods}, who=member, **kwargs)

    # ----- setting them ------------------------------------------------------------------------

    def test_set_replace_and_clear_with_the_not_over_ones_in_order(self):
        reply = self.away(self.ann, [{"from": "2027-09-01", "to": "2027-09-02"}, {"from": "2027-05-01", "to": "2027-05-14"},
                                     {"from": "2027-05-01", "to": "2027-05-03"},
                                     {"from": "2027-01-01", "to": "2027-03-31"}])
        self.assertEqual(reply["going"], [])
        expected = [{"from": "2027-05-01", "to": "2027-05-03"}, {"from": "2027-05-01", "to": "2027-05-14"},
                    {"from": "2027-09-01", "to": "2027-09-02"}]
        self.assertEqual(reply["away"], expected)  # the one that ended before 1 April is not shown
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["away"], expected)
        self.away(self.ann, MAY)
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["away"], MAY)
        self.away(self.ann, [])
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["away"], [])

    def test_a_time_away_over_today_is_dropped_but_today_is_not(self):
        self.away(self.ann, [{"from": "2027-03-01", "to": "2027-03-31"}, {"from": "2027-03-01", "to": "2027-04-01"}])
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["away"], [{"from": "2027-03-01", "to": "2027-04-01"}])
        self.at("2027-04-02T00:30:00Z")
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["away"], [])

    def test_up_to_twenty_which_may_overlap(self):
        self.away(self.ann, [{"from": "2027-05-01", "to": "2027-05-14"}] * 20)
        self.refused(400, "PUT", "/me/away", {"away": MAY * 21}, who=self.ann)

    def test_bad_requests_are_refused_and_change_nothing(self):
        self.away(self.ann, MAY)
        bad = [None, "x", {}, [1], [{"from": "2027-05-01"}], [{"from": "2027-02-30", "to": "2027-03-01"}],
               [{"from": "2027-05-01", "to": "May"}], [{"from": "2027-5-1", "to": "2027-05-02"}],
               [{"from": "2027-05-02", "to": "2027-05-01"}], [{"from": 20270501, "to": "2027-05-02"}],
               [{"from": "2027-05-01", "to": "2027-05-02"}, {"from": "2027-05-09", "to": "2027-05-08"}]]
        for periods in bad:
            with self.subTest(periods=periods):
                body = {} if periods is None else {"away": periods}
                self.assertTrue(self.refused(400, "PUT", "/me/away", body, who=self.ann))
                self.assertEqual(self.ok("GET", "/me", who=self.ann)["away"], MAY)

    def test_one_day_trips_end_dates_are_included(self):
        self.away(self.ann, [{"from": "2027-05-01", "to": "2027-05-01"}])
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["away"], [{"from": "2027-05-01", "to": "2027-05-01"}])

    def test_login_is_needed(self):
        self.assertEqual(self.call("PUT", "/me/away", {"away": []}, who=None)[0], 401)

    def test_an_organiser_sets_another_members(self):
        reply = self.ok("PUT", f"/members/{self.ann}/away", {"away": MAY})
        self.assertEqual(reply["away"], MAY)
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["away"], MAY)

    def test_members_cannot_set_anothers_and_unknown_or_removed_ones_are_not_found(self):
        self.refused(403, "PUT", f"/members/{self.bob}/away", {"away": MAY}, who=self.ann)
        self.refused(403, "PUT", f"/members/{self.ann}/away", {"away": MAY}, who=self.ann)
        self.refused(404, "PUT", "/members/99/away", {"away": MAY})
        self.ok("DELETE", f"/members/{self.cat}")
        self.refused(404, "PUT", f"/members/{self.cat}/away", {"away": MAY})
        self.refused(400, "PUT", f"/members/{self.ann}/away", {"away": "no"})

    # ----- which trips fall in a time away ------------------------------------------------------

    def test_a_trip_falls_in_it_when_it_shares_a_day(self):
        before = self.trip(starts_at="2027-04-30T08:00:00Z")
        first = self.trip(starts_at="2027-05-01T08:00:00Z")
        last = self.trip(starts_at="2027-05-14T08:00:00Z")
        after = self.trip(starts_at="2027-05-15T08:00:00Z")
        long_one = self.ok("POST", "/trips", {"title": "Long", "starts_at": "2027-04-28T08:00:00Z", "places": 5,
                                              "days": 4})["id"]
        self.away(self.ann, MAY)
        flags = {t["id"]: t["away"] for t in self.ok("GET", "/trips", who=self.ann)["trips"]}
        self.assertEqual(flags, {before: False, first: True, last: True, after: False, long_one: True})
        self.assertTrue(self.ok("GET", f"/trips/{first}", who=self.ann)["away"])
        self.assertFalse(self.ok("GET", f"/trips/{first}", who=self.bob)["away"])

    def test_it_goes_by_the_members_calendar(self):
        self.ok("PATCH", "/me", {"timezone": "Pacific/Auckland"}, who=self.bob)
        walk = self.trip(starts_at="2027-05-01T14:00:00Z")  # 2 May in Auckland, 1 May in London
        self.away(self.ann, [{"from": "2027-05-02", "to": "2027-05-02"}])
        self.away(self.bob, [{"from": "2027-05-02", "to": "2027-05-02"}])
        self.assertFalse(self.ok("GET", f"/trips/{walk}", who=self.ann)["away"])
        self.assertTrue(self.ok("GET", f"/trips/{walk}", who=self.bob)["away"])

    # ----- signing up ---------------------------------------------------------------------------

    def test_cannot_sign_up_even_to_wait(self):
        walk = self.trip(places=1)
        self.join(walk, self.bob)
        self.away(self.ann, MAY)
        message = self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=self.ann)
        self.assertIn("2027-05-01", message)
        self.assertIn("2027-05-14", message)
        self.assertEqual(self.standing(walk, self.ann), {"status": "none"})
        self.refused(409, "POST", f"/trips/{walk}/signup", {"guest_name": "Pat"}, who=self.ann)

    def test_an_organiser_may_sign_them_up(self):
        walk = self.trip(places=1)
        self.away(self.ann, MAY)
        self.assertEqual(self.ok("POST", f"/trips/{walk}/signup", {"member_id": self.ann})["status"], "going")

    def test_a_trip_outside_the_time_away_is_fine(self):
        walk = self.trip(starts_at="2027-06-01T08:00:00Z")
        self.away(self.ann, MAY)
        self.assertEqual(self.join(walk, self.ann)["status"], "going")

    def test_cannot_change_to_a_trip_in_the_time_away(self):
        june = self.trip(starts_at="2027-06-01T08:00:00Z")
        may = self.trip()
        self.join(june, self.ann)
        self.away(self.ann, MAY)
        self.refused(409, "POST", f"/trips/{june}/transfer", {"to": may}, who=self.ann)
        self.assertEqual(self.standing(june, self.ann), {"status": "going"})

    def test_those_going_keep_their_place_and_are_told_so(self):
        walk, june = self.trip(title="Peak"), self.trip(starts_at="2027-06-01T08:00:00Z")
        later = self.trip(starts_at="2027-05-10T08:00:00Z", title="Later")
        for trip in (walk, june, later):
            self.join(trip, self.ann)
        reply = self.away(self.ann, MAY)
        self.assertEqual(reply["going"], [{"id": walk, "title": "Peak"}, {"id": later, "title": "Later"}])
        self.assertEqual(self.standing(walk, self.ann), {"status": "going"})
        self.ok("POST", f"/trips/{later}/cancel")
        reply = self.ok("PUT", f"/members/{self.ann}/away", {"away": MAY})
        self.assertEqual(reply["going"], [{"id": walk, "title": "Peak"}])
        self.assertEqual(self.away(self.ann, [])["going"], [])

    def test_going_leaves_out_trips_that_have_started(self):
        walk = self.trip()
        self.join(walk, self.ann)
        self.at("2027-05-01T09:00:00Z")
        self.assertEqual(self.away(self.ann, MAY)["going"], [])

    def test_my_trips_and_the_listings_say_who_is_away(self):
        walk, june = self.trip(), self.trip(starts_at="2027-06-01T08:00:00Z")
        self.join(walk, self.ann)
        self.join(june, self.ann)
        self.away(self.ann, MAY)
        mine = {t["id"]: t["away"] for t in self.ok("GET", "/me/trips", who=self.ann)["trips"]}
        self.assertEqual(mine, {walk: True, june: False})

    def test_for_me_leaves_out_trips_in_the_time_away_unless_booked(self):
        walk, other, june = self.trip(), self.trip(title="Other"), self.trip(starts_at="2027-06-01T08:00:00Z")
        self.join(walk, self.ann)
        self.away(self.ann, MAY)
        ids = [t["id"] for t in self.ok("GET", "/trips?for_me=1", who=self.ann)["trips"]]
        self.assertEqual(ids, [walk, june])
        ids = [t["id"] for t in self.ok("GET", "/trips", who=self.ann)["trips"]]
        self.assertEqual(ids, [walk, other, june])
        ids = [t["id"] for t in self.ok("GET", "/trips?for_me=1", who=self.bob)["trips"]]
        self.assertEqual(ids, [walk, other, june])

    # ----- the waiting list ----------------------------------------------------------------------

    def waiting_walk(self):
        """A trip of one place, held by Dan; Ann, Bob and Cat wait in that order."""
        self.dan = self.member("Dan Poe")
        walk = self.trip(places=1)
        for member in (self.dan, self.ann, self.bob, self.cat):
            self.join(walk, member)
        return walk

    def test_a_free_place_passes_by_someone_away_who_keeps_their_position(self):
        walk = self.waiting_walk()
        self.away(self.ann, MAY)
        self.leave(walk, self.dan)
        self.assertEqual(self.standing(walk, self.bob), {"status": "going"})
        self.assertEqual(self.standing(walk, self.ann), {"status": "waiting", "position": 1})
        self.assertEqual(self.standing(walk, self.cat), {"status": "waiting", "position": 2})
        self.assertEqual(self.mailed("moved"), ["bob"])

    def test_back_in_line_as_soon_as_the_trip_is_not_in_the_time_away(self):
        walk = self.waiting_walk()
        self.away(self.ann, MAY)
        self.away(self.bob, MAY)
        self.leave(walk, self.dan)
        self.assertEqual(self.standing(walk, self.cat), {"status": "going"})
        self.leave(walk, self.cat)
        self.assertEqual(self.standing(walk, self.ann), {"status": "waiting", "position": 1})
        self.assertEqual(self.standing(walk, self.bob), {"status": "waiting", "position": 2})
        self.away(self.ann, [{"from": "2027-05-02", "to": "2027-05-14"}])  # now 1 May is free of it
        self.assertEqual(self.standing(walk, self.ann), {"status": "going"})
        self.assertEqual(self.standing(walk, self.bob), {"status": "waiting", "position": 1})

    def test_a_held_place_stays_with_the_one_it_is_held_for(self):
        walk = self.trip(places=2)
        self.join(walk, self.cat)
        self.join(walk, self.bob)  # the trip is full
        self.join(walk, self.ann, guest="Pat")  # waits as a pair
        self.leave(walk, self.bob)  # one place: held for Ann, who cannot bring the guest in
        self.assertEqual(self.standing(walk, self.ann)["status"], "offered")
        self.away(self.ann, MAY)
        self.assertEqual(self.standing(walk, self.ann)["status"], "offered")
        self.assertEqual(self.ok("POST", f"/trips/{walk}/accept", who=self.ann)["status"], "going")

    def test_in_the_last_hours_the_ones_away_are_not_asked(self):
        walk = self.waiting_walk()
        self.away(self.ann, MAY)
        self.at("2027-05-01T04:00:00Z")  # inside the late window
        self.leave(walk, self.dan)
        self.assertEqual(self.mailed("offer"), ["bob", "cat"])
        self.assertEqual(self.standing(walk, self.ann), {"status": "waiting", "position": 1})
        self.away(self.ann, [])  # back in line while a place is free: asked now
        self.assertEqual(self.mailed("offer"), ["bob", "cat", "ann"])
        self.assertEqual(self.standing(walk, self.ann)["status"], "offered")

    def test_an_offer_already_made_can_still_be_accepted(self):
        walk = self.waiting_walk()
        self.at("2027-05-01T04:00:00Z")
        self.leave(walk, self.dan)
        self.away(self.ann, MAY)
        self.assertEqual(self.ok("POST", f"/trips/{walk}/accept", who=self.ann)["status"], "going")

    def test_the_organiser_sees_who_waiting_is_away(self):
        walk = self.waiting_walk()
        self.away(self.bob, MAY)
        rows = self.ok("GET", f"/trips/{walk}/waiting")["waiting"]
        self.assertEqual([(r["member_id"], r["away"]) for r in rows],
                         [(self.ann, False), (self.bob, True), (self.cat, False)])
        self.assertEqual(self.call("GET", f"/trips/{walk}/waiting", who=self.bob)[0], 403)
        for line in self.ok("GET", f"/trips/{walk}")["waiting"]:  # nothing new there
            self.assertNotIn("away", line)
        self.assertNotIn("away", json.dumps(self.ok("GET", f"/trips/{walk}", who=self.cat).get("going", [])))

    # ----- merging, forgetting, exporting --------------------------------------------------------

    def test_merging_gives_the_one_who_stays_the_times_of_both(self):
        self.away(self.ann, MAY)
        self.away(self.bob, [{"from": "2027-08-01", "to": "2027-08-05"}, MAY[0]])
        self.ok("POST", f"/members/{self.bob}/merge", {"into": self.ann})
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["away"], MAY + [{"from": "2027-08-01", "to": "2027-08-05"}])

    def test_forgetting_a_former_member_takes_theirs_away(self):
        self.away(self.cat, MAY)
        self.ok("DELETE", f"/members/{self.cat}")
        self.ok("POST", f"/members/{self.cat}/forget")
        member = [m for m in self.ok("GET", "/export")["members"] if m["id"] == self.cat][0]
        self.assertEqual(member["away"], [])

    def test_export_carries_them_and_old_exports_still_load(self):
        self.away(self.ann, MAY)
        data = self.ok("GET", "/export")
        self.assertEqual([m["away"] for m in data["members"] if m["id"] == self.ann], [MAY])
        data.pop("exported_at")
        self._import(data)
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["away"], MAY)
        for member in data["members"]:
            del member["away"]  # as an export made before this change
        self._import(data)
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["away"], [])

    def _import(self, data):
        source = self.data / "export.json"
        source.write_text(json.dumps(data))
        fresh = self.data / f"fresh{len(list(self.data.iterdir()))}"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))


if __name__ == "__main__":
    unittest.main()
