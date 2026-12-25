"""Change 85: what somebody had on a trip is kept for them for a day (or until 24 hours before the start)."""

import unittest

from support import ClubTest, START

KIT = [{"name": "Helmet", "count": 3}]
DUTIES = [{"name": "fire", "people": 1}, {"name": "Washing up", "people": 2}]
LEAVES = "2027-05-01T06:00:00Z"
NOW = "2027-04-01T12:00:00Z"
DAY_ON = "2027-04-02T12:00:00Z"        # 24 hours after NOW
BEFORE = "2027-04-02T11:59:00Z"


class KeptTest(ClubTest):
    config = {"trip_sheet_hour": 18}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy, self.di = self.members("Ann Lee", "Bob Ray", "Cy Poe", "Di Fox")
        self.walk = self.trip(places=3)
        self.ok("PATCH", f"/trips/{self.walk}", {"kit": KIT, "duties": DUTIES})
        for who in (self.ann, self.bob, self.cy):
            self.join(self.walk, who)
        self.take_kit(self.ann, 1)
        self.take_duty("fire", self.ann)
        self.car = self.ok("POST", f"/trips/{self.walk}/cars", {"seats": 3, "from": "Pub", "leaves_at": LEAVES},
                           who=self.ann)["id"]
        self.ok("POST", f"/trips/{self.walk}/cars/{self.car}/ride", {}, who=self.bob)
        self.told = len(self.mails("car_rider"))  # the mails of setting up

    # ----- helpers ---------------------------------------------------------------------------------

    def take_kit(self, who, count, trip=None):
        return self.call("POST", f"/trips/{trip or self.walk}/kit/take", {"name": "Helmet", "count": count}, who=who)

    def take_duty(self, name, who):
        return self.call("POST", f"/trips/{self.walk}/duties", {"name": name}, who=who)

    def kit(self):
        return self.ok("GET", f"/trips/{self.walk}/kit")["kit"][0]

    def duties(self):
        return {d["name"]: d for d in self.ok("GET", f"/trips/{self.walk}/duties")["duties"]}

    def cars(self):
        return self.ok("GET", f"/trips/{self.walk}/cars")["cars"]

    def ride(self, who, car=None):
        return self.call("POST", f"/trips/{self.walk}/cars/{car or self.car}/ride", {}, who=who)

    def release(self, member, who=1):
        return self.call("POST", f"/trips/{self.walk}/kept/release", {"member_id": member}, who=who)

    # ----- keeping ---------------------------------------------------------------------------------

    def test_dropping_out_keeps_everything_for_a_day(self):
        self.leave(self.walk, self.ann)
        kit = self.kit()
        self.assertEqual(kit["free"], 2)
        self.assertEqual([(t["member_id"], t["kept_until"]) for t in kit["taken_by"]], [(self.ann, DAY_ON)])
        fire = self.duties()["fire"]
        self.assertEqual((fire["free"], [(p["member_id"], p["kept_until"]) for p in fire["done_by"]]),
                         (0, [(self.ann, DAY_ON)]))
        car = self.cars()[0]
        self.assertEqual((car["driver_id"], car["kept_until"], car["free"]), (self.ann, DAY_ON, 2))
        self.assertEqual([(r["member_id"], r["kept_until"]) for r in car["riders"]], [(self.bob, None)])
        self.assertEqual(self.mails("car_gone"), [])
        self.assertEqual(self.take_duty("fire", self.cy)[0], 409)

    def test_nobody_else_can_have_what_is_kept(self):
        self.take_kit(self.bob, 1)
        self.take_kit(self.cy, 1)
        self.leave(self.walk, self.ann)
        self.assertEqual(self.take_kit(self.bob, 1)[0], 200)
        self.assertEqual(self.kit()["free"], 0)
        status, reply = self.take_kit(self.cy, 2)
        self.assertEqual((status, list(reply)), (409, ["message"]))
        status, reply = self.take_duty("fire", self.cy)
        self.assertEqual((status, list(reply)), (409, ["message"]))

    def test_nobody_new_can_get_into_a_kept_car_but_riders_may_get_out(self):
        self.leave(self.walk, self.ann)
        status, reply = self.ride(self.cy)
        self.assertEqual((status, list(reply)), (409, ["message"]))
        self.assertEqual(self.ride(self.bob)[0], 200)  # already in: nothing changes
        self.assertEqual(self.call("POST", f"/trips/{self.walk}/cars/{self.car}/ride", {"ride": False},
                                   who=self.bob)[0], 200)
        self.assertEqual(self.cars()[0]["riders"], [])
        self.assertEqual(len(self.mails("car_rider")), self.told)  # the driver is not going: nobody to tell

    def test_time_over_frees_it_and_the_mails_go_then(self):
        self.leave(self.walk, self.ann)
        self.at(BEFORE)
        self.assertEqual(self.kit()["free"], 2)
        self.assertEqual(self.mails("car_gone"), [])
        self.at(DAY_ON)
        self.assertEqual(self.kit()["free"], 3)
        self.assertEqual(self.duties()["fire"]["free"], 1)
        self.assertEqual(self.cars(), [])
        self.assertEqual(self.mailed("car_gone"), ["bob"])

    def test_a_rider_who_drops_out_mails_the_driver_when_the_time_is_over(self):
        self.leave(self.walk, self.bob)
        self.assertEqual(self.cars()[0]["free"], 2)
        self.assertEqual([(r["member_id"], r["kept_until"]) for r in self.cars()[0]["riders"]],
                         [(self.bob, DAY_ON)])
        self.assertEqual(len(self.mails("car_rider")), self.told)
        self.at(DAY_ON)
        self.assertEqual(self.cars()[0]["riders"], [])
        self.assertEqual(self.mailed("car_rider"), ["ann"] * (self.told + 1))

    def test_back_in_time_has_it_all_and_no_mail_is_sent(self):
        self.leave(self.walk, self.ann)
        self.at("2027-04-01T20:00:00Z")
        self.join(self.walk, self.ann)
        self.assertEqual(self.kit()["taken_by"][0]["kept_until"], None)
        self.assertEqual(self.duties()["fire"]["done_by"][0]["kept_until"], None)
        self.assertEqual(self.cars()[0]["kept_until"], None)
        self.at("2027-04-05T12:00:00Z")
        self.assertEqual(self.kit()["free"], 2)
        self.assertEqual(self.duties()["fire"]["free"], 0)
        self.assertEqual(self.cars()[0]["driver_id"], self.ann)
        self.assertEqual(self.mails("car_gone"), [])
        self.assertEqual(self.take_kit(self.ann, 1)[0], 200)

    def test_back_without_the_guest_has_only_a_places_kit(self):
        self.leave(self.walk, self.cy)
        self.join(self.walk, self.ann, guest="Gus")
        self.take_kit(self.ann, 2)
        self.assertEqual(self.kit()["free"], 1)
        self.leave(self.walk, self.ann)
        self.assertEqual(self.kit()["taken_by"][0]["count"], 2)
        self.assertEqual(self.kit()["free"], 1)
        self.join(self.walk, self.ann)  # back, but alone
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "going")
        self.assertEqual(self.kit()["taken_by"][0]["count"], 1)
        self.assertEqual(self.kit()["free"], 2)
        self.assertEqual(self.kit()["taken_by"][0]["kept_until"], None)

    def test_waiting_when_the_time_comes_is_free_then(self):
        self.leave(self.walk, self.ann)
        self.join(self.walk, self.di)  # takes ann's place
        self.join(self.walk, self.ann)
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "waiting")
        self.assertEqual(self.kit()["free"], 2)
        self.at(BEFORE)
        self.assertEqual(self.kit()["free"], 2)
        self.at(DAY_ON)
        self.assertEqual(self.kit()["free"], 3)
        self.assertEqual(self.duties()["fire"]["free"], 1)
        self.assertEqual(self.cars(), [])

    def test_coming_back_by_the_waiting_list_counts(self):
        self.join(self.walk, self.di)  # waiting
        self.leave(self.walk, self.ann)  # di moves up
        self.join(self.walk, self.ann)  # waiting again
        self.at("2027-04-01T18:00:00Z")
        self.leave(self.walk, self.cy)  # ann moves up, before the time is over
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "going")
        self.at("2027-04-03T12:00:00Z")
        self.assertEqual(self.kit()["free"], 2)
        self.assertEqual(self.cars()[0]["driver_id"], self.ann)

    def test_an_organiser_dropping_somebody_out_keeps_it_too(self):
        self.ok("POST", f"/trips/{self.walk}/dropout", {"member_id": self.ann})
        self.assertEqual(self.kit()["free"], 2)
        self.assertEqual(self.cars()[0]["kept_until"], DAY_ON)

    def test_those_with_something_kept_come_last(self):
        self.take_kit(self.bob, 1)
        self.take_duty("Washing up", self.ann)
        self.take_duty("Washing up", self.bob)
        self.leave(self.walk, self.ann)
        self.assertEqual([t["member_id"] for t in self.kit()["taken_by"]], [self.bob, self.ann])
        self.assertEqual([p["member_id"] for p in self.duties()["Washing up"]["done_by"]], [self.bob, self.ann])
        other = self.ok("POST", f"/trips/{self.walk}/cars", {"seats": 2, "from": "Hut", "leaves_at": LEAVES},
                        who=self.cy)
        self.assertEqual([c["id"] for c in self.cars()], [self.car, other["id"]][::-1])
        self.assertEqual([c["kept_until"] for c in self.cars()], [None, DAY_ON])

    def test_dropping_out_in_the_last_day_frees_at_once(self):
        self.at("2027-04-30T09:00:00Z")
        self.leave(self.walk, self.ann)
        self.assertEqual(self.kit()["free"], 3)
        self.assertEqual(self.cars(), [])
        self.assertEqual(self.mailed("car_gone"), ["bob"])

    def test_kept_only_until_a_day_before_the_start(self):
        self.at("2027-04-30T00:00:00Z")
        self.leave(self.walk, self.ann)
        self.assertEqual(self.kit()["taken_by"][0]["kept_until"], "2027-04-30T08:00:00Z")
        self.at("2027-04-30T08:00:00Z")
        self.assertEqual(self.kit()["free"], 3)

    # ----- letting go early -----------------------------------------------------------------------

    def test_an_organiser_lets_it_go(self):
        self.leave(self.walk, self.ann)
        self.assertEqual(self.release(self.ann, who=self.bob)[0], 403)
        self.assertEqual(self.release(self.ann), (200, {}))
        self.assertEqual(self.kit()["free"], 3)
        self.assertEqual(self.duties()["fire"]["free"], 1)
        self.assertEqual(self.cars(), [])
        self.assertEqual(self.mailed("car_gone"), ["bob"])
        status, reply = self.release(self.ann)
        self.assertEqual((status, list(reply)), (409, ["message"]))

    def test_release_refuses_those_with_nothing_kept(self):
        for member in (self.bob, self.di):
            status, reply = self.release(member)
            self.assertEqual((status, list(reply)), (409, ["message"]))
        self.assertEqual(self.release(999)[0], 404)
        self.assertEqual(self.release("x")[0], 400)

    def test_a_released_rider_mails_the_driver(self):
        self.leave(self.walk, self.bob)
        self.release(self.bob)
        self.assertEqual(self.mailed("car_rider"), ["ann"] * (self.told + 1))

    # ----- leaving in other ways ------------------------------------------------------------------

    def test_changing_trip_keeps_nothing(self):
        other = self.trip(title="Other", starts_at="2027-06-05T08:00:00Z")
        self.ok("POST", f"/trips/{self.walk}/transfer", {"to": other}, who=self.ann)
        self.assertEqual(self.kit()["free"], 3)
        self.assertEqual(self.cars(), [])

    def test_leaving_the_club_keeps_nothing(self):
        self.ok("DELETE", f"/members/{self.ann}")
        self.assertEqual(self.kit()["free"], 3)
        self.assertEqual(self.cars(), [])

    def test_leaving_the_club_while_kept_frees_at_once(self):
        self.leave(self.walk, self.ann)
        self.ok("DELETE", f"/members/{self.ann}")
        self.assertEqual(self.kit()["free"], 3)
        self.assertEqual(self.duties()["fire"]["free"], 1)
        self.assertEqual(self.cars(), [])
        self.assertEqual(self.mailed("car_gone"), ["bob"])

    def test_cancelling_while_kept_frees_at_once(self):
        self.leave(self.walk, self.ann)
        self.ok("POST", f"/trips/{self.walk}/cancel", {})
        self.assertEqual(self.kit()["free"], 3)
        self.ok("POST", f"/trips/{self.walk}/restore", {})
        self.assertEqual(self.kit()["free"], 3)
        self.assertEqual(self.cars(), [])
        self.assertEqual(self.release(self.ann)[0], 409)

    # ----- sheet and export -----------------------------------------------------------------------

    def test_sheet_ignores_what_is_only_kept(self):
        self.leave(self.walk, self.ann)
        text = self.ok("GET", f"/trips/{self.walk}/sheet")["text"]
        self.assertTrue(text.endswith("Kit: none\nfire: nobody\nWashing up: nobody\n"), text)
        self.take_kit(self.bob, 1)
        text = self.ok("GET", f"/trips/{self.walk}/sheet")["text"]
        self.assertIn("Kit: Helmet 1\n", text)

    def test_export_carries_it_and_an_old_export_loads(self):
        from club.records import ClubRecord
        self.leave(self.walk, self.ann)
        data = self.ok("GET", "/export")
        trip = [t for t in data["trips"] if t["id"] == self.walk][0]
        self.assertEqual(trip["kept"], [{"member_id": self.ann, "until": DAY_ON}])
        record = ClubRecord.from_dict(data)
        self.assertEqual([m for m in record.trips[self.walk].kept], [self.ann])
        for t in data["trips"]:
            del t["kept"]
        self.assertEqual(ClubRecord.from_dict(data).trips[self.walk].kept, {})

    def test_kept_survives_a_restart(self):
        self.leave(self.walk, self.ann)
        self.office.save_now()
        self.open()
        self.assertEqual(self.kit()["taken_by"][0]["kept_until"], DAY_ON)


if __name__ == "__main__":
    unittest.main()
