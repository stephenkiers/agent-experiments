import json

from support import ClubTest

MAY = [{"from": "2027-05-01", "to": "2027-05-14"}]


class TimeAway(ClubTest):
    config = {"late_window_hours": 48}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy = self.members("Ann Lee", "Bob Ray", "Cy Dee")
        self.walk = self.trip(places=1)

    def away(self, who, entries, target=None):
        path = "/me/away" if target is None else f"/members/{target}/away"
        return self.call("PUT", path, {"away": entries}, who=who)

    def mine(self, who):
        return self.ok("GET", "/me", who=who)["away"]

    def test_set_replace_clear_and_get_me(self):
        self.assertEqual(self.mine(self.ann), [])
        self.assertEqual(self.away(self.ann, MAY), (200, {"going": []}))
        self.assertEqual(self.mine(self.ann), MAY)
        self.away(self.ann, [{"from": "2027-08-01", "to": "2027-08-02"}, {"from": "2027-06-01", "to": "2027-06-30"},
                             {"from": "2027-06-01", "to": "2027-06-10"}])
        self.assertEqual(self.mine(self.ann), [{"from": "2027-06-01", "to": "2027-06-10"},
                                               {"from": "2027-06-01", "to": "2027-06-30"},
                                               {"from": "2027-08-01", "to": "2027-08-02"}])
        self.away(self.ann, [])
        self.assertEqual(self.mine(self.ann), [])

    def test_over_ones_not_shown_but_kept(self):
        self.away(self.ann, [{"from": "2027-03-01", "to": "2027-03-10"}, {"from": "2027-03-20", "to": "2027-04-01"},
                             {"from": "2027-04-02", "to": "2027-04-03"}])
        self.assertEqual(self.mine(self.ann), [{"from": "2027-03-20", "to": "2027-04-01"},
                                               {"from": "2027-04-02", "to": "2027-04-03"}])
        self.assertEqual(len(self.office.record.members[self.ann].away), 3)

    def test_over_by_the_members_calendar(self):
        self.ok("PATCH", "/me", {"timezone": "Pacific/Kiritimati"}, who=self.ann)        # 2 April already there
        self.away(self.ann, [{"from": "2027-04-01", "to": "2027-04-01"}])
        self.assertEqual(self.mine(self.ann), [])

    def test_bad_values_change_nothing(self):
        self.away(self.ann, MAY)
        bads = [[{"from": "2027-05-10", "to": "2027-05-09"}], [{"from": "2027-02-30", "to": "2027-03-01"}],
                [{"from": "2027-05-01"}], [{"to": "2027-05-01"}], ["2027-05-01"], [{"from": 1, "to": 2}],
                [{"from": "2027-5-1", "to": "2027-05-02"}], [{"from": "2027-05-01", "to": "2027-05-02"}] * 21,
                None, "x", {}]
        for bad in bads:
            status, reply = self.away(self.ann, bad)
            self.assertEqual(status, 400, bad)
            self.assertTrue(reply["message"])
        self.assertEqual(self.call("PUT", "/me/away", {}, who=self.ann)[0], 400)
        self.assertEqual(self.mine(self.ann), MAY)
        self.assertEqual(self.away(self.ann, [{"from": "2027-05-01", "to": "2027-05-02"}] * 20)[0], 200)
        self.assertEqual(self.away(self.ann, [{"from": "2027-05-01", "to": "2027-05-01"}])[0], 200)    # one day

    def test_for_another_member(self):
        self.assertEqual(self.away(self.ann, MAY, target=self.bob)[0], 403)
        self.assertEqual(self.away(1, MAY, target=self.bob), (200, {"going": []}))
        self.assertEqual(self.mine(self.bob), MAY)
        self.assertEqual(self.away(1, MAY, target=99)[0], 404)
        self.ok("DELETE", f"/members/{self.cy}")
        self.assertEqual(self.away(1, MAY, target=self.cy)[0], 404)
        self.assertEqual(self.away(1, [{"from": "x", "to": "y"}], target=self.bob)[0], 400)

    def test_cannot_sign_up_even_to_wait_but_organiser_can(self):
        self.away(self.ann, MAY)
        self.join(self.walk, self.bob)
        message = self.refused(409, "POST", f"/trips/{self.walk}/signup", {}, who=self.ann)
        self.assertIn("2027-05-01", message)
        self.assertIn("2027-05-14", message)
        self.assertEqual(self.standing(self.walk, self.ann), {"status": "none"})
        self.ok("POST", f"/trips/{self.walk}/signup", {"member_id": self.ann})
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "waiting")

    def test_trip_outside_the_dates_is_fine_and_multi_day_overlap_counts(self):
        self.away(self.ann, [{"from": "2027-04-29", "to": "2027-04-30"}])
        self.join(self.walk, self.ann)                       # 1 May, not away
        long = self.trip(places=5, starts_at="2027-04-28T08:00:00Z", title="Long")
        self.ok("PATCH", f"/trips/{long}", {"days": 3})      # 28 - 30 April
        self.refused(409, "POST", f"/trips/{long}/signup", {}, who=self.ann)

    def test_by_the_members_calendar(self):
        self.ok("PATCH", "/me", {"timezone": "Pacific/Auckland"}, who=self.ann)      # 1 May 20:00 there
        self.away(self.ann, [{"from": "2027-05-01", "to": "2027-05-01"}])
        self.refused(409, "POST", f"/trips/{self.walk}/signup", {}, who=self.ann)
        self.ok("PATCH", "/me", {"timezone": "Pacific/Honolulu"}, who=self.ann)     # 30 April 22:00 there
        self.join(self.walk, self.ann)

    def test_waiting_keeps_position_but_is_passed_by(self):
        self.join(self.walk, self.cy)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.away(self.ann, MAY)
        self.assertEqual(self.standing(self.walk, self.ann), {"status": "waiting", "position": 1})
        self.leave(self.walk, self.cy)
        self.assertEqual(self.standing(self.walk, self.bob), {"status": "going"})
        self.assertEqual(self.standing(self.walk, self.ann), {"status": "waiting", "position": 1})
        self.assertNotIn("ann", self.mailed("moved"))

    def test_back_in_line_when_no_longer_away(self):
        self.join(self.walk, self.cy)
        self.join(self.walk, self.ann)
        self.away(self.ann, MAY)
        self.leave(self.walk, self.cy)
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "waiting")
        self.away(self.ann, [])
        self.assertEqual(self.standing(self.walk, self.ann), {"status": "going"})
        self.assertEqual(self.mailed("moved"), ["ann"])

    def test_going_keeps_place_and_is_listed(self):
        later = self.trip(places=3, starts_at="2027-05-10T08:00:00Z", title="Later")
        cancelled = self.trip(places=3, starts_at="2027-05-05T08:00:00Z", title="Gone")
        elsewhere = self.trip(places=3, starts_at="2027-09-05T08:00:00Z", title="Autumn")
        for trip in (self.walk, later, cancelled, elsewhere):
            self.join(trip, self.ann)
        self.ok("POST", f"/trips/{cancelled}/cancel", {})
        status, reply = self.away(self.ann, MAY)
        self.assertEqual((status, reply["going"]), (200, [{"id": self.walk, "title": "Peak walk"},
                                                          {"id": later, "title": "Later"}]))
        self.assertEqual(self.standing(self.walk, self.ann), {"status": "going"})
        status, reply = self.away(1, MAY, target=self.ann)
        self.assertEqual(len(reply["going"]), 2)
        self.assertEqual(self.away(self.ann, [])[1], {"going": []})

    def test_started_trip_not_listed(self):
        self.join(self.walk, self.ann)
        self.at("2027-05-01T09:00:00Z")
        self.assertEqual(self.away(self.ann, MAY)[1], {"going": []})

    def test_offered_place_stays_and_may_be_accepted(self):
        self.join(self.walk, self.cy)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.at("2027-04-30T10:00:00Z")                   # inside the late window
        self.leave(self.walk, self.cy)
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "offered")
        self.away(self.ann, MAY)
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "offered")
        self.ok("POST", f"/trips/{self.walk}/accept", who=self.ann)
        self.assertEqual(self.standing(self.walk, self.ann), {"status": "going"})

    def test_no_new_offer_to_someone_away(self):
        self.join(self.walk, self.cy)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.away(self.ann, MAY)
        self.at("2027-04-30T10:00:00Z")
        self.leave(self.walk, self.cy)
        self.assertEqual(self.standing(self.walk, self.bob)["status"], "offered")
        self.assertEqual(self.mailed("offer"), ["bob"])
        self.assertEqual(self.standing(self.walk, self.ann), {"status": "waiting", "position": 1})

    def test_views_have_away_flag(self):
        later = self.trip(places=3, starts_at="2027-09-05T08:00:00Z", title="Autumn")
        self.join(self.walk, self.ann)
        self.away(self.ann, MAY)
        self.away(self.bob, MAY)
        self.assertTrue(self.ok("GET", f"/trips/{self.walk}", who=self.ann)["away"])
        self.assertFalse(self.ok("GET", f"/trips/{later}", who=self.ann)["away"])
        rows = {t["id"]: t["away"] for t in self.ok("GET", "/trips", who=self.ann)["trips"]}
        self.assertEqual(rows, {self.walk: True, later: False})
        self.assertEqual([t["away"] for t in self.ok("GET", "/me/trips", who=self.ann)["trips"]], [True])
        self.assertFalse(self.ok("GET", f"/trips/{self.walk}", who=self.cy)["away"])

    def test_for_me_leaves_out_away_unless_booked(self):
        later = self.trip(places=3, starts_at="2027-05-10T08:00:00Z", title="Later")
        self.join(later, self.ann)
        self.away(self.ann, MAY)
        self.away(self.bob, MAY)
        ids = lambda who: [t["id"] for t in self.ok("GET", "/trips?for_me=1", who=who)["trips"]]
        self.assertEqual(ids(self.ann), [later])
        self.assertEqual(ids(self.bob), [])
        self.assertEqual(ids(self.cy), [self.walk, later])

    def test_waiting_list_has_away_for_organisers(self):
        self.join(self.walk, self.cy)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.away(self.ann, MAY)
        w = self.ok("GET", f"/trips/{self.walk}/waiting")["waiting"]
        self.assertEqual([(e["member_id"], e["away"]) for e in w], [(self.ann, True), (self.bob, False)])
        self.assertEqual(self.call("GET", f"/trips/{self.walk}/waiting", who=self.bob)[0], 403)

    def test_merge_gives_both_and_forget_clears(self):
        self.away(self.ann, MAY)
        self.away(self.bob, [{"from": "2027-08-01", "to": "2027-08-05"}, MAY[0]])
        self.ok("POST", f"/members/{self.bob}/merge", {"into": self.ann})
        self.assertEqual(self.mine(self.ann), [MAY[0], {"from": "2027-08-01", "to": "2027-08-05"}])
        self.away(self.cy, MAY)
        self.ok("DELETE", f"/members/{self.cy}")
        self.ok("POST", f"/members/{self.cy}/forget")
        self.assertEqual(self.office.record.members[self.cy].away, [])

    def test_export_and_old_export(self):
        self.away(self.ann, MAY)
        export = self.ok("GET", "/export")
        self.assertEqual([m["away"] for m in export["members"] if m["id"] == self.ann], [MAY])
        for m in export["members"]:
            m.pop("away")
        source = self.data / "old.json"
        source.write_text(json.dumps(export))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertEqual(self.office.record.members[self.ann].away, [])

    def test_log_only_when_changed(self):
        n = len(self.ok("GET", "/log")["log"])
        self.away(self.ann, MAY)
        self.away(self.ann, MAY)
        self.away(self.ann, [{"from": "x", "to": "y"}])
        self.away(1, [], target=self.cy)
        entries = self.ok("GET", "/log")["log"]
        self.assertEqual(len(entries), n + 1)
        self.assertTrue(entries[-1]["own"])
