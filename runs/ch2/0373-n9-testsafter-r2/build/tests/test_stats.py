import unittest

from support import ServerTest


class Stats(ServerTest):
    def stats(self):
        return self.ok("GET", "/stats", session=self.boss)

    def test_empty_club(self):
        self.assertEqual(self.stats(), {"members": 1, "upcoming_trips": 0, "places": 0,
                                        "places_taken": 0, "waiting": 0})

    def test_adds_up_upcoming_trips_with_guests(self):
        first = self.trip(places=3)
        second = self.trip(places=1)
        _, mary = self.member("Mary Obi")
        _, sam = self.member("Sam Lee")
        _, olu = self.member("Olu Ade")
        self.signup(first, mary, guest_name="Pat")
        self.signup(second, sam)
        self.signup(second, olu, guest_name="Kim")  # one booking waiting, two people

        self.assertEqual(self.stats(), {"members": 4, "upcoming_trips": 2, "places": 4,
                                        "places_taken": 3, "waiting": 1})

    def test_leaves_out_cancelled_and_started_trips(self):
        cancelled = self.trip()
        started = self.trip(starts_at="2027-05-03T08:00:00Z")
        _, mary = self.member("Mary Obi")
        _, sam = self.member("Sam Lee")
        for trip in (cancelled, started):
            self.signup(trip, mary)
            self.signup(trip, sam)
        self.ok("POST", f"/trips/{cancelled}/cancel", {}, self.boss)
        self.clock("2027-05-03T08:00:00Z")

        self.assertEqual(self.stats(), {"members": 3, "upcoming_trips": 0, "places": 0,
                                        "places_taken": 0, "waiting": 0})

    def test_removed_members_are_not_counted(self):
        member_id, _ = self.member("Mary Obi")
        self.ok("DELETE", f"/members/{member_id}", session=self.boss)
        self.assertEqual(self.stats()["members"], 1)

    def test_organisers_only(self):
        _, mary = self.member("Mary Obi")
        status, reply = self.call("GET", "/stats", session=mary)
        self.assertEqual((status, reply["error"]), (403, "not_allowed"))
        self.refused("not_logged_in", "GET", "/stats")


if __name__ == "__main__":
    unittest.main()
