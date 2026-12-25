"""The dates of a trip come along when it is copied."""

import unittest

from support import START, ClubTest

ALL = {"opens_on": "2027-04-02", "answers_by": "2027-04-20", "deposit_by": "2027-04-10", "decide_by": "2027-04-15"}
NEXT = "2028-04-29T08:00:00Z"  # 364 days after START


class CopyDatesTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.walk = self.trip()
        self.ok("PATCH", f"/trips/{self.walk}", ALL)

    def copy(self, starts_at=NEXT, **extra):
        status, reply = self.call("POST", f"/trips/{self.walk}/copy", {"starts_at": starts_at, "with": ["arrangements"], **extra})
        return status, reply

    def days(self, trip):
        view = self.ok("GET", f"/trips/{trip}")
        return {key: view[key] for key in ALL}

    def test_dates_move_by_the_days_between_starts(self):
        status, reply = self.copy()
        self.assertEqual(status, 201)
        expected = {"opens_on": "2028-03-31", "answers_by": "2028-04-18",
                    "deposit_by": "2028-04-08", "decide_by": "2028-04-13"}
        self.assertEqual(reply["dates"], expected)
        self.assertEqual(self.days(reply["id"]), expected)

    def test_dates_false_leaves_them_out(self):
        status, reply = self.copy(dates=False)
        self.assertEqual(status, 201)
        self.assertEqual(reply["dates"], {key: None for key in ALL})
        self.assertEqual(self.days(reply["id"]), {key: None for key in ALL})

    def test_bad_dates_value_refused_and_nothing_made(self):
        before = self.ok("GET", "/trips")["trips"]
        for value in ("yes", 1, None, []):
            status, reply = self.copy(dates=value)
            self.assertEqual(status, 400)
            self.assertIn("message", reply)
        self.assertEqual(self.ok("GET", "/trips")["trips"], before)

    def test_none_set_gives_empty_reply(self):
        other = self.trip()
        status, reply = self.call("POST", f"/trips/{other}/copy", {"starts_at": NEXT})
        self.assertEqual((status, reply["dates"]), (201, {}))

    def test_without_the_word_no_dates_come_and_dates_is_ignored(self):
        for extra in ({}, {"dates": True}, {"dates": False}):
            status, reply = self.call("POST", f"/trips/{self.walk}/copy", {"starts_at": NEXT, **extra})
            self.assertEqual((status, reply["dates"]), (201, {}))
            self.assertEqual(self.days(reply["id"]), {key: None for key in ALL})
            self.assertEqual(reply["left_out"], list(ALL))

    def test_copy_before_the_source_moves_dates_back(self):
        # 2027-05-01 -> 2027-04-24 is 7 days back; "today" is 2027-04-01
        status, reply = self.copy("2027-04-24T08:00:00Z")
        self.assertEqual(reply["dates"], {"opens_on": None, "answers_by": "2027-04-13",
                                          "deposit_by": "2027-04-03", "decide_by": "2027-04-08"})

    def test_dates_already_over_are_dropped_and_today_is_kept(self):
        # now is 2027-04-01 12:00Z; shift of -9 days puts opens_on on 03-24 (over), deposit_by on 04-01 (today)
        status, reply = self.copy("2027-04-22T08:00:00Z")
        self.assertEqual(reply["dates"], {"opens_on": None, "answers_by": "2027-04-11",
                                          "deposit_by": "2027-04-01", "decide_by": "2027-04-06"})
        self.assertIsNone(self.days(reply["id"])["opens_on"])

    def test_days_counted_in_club_zone(self):
        # 23:30Z on 30 April is 00:30 on 1 May in London: same local day as START, so no shift
        walk = self.trip(starts_at="2027-04-30T23:30:00Z")
        self.ok("PATCH", f"/trips/{walk}", {"deposit_by": "2027-04-10"})
        status, reply = self.call("POST", f"/trips/{walk}/copy", {"starts_at": "2027-05-08T08:00:00Z", "with": ["arrangements"]})
        self.assertEqual(reply["dates"], {"deposit_by": "2027-04-17"})

    def test_original_untouched(self):
        self.copy()
        self.assertEqual(self.days(self.walk), ALL)


if __name__ == "__main__":
    unittest.main()
