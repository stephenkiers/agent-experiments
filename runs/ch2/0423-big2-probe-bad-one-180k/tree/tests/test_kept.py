"""A day to change your mind: what a person who drops out had taken is kept for them."""

import json
import unittest

from support import NOW, START, ClubTest

LEAVES = "2027-05-01T06:00:00Z"
UNTIL = "2027-04-02T12:00:00Z"        # a day after NOW
LATER = "2027-04-03T00:00:00Z"


class KeptTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.walk = self.ok("POST", "/trips", {
            "title": "Ice", "starts_at": START, "places": 6, "kit": [{"name": "Helmet", "count": 3}],
            "duties": [{"name": "Fire", "people": 1}]})["id"]
        self.url = f"/trips/{self.walk}"
        for who in (self.ann, self.bob, self.cat):
            self.join(self.walk, who)

    def take(self, who, name="Helmet", count=1):
        return self.ok("POST", self.url + "/kit/take", {"name": name, "count": count}, who=who)

    def free(self):
        return {i["name"]: i["free"] for i in self.ok("GET", self.url, who=self.dan)["kit"]}

    def duty(self, who, name="Fire"):
        return self.call("POST", self.url + "/duties", {"name": name}, who=who)

    def offer(self, who, seats=3):
        return self.ok("POST", self.url + "/cars", {"seats": seats, "from": "Station", "leaves_at": LEAVES},
                       who=who)["id"]

    def ride(self, who, car, **body):
        return self.call("POST", f"{self.url}/cars/{car}/ride", body, who=who)

    def cars(self):
        return self.ok("GET", self.url + "/cars")["cars"]

    def holders(self):
        return self.ok("GET", self.url + "/kit")["kit"][0]["taken_by"]

    # ----- kit -----------------------------------------------------------------------------------

    def test_kit_is_kept_for_a_day_then_free(self):
        self.take(self.ann)
        self.take(self.bob)
        self.leave(self.walk, self.ann)
        self.assertEqual(self.free(), {"Helmet": 1})
        self.assertEqual([(h["member_id"], h["kept_until"]) for h in self.holders()],
                         [(self.bob, None), (self.ann, UNTIL)])
        self.take(self.cat)
        self.assertEqual(self.free(), {"Helmet": 0})
        self.assertEqual(self.call("POST", self.url + "/kit/take", {"name": "Helmet", "count": 1}, who=self.dan)[0],
                         409)
        self.at("2027-04-02T11:59:00Z")
        self.assertEqual(self.free(), {"Helmet": 0})
        self.at("2027-04-02T12:00:00Z")
        self.assertEqual(self.free(), {"Helmet": 1})
        self.assertEqual([h["member_id"] for h in self.holders()], [self.bob, self.cat])

    def test_going_again_has_it_all_less_what_is_too_much(self):
        self.join(self.walk, self.dan, guest="Gus")
        self.take(self.dan, count=2)
        self.leave(self.walk, self.dan)
        self.assertEqual(self.free(), {"Helmet": 1})
        self.join(self.walk, self.dan)
        self.assertEqual(self.free(), {"Helmet": 2})   # one for one booking, no guest now
        self.assertEqual(self.holders()[0]["kept_until"], None)
        self.at(LATER)
        self.assertEqual(self.free(), {"Helmet": 2})

    def test_going_again_through_the_organiser(self):
        self.take(self.ann)
        self.ok("POST", self.url + "/dropout", {"member_id": self.ann})
        self.ok("POST", self.url + "/signup", {"member_id": self.ann})
        self.at(LATER)
        self.assertEqual(self.free(), {"Helmet": 2})
        self.assertEqual(self.holders()[0]["kept_until"], None)

    def test_only_waiting_when_the_time_comes(self):
        full = self.ok("POST", "/trips", {"title": "Small", "starts_at": START, "places": 2,
                                          "kit": [{"name": "Helmet", "count": 2}]})["id"]
        self.join(full, self.ann)
        self.join(full, self.bob)
        self.ok("POST", f"/trips/{full}/kit/take", {"name": "Helmet", "count": 1}, who=self.ann)
        self.leave(full, self.ann)
        self.join(full, self.cat)                     # takes the place
        self.join(full, self.ann)                     # only waiting
        self.at(LATER)
        rows = self.ok("GET", f"/trips/{full}/kit")["kit"]
        self.assertEqual((rows[0]["free"], rows[0]["taken_by"]), (2, []))

    def test_waiting_in_the_meantime_then_a_place_before_the_time(self):
        full = self.ok("POST", "/trips", {"title": "Small", "starts_at": START, "places": 2,
                                          "kit": [{"name": "Helmet", "count": 2}]})["id"]
        self.join(full, self.ann)
        self.join(full, self.bob)
        self.ok("POST", f"/trips/{full}/kit/take", {"name": "Helmet", "count": 1}, who=self.ann)
        self.leave(full, self.ann)
        self.join(full, self.cat)
        self.join(full, self.ann)
        self.leave(full, self.cat)                    # ann moves up
        self.at("2027-04-01T13:00:00Z")
        rows = self.ok("GET", f"/trips/{full}/kit")["kit"]
        self.assertEqual(rows[0]["free"], 1)
        self.assertIsNone(rows[0]["taken_by"][0]["kept_until"])

    def test_the_time_is_a_day_before_the_start_at_most(self):
        soon = self.ok("POST", "/trips", {"title": "Soon", "starts_at": "2027-04-02T20:00:00Z", "places": 5,
                                          "kit": [{"name": "Helmet", "count": 3}]})["id"]
        self.join(soon, self.ann)
        self.ok("POST", f"/trips/{soon}/kit/take", {"name": "Helmet", "count": 1}, who=self.ann)
        self.leave(soon, self.ann)
        held = self.ok("GET", f"/trips/{soon}/kit")["kit"][0]["taken_by"]
        self.assertEqual(held[0]["kept_until"], "2027-04-01T20:00:00Z")

    def test_in_the_last_day_there_is_nothing_to_wait_for(self):
        close = self.ok("POST", "/trips", {"title": "Close", "starts_at": "2027-04-02T08:00:00Z", "places": 5,
                                           "kit": [{"name": "Helmet", "count": 3}]})["id"]
        self.join(close, self.ann)
        self.ok("POST", f"/trips/{close}/kit/take", {"name": "Helmet", "count": 1}, who=self.ann)
        self.leave(close, self.ann)
        self.assertEqual(self.ok("GET", f"/trips/{close}/kit")["kit"][0]["free"], 3)

    def test_nothing_taken_nothing_kept(self):
        self.leave(self.walk, self.ann)
        self.assertEqual(self.refused(409, "POST", self.url + "/kept/release", {"member_id": self.ann}),
                         "Nothing is kept for this person on this trip.")

    # ----- duties -----------------------------------------------------------------------------------

    def test_duty_is_kept(self):
        self.assertEqual(self.duty(self.ann)[0], 200)
        self.leave(self.walk, self.ann)
        shown = self.ok("GET", self.url + "/duties")["duties"][0]
        self.assertEqual((shown["free"], shown["done_by"][0]["kept_until"]), (0, UNTIL))
        self.assertEqual(self.duty(self.bob)[0], 409)
        self.assertTrue(self.ok("GET", self.url + "/sheet")["text"].endswith("Fire: nobody"))
        self.at(LATER)
        self.assertEqual(self.ok("GET", self.url + "/duties")["duties"][0]["free"], 1)
        self.assertEqual(self.duty(self.bob)[0], 200)

    def test_duty_back_again(self):
        self.duty(self.ann)
        self.leave(self.walk, self.ann)
        self.join(self.walk, self.ann)
        self.assertEqual(self.ok("GET", self.url + "/duties")["duties"][0]["done_by"][0]["kept_until"], None)

    def test_sheet_leaves_out_kept_kit(self):
        self.take(self.ann)
        self.take(self.bob, count=1)
        self.assertIn("Kit: Helmet 2", self.ok("GET", self.url + "/sheet")["text"])
        self.leave(self.walk, self.ann)
        self.assertIn("Kit: Helmet 1", self.ok("GET", self.url + "/sheet")["text"])

    # ----- cars -------------------------------------------------------------------------------------

    def test_a_kept_car(self):
        car = self.offer(self.ann)
        self.assertEqual(self.ride(self.bob, car)[0], 200)
        self.leave(self.walk, self.ann)
        self.assertEqual(self.mailed("car_gone"), [])
        shown = self.cars()
        self.assertEqual((shown[0]["kept_until"], shown[0]["free"]), (UNTIL, 2))
        self.assertEqual(self.ride(self.cat, car)[0], 409)
        self.assertEqual(self.ride(self.bob, car, ride=False)[0], 200)
        self.at(LATER)
        self.assertEqual(self.cars(), [])

    def test_the_mails_come_when_the_time_is_over(self):
        car = self.offer(self.ann)
        self.ride(self.bob, car)
        self.leave(self.walk, self.ann)
        self.assertEqual(self.mailed("car_gone"), [])
        self.at(LATER)
        self.assertEqual(self.mailed("car_gone"), ["bob"])

    def test_no_mail_when_back_by_then(self):
        car = self.offer(self.ann)
        self.ride(self.bob, car)
        self.leave(self.walk, self.ann)
        self.join(self.walk, self.ann)
        self.at(LATER)
        self.assertEqual(self.mailed("car_gone"), [])
        self.assertEqual(len(self.cars()), 1)
        self.assertEqual(self.cars()[0]["kept_until"], None)

    def test_a_kept_seat(self):
        car = self.offer(self.ann)
        self.ride(self.bob, car)
        self.ride(self.cat, car)
        mails = len(self.mails("car_rider"))
        self.leave(self.walk, self.bob)
        self.assertEqual(len(self.mails("car_rider")), mails)
        riders = self.cars()[0]["riders"]
        self.assertEqual([(r["member_id"], r["kept_until"]) for r in riders], [(self.cat, None), (self.bob, UNTIL)])
        self.assertEqual(self.cars()[0]["free"], 1)
        self.at(LATER)
        self.assertEqual(len(self.mails("car_rider")), mails + 1)
        self.assertEqual([r["member_id"] for r in self.cars()[0]["riders"]], [self.cat])

    def test_a_returning_rider_has_the_seats_of_the_booking(self):
        self.join(self.walk, self.dan, guest="Gus")
        car = self.offer(self.ann, seats=4)
        self.ride(self.dan, car)
        self.assertEqual(self.cars()[0]["riders"][0]["seats"], 2)
        self.leave(self.walk, self.dan)
        self.join(self.walk, self.dan)
        self.assertEqual(self.cars()[0]["riders"][0]["seats"], 1)

    # ----- freeing it at once -----------------------------------------------------------------------

    def test_release(self):
        self.take(self.ann)
        car = self.offer(self.bob)
        self.ride(self.cat, car)
        self.leave(self.walk, self.cat)
        self.leave(self.walk, self.ann)
        self.assertEqual(self.free(), {"Helmet": 2})
        self.refused(403, "POST", self.url + "/kept/release", {"member_id": self.ann}, who=self.bob)
        self.refused(400, "POST", self.url + "/kept/release", {"member_id": "x"})
        self.refused(404, "POST", self.url + "/kept/release", {"member_id": 999})
        self.refused(404, "POST", "/trips/99/kept/release", {"member_id": self.ann})
        self.assertEqual(self.call("POST", self.url + "/kept/release", {"member_id": self.ann})[0], 200)
        self.assertEqual(self.free(), {"Helmet": 3})
        before = len(self.mails("car_rider"))
        self.ok("POST", self.url + "/kept/release", {"member_id": self.cat})
        self.assertEqual(len(self.mails("car_rider")), before + 1)
        self.assertEqual(self.cars()[0]["riders"], [])
        self.refused(409, "POST", self.url + "/kept/release", {"member_id": self.ann})

    # ----- other ways of leaving --------------------------------------------------------------------

    def test_leaving_the_club_frees_at_once(self):
        self.take(self.ann)
        self.leave(self.walk, self.ann)
        self.ok("DELETE", f"/members/{self.ann}")
        self.assertEqual(self.free(), {"Helmet": 3})
        self.assertEqual(self.holders(), [])

    def test_leaving_the_club_while_kept(self):
        self.take(self.ann)
        self.leave(self.walk, self.ann)
        self.assertEqual(self.free(), {"Helmet": 2})
        self.ok("DELETE", f"/members/{self.ann}")
        self.assertEqual(self.free(), {"Helmet": 3})

    def test_cancelling_frees_at_once(self):
        self.take(self.ann)
        self.leave(self.walk, self.ann)
        self.ok("POST", self.url + "/cancel", {})
        self.assertEqual(self.free(), {"Helmet": 3})
        self.assertEqual(self.ok("GET", "/export")["trips"][0]["kept"], {})

    def test_moving_to_another_trip_keeps_nothing(self):
        other = self.trip()
        self.take(self.ann)
        status, _ = self.call("POST", self.url + "/transfer", {"to": other}, who=self.ann)
        self.assertEqual(status, 200)
        self.assertEqual(self.free(), {"Helmet": 3})

    # ----- export ---------------------------------------------------------------------------------

    def test_export_and_old_export(self):
        self.take(self.ann)
        self.leave(self.walk, self.ann)
        data = self.ok("GET", "/export")
        self.assertEqual(data["trips"][0]["kept"], {str(self.ann): UNTIL})
        data.pop("exported_at", None)
        for one in data["trips"]:
            one.pop("kept")
        path = self.data / "old.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        self.assertEqual(self.ok("GET", "/export")["trips"][0]["kept"], {})


if __name__ == "__main__":
    unittest.main()
