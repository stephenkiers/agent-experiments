"""Change 6: a limit on the waiting list."""
import json
import os
import shutil
import tempfile

from club.app import App
from tests.support import BOSS, ClubTest

NEXT = "2027-06-05T09:00:00Z"


class Base(ClubTest):
    def setUp(self):
        super().setUp()
        self.mary = self.member("Mary Oakes")
        self.ann = self.member("Ann Bell")
        self.joe = self.member("Joe Kerr")

    def limited(self, limit, places=1):
        return self.call("POST", "/trips", {
            "title": "Ridge walk", "starts_at": "2027-05-01T08:00:00Z", "places": places,
            "reserve_limit": limit}, self.boss, 201)["id"]

    def patch(self, trip, expect=200, **body):
        return self.call("PATCH", f"/trips/{trip}", body, self.boss, expect)


class Limit(Base):
    def test_default_is_no_limit_and_it_is_shown_everywhere(self):
        trip = self.trip()
        self.assertIsNone(self.view(trip)["reserve_limit"])
        self.assertIsNone(self.view(trip, self.mary)["reserve_limit"])
        listed = self.call("GET", "/trips", who=self.mary)["trips"][0]
        self.assertIsNone(listed["reserve_limit"])

    def test_set_change_and_clear(self):
        trip = self.limited(3)
        self.assertEqual(self.view(trip)["reserve_limit"], 3)
        self.patch(trip, title="Other")
        self.assertEqual(self.view(trip)["reserve_limit"], 3)
        self.patch(trip, reserve_limit=0)
        self.assertEqual(self.view(trip)["reserve_limit"], 0)
        self.patch(trip, reserve_limit=None)
        self.assertIsNone(self.view(trip)["reserve_limit"])

    def test_bad_values_are_refused(self):
        trip = self.limited(2)
        for value in (-1, 1.5, 2.0, "2", "", True, False, [], {}, 10**30):
            with self.subTest(value=value):
                self.assertTrue(self.patch(trip, 400, reserve_limit=value)["message"])
                self.call("POST", "/trips", {"title": "x", "starts_at": NEXT, "places": 1,
                                             "reserve_limit": value}, self.boss, 400)
        self.assertEqual(self.view(trip)["reserve_limit"], 2)

    def test_full_waiting_list_refuses(self):
        trip = self.limited(1)
        self.signup(trip, self.mary)
        self.assertEqual(self.signup(trip, self.ann), {"status": "waiting", "position": 1})
        sent = len(self.mail())
        reply = self.signup(trip, self.joe, 409)
        self.assertEqual(reply["error"], "waiting_list_full")
        self.assertTrue(reply["message"])
        self.signup(trip, self.boss, 409, member_id=self.joe["member_id"])
        self.assertEqual(len(self.view(trip)["waiting"]), 1)
        self.assertEqual(len(self.mail()), sent)
        # those already on the trip can still ask where they stand
        self.assertEqual(self.signup(trip, self.ann), {"status": "waiting", "position": 1})
        self.dropout(trip, self.ann)
        self.assertEqual(self.signup(trip, self.joe), {"status": "waiting", "position": 1})

    def test_zero_means_no_waiting_list(self):
        trip = self.limited(0)
        self.assertEqual(self.signup(trip, self.mary), {"status": "going"})
        self.signup(trip, self.ann, 409)

    def test_the_limit_counts_bookings_not_people(self):
        trip = self.limited(2, places=2)
        self.signup(trip, self.mary, guest_name="Sam")
        self.signup(trip, self.ann, guest_name="Bo")
        self.assertEqual(self.signup(trip, self.joe), {"status": "waiting", "position": 2})

    def test_lowering_keeps_those_waiting_and_they_still_move_up(self):
        trip = self.trip(places=1)
        for who in (self.mary, self.ann, self.joe):
            self.signup(trip, who)
        self.patch(trip, reserve_limit=0)
        self.assertEqual(len(self.view(trip)["waiting"]), 2)
        self.dropout(trip, self.mary)
        self.assertEqual(self.view(trip, self.ann)["me"], {"status": "going"})
        self.assertEqual(self.view(trip, self.joe)["me"], {"status": "waiting", "position": 1})

    def test_late_newcomer_cannot_join_a_full_list_even_with_a_place_free(self):
        trip = self.limited(1)
        self.signup(trip, self.mary)
        self.signup(trip, self.ann)
        self.at("2027-04-30T12:00:00Z")
        self.dropout(trip, self.mary)
        self.signup(trip, self.joe, 409)
        self.assertEqual(self.call("POST", f"/trips/{trip}/accept", {}, self.ann),
                         {"status": "going"})

    def test_a_copy_has_the_same_limit(self):
        for limit in (None, 0, 4):
            new = self.call("POST", f"/trips/{self.limited(limit)}/copy",
                            {"starts_at": NEXT}, self.boss, 201)["id"]
            self.assertEqual(self.view(new)["reserve_limit"], limit)

    def test_an_older_database_gains_the_column(self):
        trip = self.trip()
        self.app.db.run("ALTER TABLE trips DROP COLUMN reserve_limit")
        self.restart()
        self.assertIsNone(self.view(trip)["reserve_limit"])


class ExportAndImport(Base):
    def load(self, data):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, True)
        path = os.path.join(folder, "export.json")
        with open(path, "w") as f:
            json.dump(data, f)
        self.app.close()
        self.dir = os.path.join(folder, "data")
        os.makedirs(self.dir)
        self.clock("2027-04-01T08:00:00Z")
        self.app = App(self.dir, BOSS, path)
        self.addCleanup(self.app.close)
        self.boss = self.login(BOSS)

    def export(self):
        return self.call("GET", "/export", who=self.boss)

    def test_organisers_only(self):
        self.call("GET", "/export", who=self.mary, expect=403)
        self.call("GET", "/export", expect=401)

    def test_round_trip(self):
        trip = self.limited(1)
        self.signup(trip, self.mary)
        self.signup(trip, self.ann)
        before, data = self.view(trip), self.export()
        self.assertEqual(data["trips"][0]["reserve_limit"], 1)
        self.assertNotIn("tokens", data)
        self.load(data)
        self.assertEqual(self.view(trip), before)

    def test_a_file_without_the_limit_loads(self):
        trip = self.limited(1)
        data = self.export()
        for row in data["trips"]:
            del row["reserve_limit"]
        self.load(data)
        self.assertIsNone(self.view(trip)["reserve_limit"])

    def test_import_never_overwrites_a_club_that_has_members(self):
        data = self.export()
        self.trip()
        path = os.path.join(self.dir, "export.json")
        with open(path, "w") as f:
            json.dump(data, f)
        self.app.close()
        self.app = App(self.dir, BOSS, path)
        self.addCleanup(self.app.close)
        self.assertEqual(len(self.call("GET", "/trips", who=self.boss)["trips"]), 1)

    def test_a_bad_file_loads_nothing(self):
        data = self.export()
        data["trips"] = [{"nonsense": 1}]
        with self.assertRaises(ValueError):
            self.load(data)
        self.app = App(self.dir, BOSS)
        self.addCleanup(self.app.close)
        self.assertEqual(self.app.db.one("SELECT COUNT(*) FROM members")[0], 1)
