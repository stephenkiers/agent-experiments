"""A trip's own time zone: its date and clock are read there; hours and midnights stay as laid down."""

import json
import unittest

from support import BOSS, ClubTest

BISHKEK = "Asia/Bishkek"
ROATAN = "America/Tegucigalpa"
KYRGYZ = "2027-05-03T03:00:00Z"  # 09:00 on 3 May in Bishkek, 21:00 on 2 May in Roatan


class TripTimeZoneTest(ClubTest):
    def zoned(self, name, zone):
        email = name.lower() + "@example.org"
        member_id = self.ok("POST", "/members", {"email": email, "name": name, "timezone": zone})["id"]
        self._emails[member_id] = email
        return member_id

    def import_into_fresh_folder(self, text):
        source = self.data / "export.json"
        source.write_text(text)
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))

    def kyrgyz(self, **extra):
        return self.ok("POST", "/trips", {"title": "Kyrgyz trek", "starts_at": KYRGYZ, "places": 5,
                                          "timezone": BISHKEK, **extra})["id"]

    def body_to(self, kind, name):
        return [m for m in self.mails(kind) if m["to"].startswith(name)][-1]["body"]

    def test_set_read_cleared_and_refused(self):
        walk = self.trip(starts_at=KYRGYZ)
        self.assertIsNone(self.ok("GET", f"/trips/{walk}")["timezone"])
        self.ok("PATCH", f"/trips/{walk}", {"timezone": BISHKEK})
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["timezone"], BISHKEK)
        for bad in ["Mars/Base", "asia/bishkek", "", 6, ["UTC"], True]:
            with self.subTest(bad=bad):
                self.assertTrue(self.refused(400, "PATCH", f"/trips/{walk}", {"timezone": bad}))
                self.refused(400, "POST", "/trips", {"title": "T", "starts_at": KYRGYZ, "places": 2,
                                                     "timezone": bad})
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["timezone"], BISHKEK)
        self.ok("PATCH", f"/trips/{walk}", {"title": "New name"})  # left out: unchanged
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["timezone"], BISHKEK)
        self.ok("PATCH", f"/trips/{walk}", {"timezone": None})
        self.assertIsNone(self.ok("GET", f"/trips/{walk}")["timezone"])

    def test_create_with_and_without(self):
        self.assertIsNone(self.ok("GET", f"/trips/{self.trip()}")["timezone"])
        self.assertEqual(self.ok("GET", f"/trips/{self.kyrgyz()}")["timezone"], BISHKEK)

    def test_setting_or_clearing_sends_no_mail(self):
        walk = self.trip(starts_at=KYRGYZ)
        self.join(walk, self.member("Cat Fox"))
        before = len(self.mails())
        self.ok("PATCH", f"/trips/{walk}", {"timezone": BISHKEK})
        self.ok("PATCH", f"/trips/{walk}", {"timezone": None})
        self.assertEqual(len(self.mails()), before)

    def test_local_start_and_date_for_everybody(self):
        ann, bob, cat = self.zoned("Ann", BISHKEK), self.zoned("Bob", ROATAN), self.member("Cat Fox")
        walk = self.kyrgyz()
        for who in (ann, bob, cat):
            self.join(walk, who)
            view = self.ok("GET", f"/trips/{walk}", who=who)
            self.assertEqual(view["local_start"], "2027-05-03 09:00")
            self.assertEqual(view["starts_at"], KYRGYZ)
            self.assertEqual(view["last_day"], "2027-05-03")
            self.assertEqual(self.ok("GET", "/trips", who=who)["trips"][0]["local_start"], "2027-05-03 09:00")
            self.assertEqual(self.ok("GET", "/me/trips", who=who)["trips"][0]["date"], "2027-05-03")

    def test_without_a_zone_local_start_is_where_the_reader_is(self):
        bob, cat = self.zoned("Bob", ROATAN), self.member("Cat Fox")
        walk = self.trip(starts_at=KYRGYZ)
        self.assertEqual(self.ok("GET", f"/trips/{walk}", who=bob)["local_start"], "2027-05-02 21:00")
        self.assertEqual(self.ok("GET", f"/trips/{walk}", who=cat)["local_start"], "2027-05-03 04:00")
        self.assertEqual(self.ok("GET", "/trips", who=bob)["trips"][0]["local_start"], "2027-05-02 21:00")

    def test_reminder_falls_on_the_trips_date_at_the_members_hour(self):
        bob = self.zoned("Bob", ROATAN)
        walk = self.kyrgyz()
        self.join(walk, bob)
        self.at("2027-05-01T14:59:00Z")
        self.assertEqual(self.mailed("reminder"), [])
        self.at("2027-05-01T15:00:00Z")  # 09:00 in Roatan on 1 May, two days before 3 May
        self.assertEqual(self.mailed("reminder"), ["bob"])
        self.assertIn("Monday 3 May 2027 at 09:00 (Asia/Bishkek)", self.body_to("reminder", "bob"))

    def test_mail_shows_the_trips_clock_for_every_reader(self):
        ann, bob, cat = self.zoned("Ann", ROATAN), self.zoned("Bob", BISHKEK), self.member("Cat Fox")
        walk = self.kyrgyz()
        for who in (ann, bob, cat):
            self.join(walk, who)
        self.ok("POST", f"/trips/{walk}/cancel")
        for name in ("ann", "bob", "cat"):
            self.assertIn("Monday 3 May 2027 at 09:00 (Asia/Bishkek)", self.body_to("cancelled", name))

    def test_trip_without_a_zone_is_written_as_before(self):
        bob = self.zoned("Bob", ROATAN)
        walk = self.trip(starts_at=KYRGYZ)
        self.join(walk, bob)
        self.ok("POST", f"/trips/{walk}/cancel")
        self.assertIn("Sunday 2 May 2027 at 21:00 (America/Tegucigalpa)", self.body_to("cancelled", "bob"))


    def test_sent_reminder_is_not_sent_again_when_the_zone_is_set(self):
        bob = self.zoned("Bob", ROATAN)
        walk = self.trip(starts_at=KYRGYZ)  # without a zone the reminder is due on 30 April
        self.join(walk, bob)
        self.at("2027-04-30T15:00:00Z")
        self.assertEqual(self.mailed("reminder"), ["bob"])
        self.ok("PATCH", f"/trips/{walk}", {"timezone": BISHKEK})
        self.at("2027-05-02T00:00:00Z")
        self.assertEqual(self.mailed("reminder"), ["bob"])


    def test_each_day_of_a_long_trip_counts_from_the_trips_date(self):
        bob = self.zoned("Bob", ROATAN)
        walk = self.kyrgyz(days=3)
        view = self.ok("GET", f"/trips/{walk}", who=bob)
        self.assertEqual((view["days"], view["last_day"]), (3, "2027-05-05"))

    def test_repeat_keeps_the_clock_there(self):
        self.set_time("2027-03-01T12:00:00Z")
        reply = self.ok("POST", "/trips", {"title": "Weekly", "starts_at": "2027-03-21T09:00:00Z", "places": 5,
                                           "timezone": "Europe/Moscow", "repeat": {"every_days": 7, "times": 3}})
        starts = [self.ok("GET", f"/trips/{i}")["starts_at"] for i in reply["ids"]]
        self.assertEqual([s[11:] for s in starts], ["09:00:00Z"] * 3)
        reply = self.ok("POST", "/trips", {"title": "New York", "starts_at": "2027-03-07T14:00:00Z", "places": 5,
                                           "timezone": "America/New_York", "repeat": {"every_days": 7, "times": 3}})
        starts = [self.ok("GET", f"/trips/{i}")["starts_at"] for i in reply["ids"]]
        # New York's clocks go forward on 14 March: 09:00 there is 14:00Z, then 13:00Z.
        self.assertEqual(starts, ["2027-03-07T14:00:00Z", "2027-03-14T13:00:00Z", "2027-03-21T13:00:00Z"])
        self.assertEqual(self.ok("GET", f"/trips/{reply['ids'][1]}")["timezone"], "America/New_York")

    def test_copy_keeps_the_zone(self):
        walk = self.kyrgyz()
        copy = self.ok("POST", f"/trips/{walk}/copy", {"starts_at": "2027-06-03T03:00:00Z"})["id"]
        view = self.ok("GET", f"/trips/{copy}")
        self.assertEqual((view["timezone"], view["local_start"]), (BISHKEK, "2027-06-03 09:00"))

    def test_export_carries_it_and_an_older_export_still_loads(self):
        walk = self.kyrgyz()
        plain = self.trip()
        exported = self.ok("GET", "/export")
        by_id = {t["id"]: t for t in exported["trips"]}
        self.assertEqual(by_id[walk]["timezone"], BISHKEK)
        self.assertIsNone(by_id[plain]["timezone"])
        for trip in exported["trips"]:
            del trip["timezone"]
        self.import_into_fresh_folder(json.dumps(exported))
        self.assertIsNone(self.ok("GET", f"/trips/{walk}")["timezone"])
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["starts_at"], KYRGYZ)

    def test_export_round_trips(self):
        walk = self.kyrgyz()
        self.import_into_fresh_folder(json.dumps(self.ok("GET", "/export")))
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["timezone"], BISHKEK)



