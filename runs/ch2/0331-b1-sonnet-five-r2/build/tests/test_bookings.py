import json
import unittest
from concurrent.futures import ThreadPoolExecutor

from test_foundation import BOSS, wait_for
from test_members import MembersBase

START = "2027-06-10T09:00:00Z"
LATE = "2027-06-09T12:00:00Z"


class BookingBase(MembersBase):
    def setUp(self):
        super().setUp()
        self.env["AUTH"] = "header"
        self.start()
        self.ids = {}

    def boss(self, method, path, body=None):
        return self.call(method, path, body=body, email=BOSS)

    def members(self, *names):
        for name in names:
            reply = self.boss("POST", "/members", {"email": f"{name}@x.org", "name": f"{name.title()} Oak"})[1]
            self.ids[name] = reply["id"]

    def trip(self, places):
        self.id = self.boss("POST", "/trips", {"title": "Fell", "starts_at": START, "places": places})[1]["id"]

    def act(self, who, action="signup", body=None, method="POST"):
        status, reply = self.call(method, f"/trips/{self.id}/{action}", body=body or {}, email=f"{who}@x.org")
        return reply if status == 200 else reply["error"]

    def see(self, who=None):
        email = f"{who}@x.org" if who else BOSS
        return self.call("GET", f"/trips/{self.id}", email=email)[1]

    def names(self, key):
        return [p["name"].split()[0].lower() for p in self.see()[key]]

    def mailed(self, kind):
        return sorted(m["to"].split("@")[0] for m in self.outbox() if m["kind"] == kind)


GOING, NONE = {"status": "going"}, {"status": "none"}


def waiting(position):
    return {"status": "waiting", "position": position}


class BookingTest(BookingBase):
    def test_queue_guests_promotion_and_repeats(self):
        self.members("ann", "bob", "cat", "dan")
        self.trip(2)
        self.assertEqual(self.act("ann"), GOING)
        self.assertEqual(self.act("ann"), GOING)
        self.assertEqual(self.act("bob"), GOING)
        self.assertEqual(self.act("cat", body={"guest_name": "Gus"}), waiting(1))
        self.assertEqual(self.act("dan"), waiting(2))
        self.assertEqual(self.act("ann", body={"guest_name": "Al"}), "trip_full")
        self.assertEqual(self.act("ann", "dropout"), NONE)
        self.assertEqual(self.act("ann", "dropout"), NONE)
        self.assertEqual((self.names("going"), self.names("waiting")), (["bob", "dan"], ["cat"]))
        self.assertEqual(self.mailed("promoted"), ["dan"])
        self.assertEqual(self.mailed("dropout"), ["ann"])
        self.act("dan", "dropout")
        self.assertEqual(self.see("cat")["me"], waiting(1))  # one place is not two
        self.act("bob", "dropout")
        self.assertEqual(self.see("cat")["me"], GOING)
        self.assertEqual(self.see("cat")["going"], [{"name": "Cat O. + guest"}])
        self.assertEqual(self.see()["places_taken"], 2)
        self.assertEqual(self.act("cat", "guest", method="DELETE"), GOING)
        self.assertEqual(self.see()["places_taken"], 1)
        self.assertEqual(self.act("cat", body={"guest_name": "Gus"}), GOING)
        self.assertEqual(self.act("cat", body={"guest_name": "Zed"}), "guest_limit")
        self.assertEqual(self.mailed("contact_notice"), [])

    def test_late_window_offers(self):
        self.members("ann", "bob", "cat", "dan", "eve")
        self.trip(2)
        self.act("ann")
        self.act("bob")
        self.act("cat", body={"guest_name": "Gus"})
        self.act("dan")
        self.clock(LATE)
        self.act("ann", "dropout")
        self.assertEqual(self.mailed("offer"), ["dan"])
        self.assertEqual(self.mailed("contact_notice"), ["boss"])
        self.assertEqual(self.see("dan")["me"], {"status": "offered"})
        self.assertEqual(self.see("cat")["me"], waiting(1))
        self.assertEqual(self.act("cat", "accept"), "place_gone")
        self.assertEqual(self.act("eve"), waiting(3))  # no jumping in
        self.assertEqual(self.act("eve", "accept"), GOING)
        self.assertEqual(self.act("eve", "accept"), GOING)
        self.assertEqual(self.act("dan", "accept"), "place_gone")
        self.assertEqual(self.see("dan")["me"], waiting(2))
        self.act("bob", "dropout")
        self.act("eve", "dropout")
        self.assertEqual(self.see("cat")["me"], {"status": "offered"})
        self.assertEqual(self.act("cat", "accept"), GOING)
        self.assertEqual(self.see()["places_taken"], 2)

    def test_places_switch_off_behalf_and_closed_trips(self):
        self.members("ann", "bob", "cat")
        self.trip(1)
        for name in ("ann", "bob", "cat"):
            self.boss("POST", f"/trips/{self.id}/signup", {"member_id": self.ids[name]})
        self.assertEqual(self.act("ann", body={"member_id": self.ids["bob"]}), "not_allowed")
        self.boss("PATCH", f"/trips/{self.id}", {"places": 2})
        self.assertEqual(self.names("going"), ["ann", "bob"])
        self.boss("DELETE", f"/members/{self.ids['ann']}")
        self.assertEqual((self.names("going"), self.names("waiting")), (["bob", "cat"], []))
        self.assertEqual(self.mailed("dropout"), [])
        log = self.boss("GET", "/log")[1]["log"]
        self.assertEqual([(e["by"], e["member"]) for e in log if e["action"] == "signup"],
                         [(BOSS, f"{n}@x.org") for n in ("ann", "bob", "cat")])
        self.clock(START)
        self.assertEqual(self.act("bob", "dropout"), "trip_started")
        self.assertEqual(self.act("bob"), "trip_started")
        self.clock(LATE)
        self.boss("POST", f"/trips/{self.id}/cancel")
        self.assertEqual(self.act("bob", "accept"), "trip_cancelled")

    def test_one_winner_for_the_last_place(self):
        names = [f"m{i}" for i in range(20)]
        self.members(*names)
        self.trip(1)
        with ThreadPoolExecutor(20) as pool:
            replies = list(pool.map(self.act, names))
        self.assertEqual(replies.count(GOING), 1, json.dumps(replies))
        self.assertEqual(sorted(r["position"] for r in replies if r != GOING), list(range(1, 20)))
        wait_for(lambda: len(self.mailed("waiting")) == 19)


if __name__ == "__main__":
    unittest.main()
