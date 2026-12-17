import threading
import unittest

from test_foundation import ORGANISER
from test_trips import TripCase

SOON = "2027-05-31T09:00:00Z"  # 23 hours before the trip


class BookingCase(TripCase):
    def setUp(self):
        super().setUp()
        self.cat = self.login("cat@x.org")
        self.add(self.boss, "dan@x.org", name="Dan")                    # 4
        self.dan = self.login("dan@x.org")

    def act(self, who, action="signup", **body):
        method = "DELETE" if action == "guest" else "POST"
        status, reply = self.call(method, f"/trips/1/{action}", who, body)
        return reply.get("status", reply.get("error"))

    def me(self, who):
        return self.trip(who)["me"]

    def late(self):
        self.write("now.txt", SOON)

    def to(self, kind):
        return sorted(m["to"] for m in self.mail(kind))


class Booking(BookingCase):
    def test_queue_promotion_and_repeats(self):
        self.make(places=1)
        self.assertEqual(self.act(self.ann), "going")
        self.assertEqual(self.act(self.ann), "going")
        self.assertEqual(self.call("POST", "/trips/1/signup", self.cat, {})[1],
                         {"status": "waiting", "position": 1})
        self.act(self.dan)
        self.assertEqual(self.me(self.dan), {"status": "waiting", "position": 2})
        self.assertEqual(self.act(self.ann, "dropout"), "none")
        self.assertEqual(self.act(self.ann, "dropout"), "none")
        self.assertEqual(self.me(self.cat), {"status": "going"})
        self.assertEqual(self.to("promoted"), ["cat@x.org"])
        self.assertEqual(self.to("contact_notice"), [])
        self.assertEqual(self.actions()[1:], ["signup"] * 3 + ["dropout"])

    def test_pair_is_passed_over_but_keeps_spot(self):
        self.make(places=2)
        self.act(self.ann)
        self.act(self.boss)
        self.assertEqual(self.act(self.cat, guest_name="Gus"), "waiting")
        self.act(self.dan)
        self.act(self.ann, "dropout")
        self.assertEqual(self.me(self.dan), {"status": "going"})
        self.assertEqual(self.me(self.cat), {"status": "waiting", "position": 1})
        self.assertEqual(self.trip()["waiting_count"], 2)
        self.patch({"places": 4})
        self.assertEqual(self.me(self.cat), {"status": "going"})
        self.assertEqual(self.trip()["places_taken"], 4)

    def test_guests(self):
        self.make(places=2)
        self.act(self.ann)
        self.assertEqual(self.act(self.ann, guest_name="Gus"), "going")
        self.assertEqual(self.act(self.ann, guest_name="gus"), "going")
        self.assertEqual(self.act(self.ann, guest_name="Hal"), "guest_limit")
        self.act(self.cat)
        self.assertEqual(self.act(self.cat, guest_name="Ida"), "waiting")
        self.assertEqual(self.act(self.cat, "guest"), "waiting")
        self.assertEqual(self.act(self.ann, "guest"), "going")
        self.assertEqual(self.me(self.cat), {"status": "going"})
        self.assertEqual(self.act(self.ann, guest_name="Gus"), "trip_full")
        self.assertEqual(self.trip()["places_taken"], 2)

    def test_late_window_first_to_accept(self):
        self.make(places=1)
        self.act(self.ann)
        self.act(self.cat)
        self.late()
        self.assertEqual(self.act(self.cat, "accept"), "place_gone")
        self.act(self.ann, "dropout")
        self.assertEqual(self.to("contact_notice"), [ORGANISER])
        self.assertEqual(self.act(self.dan), "waiting")  # no jumping the queue
        self.assertEqual(self.me(self.cat), {"status": "offered"})
        self.assertEqual(self.me(self.dan), {"status": "offered"})
        self.assertEqual(self.to("offer"), ["cat@x.org", "dan@x.org"])
        self.assertEqual(self.act(self.dan, "accept"), "going")
        self.assertEqual(self.act(self.dan, "accept"), "going")
        self.assertEqual(self.act(self.cat, "accept"), "place_gone")
        self.assertEqual(self.me(self.cat), {"status": "waiting", "position": 1})
        self.assertEqual(len(self.to("contact_notice")), 2)

    def test_on_behalf_switch_off_and_refusals(self):
        self.make(places=1)
        self.assertEqual(self.act(self.ann, member_id=3), "not_allowed")
        self.assertEqual(self.act(self.boss, member_id=99), "not_found")
        self.assertEqual(self.act(self.boss, member_id=2), "going")
        self.act(self.cat)
        self.assertEqual(self.to("signup"), ["ann@x.org"])
        self.call("DELETE", "/members/2", self.boss)
        self.assertEqual(self.me(self.cat), {"status": "going"})
        self.assertEqual(self.act(self.boss, member_id=2), "not_found")
        self.later(days=60)
        for action in ("signup", "dropout", "accept", "guest"):
            self.assertEqual(self.act(self.cat, action), "trip_started", action)
        self.make(starts_at="2027-09-01T08:00:00Z")
        self.call("POST", "/trips/2/cancel", self.boss)
        self.assertEqual(self.call("POST", "/trips/2/signup", self.cat, {})[1]["error"],
                         "trip_cancelled")

    def test_race_for_the_last_place(self):
        self.make(places=1)
        people = [self.boss, self.ann, self.cat, self.dan]
        replies = []
        threads = [threading.Thread(target=lambda w=w: replies.append(self.act(w)))
                   for w in people]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(sorted(replies), ["going"] + ["waiting"] * 3)
        self.assertEqual(self.trip()["places_taken"], 1)


if __name__ == "__main__":
    unittest.main()