class SignupDayBeforeTest(ClubTest):
    config = {"signup_closes_day_before": True}

    def test_midnight_is_still_where_the_member_is_but_the_date_is_the_trips(self):
        bob = self.zoned("Bob", ROATAN)  # UTC-6
        # 20:00 on 3 May in Bishkek, 08:00 in Roatan: the same date in both
        walk = self.ok("POST", "/trips", {"title": "T", "starts_at": "2027-05-03T14:00:00Z", "places": 5,
                                          "timezone": BISHKEK})["id"]
        self.at("2027-05-03T05:59:00Z")  # 23:59 on 2 May in Roatan
        self.join(walk, bob)
        late = self.zoned("Lee", ROATAN)
        self.at("2027-05-03T06:00:00Z")  # midnight in Roatan: 3 May has begun
        self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=late)
        self.assertEqual(self.ok("GET", f"/trips/{walk}", who=bob)["signup_closes_at"], "2027-05-03T06:00:00Z")

    def zoned(self, name, zone):
        email = name.lower() + "@example.org"
        member_id = self.ok("POST", "/members", {"email": email, "name": name, "timezone": zone})["id"]
        self._emails[member_id] = email
        return member_id


class OneTripAtATimeTest(ClubTest):
    config = {"one_trip_at_a_time": True}

    def test_clash_is_on_the_trips_dates(self):
        email = "bob@example.org"
        bob = self.ok("POST", "/members", {"email": email, "name": "Bob", "timezone": ROATAN})["id"]
        self._emails[bob] = email
        first = self.ok("POST", "/trips", {"title": "A", "starts_at": KYRGYZ, "places": 5, "timezone": BISHKEK})["id"]
        # 02:00Z on 3 May is 20:00 on 2 May in Roatan, but on 3 May in Bishkek, like the first trip
        second = self.ok("POST", "/trips", {"title": "B", "starts_at": "2027-05-03T14:00:00Z", "places": 5,
                                            "timezone": BISHKEK})["id"]
        self.join(first, bob)
        self.refused(409, "POST", f"/trips/{second}/signup", {}, who=bob)


class CarAndNoteTest(ClubTest):
    config = {"joining_note_days": 3}

    def test_joining_note_and_car_times_use_the_trips_clock(self):
        email = "ann@example.org"
        ann = self.ok("POST", "/members", {"email": email, "name": "Ann", "timezone": ROATAN})["id"]
        self._emails[ann] = email
        walk = self.ok("POST", "/trips", {"title": "T", "starts_at": KYRGYZ, "places": 5, "timezone": BISHKEK})["id"]
        self.join(walk, ann)
        bob = self.member("Bob Ray")
        self.join(walk, bob)
        status, car = self.call("POST", f"/trips/{walk}/cars", {"seats": 2, "from": "Osh",
                                                                 "leaves_at": "2027-05-03T01:00:00Z"}, who=bob)
        self.assertEqual(status, 201, car)
        self.ok("POST", f"/trips/{walk}/cars/{car['id']}/ride", {}, who=ann)
        self.at("2027-05-01T00:00:00Z")
        note = [m for m in self.mails("joining_note") if m["to"].startswith("ann")][0]["body"]
        self.assertIn("Monday 3 May 2027 at 09:00 (Asia/Bishkek)", note)
        self.assertIn("Monday 3 May 2027 at 07:00 (Asia/Bishkek)", note)
        self.ok("DELETE", f"/trips/{walk}/cars/{car['id']}", who=bob)
        gone = [m for m in self.mails("car_gone") if m["to"].startswith("ann")][0]["body"]
        self.assertIn("at Monday 3 May 2027 at 07:00 (Asia/Bishkek)", gone)


if __name__ == "__main__":
    unittest.main()
