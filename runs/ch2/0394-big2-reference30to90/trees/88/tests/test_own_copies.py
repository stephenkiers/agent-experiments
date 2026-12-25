"""Change 87: a copy for yourself: mail about what you did yourself, and the `own_copies` switch."""

import json
import unittest

from club.records import ClubRecord
from support import AFTER, ClubTest

LEAVES = "2027-05-01T06:00:00Z"


class OwnCopiesTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip(places=5)
        self.other = self.trip(places=5, title="June walk")
        self.url = f"/trips/{self.walk}"

    def switch(self, who, value):
        self.ok("PATCH", "/me", {"own_copies": value}, who=who)

    def kinds(self, kind):
        return [m["to"].split("@")[0] for m in self.mails(kind)]

    # ----- the setting -----

    def test_setting_is_read_set_alone_and_with_others(self):
        self.assertIs(self.ok("GET", "/me", who=self.ann)["own_copies"], True)
        self.assertIs(self.ok("PATCH", "/me", {"own_copies": False}, who=self.ann)["own_copies"], False)
        self.assertIs(self.ok("GET", "/me", who=self.ann)["own_copies"], False)
        reply = self.ok("PATCH", "/me", {"own_copies": True, "known_as": "Annie"}, who=self.ann)
        self.assertEqual((reply["own_copies"], reply["known_as"]), (True, "Annie"))
        reply = self.ok("PATCH", "/me", {"known_as": "Ann"}, who=self.ann)  # left alone when not given
        self.assertIs(reply["own_copies"], True)
        self.switch(self.ann, False)
        self.assertIs(self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.ann)["own_copies"], False)

    def test_bad_values_are_refused_and_change_nothing(self):
        for bad in ("yes", 1, 0, None, [], {}):
            with self.subTest(bad=bad):
                status, reply = self.call("PATCH", "/me", {"own_copies": bad}, who=self.ann)
                self.assertEqual(status, 400)
                self.assertIsInstance(reply["message"], str)
        status, _ = self.call("PATCH", "/me", {"own_copies": "no", "known_as": "Zed"}, who=self.ann)
        self.assertEqual(status, 400)
        me = self.ok("GET", "/me", who=self.ann)
        self.assertEqual((me["own_copies"], me["known_as"]), (True, None))

    def test_export_carries_it_and_an_old_export_loads_with_copies_on(self):
        self.switch(self.bob, False)
        data = self.ok("GET", "/export")
        by_id = {m["id"]: m for m in data["members"]}
        self.assertIs(by_id[self.bob]["own_copies"], False)
        self.assertIs(by_id[self.ann]["own_copies"], True)
        self.assertIs(ClubRecord.from_dict(data).member(self.bob).own_copies, False)
        for member in data["members"]:
            del member["own_copies"]
        old = ClubRecord.from_dict(data)
        self.assertTrue(all(m.own_copies for m in old.members.values()))
        data.pop("exported_at", None)
        source = self.data / "export.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertIs(self.ok("GET", "/me", who=self.bob)["own_copies"], True)

    # ----- what a member does for themselves -----

    def test_a_member_who_changes_trip_gets_transferred(self):
        self.join(self.walk, self.ann)
        self.ok("POST", f"{self.url}/transfer", {"to": self.other}, who=self.ann)
        self.assertEqual(self.kinds("transferred"), ["ann"])
        body = self.mails("transferred")[0]["body"]
        self.assertIn("You have changed yourself from Peak walk", body)
        self.assertNotIn("An organiser", body)

    def test_an_organiser_changing_someone_still_says_so(self):
        self.join(self.walk, self.ann)
        self.ok("POST", f"{self.url}/transfer", {"to": self.other, "member_id": self.ann})
        self.assertEqual(self.kinds("transferred"), ["ann"])
        self.assertIn("An organiser has changed you from", self.mails("transferred")[0]["body"])

    def test_a_transfer_that_is_refused_sends_nothing(self):
        self.join(self.walk, self.ann)
        self.assertEqual(self.call("POST", f"{self.url}/transfer", {"to": self.walk}, who=self.ann)[0], 400)
        self.assertEqual(self.mails("transferred"), [])

    def test_guest_off_and_duty_for_oneself(self):
        self.ok("PATCH", self.url, {"duties": [{"name": "fire", "people": 2}]})
        self.join(self.walk, self.ann, guest="Gus")
        self.ok("POST", f"{self.url}/guest/remove", {}, who=self.ann)
        self.assertEqual(self.kinds("guest_off"), ["ann"])
        self.assertIn("You have taken your guest Gus off", self.mails("guest_off")[0]["body"])
        self.ok("POST", f"{self.url}/duties", {"name": "fire"}, who=self.ann)
        self.ok("POST", f"{self.url}/duties", {"name": "fire", "take": False}, who=self.ann)
        self.assertEqual(self.kinds("duty"), ["ann", "ann"])
        first, second = (m["body"] for m in self.mails("duty"))
        self.assertIn("You have put yourself down for the duty fire", first)
        self.assertIn("You have taken yourself off the duty fire", second)

    def test_a_call_that_changes_nothing_sends_nothing(self):
        self.ok("PATCH", self.url, {"duties": [{"name": "fire", "people": 2}]})
        self.join(self.walk, self.ann)
        self.ok("POST", f"{self.url}/duties", {"name": "fire", "take": False}, who=self.ann)  # not on it
        self.assertEqual(self.mails("duty"), [])
        self.assertEqual(self.call("POST", f"{self.url}/duties", {"name": "ice"}, who=self.ann)[0], 404)
        self.assertEqual(self.mails("duty"), [])

    def test_switched_off_a_member_is_left_out_of_their_own_doing(self):
        self.switch(self.ann, False)
        self.ok("PATCH", self.url, {"duties": [{"name": "fire", "people": 2}]})
        self.join(self.walk, self.ann, guest="Gus")
        self.ok("POST", f"{self.url}/guest/remove", {}, who=self.ann)
        self.ok("POST", f"{self.url}/duties", {"name": "fire"}, who=self.ann)
        self.ok("POST", f"{self.url}/transfer", {"to": self.other}, who=self.ann)
        for kind in ("guest_off", "duty", "transferred"):
            self.assertEqual(self.mails(kind), [], kind)
        # but mail for what someone else does is still theirs
        self.ok("POST", f"/trips/{self.other}/transfer", {"to": self.walk, "member_id": self.ann})
        self.assertEqual(self.kinds("transferred"), ["ann"])

    # ----- messages and the menu -----

    def test_the_sender_of_a_message_has_a_copy_when_it_is_for_them(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.ok("POST", f"{self.url}/messages", {"text": "Gaiters"})  # the organiser is not going
        self.assertEqual(sorted(self.kinds("message")), ["ann", "bob"])
        self.ok("PUT", f"{self.url}/leader", {"member_id": self.ann})
        self.ok("POST", f"{self.url}/messages", {"text": "Again"}, who=self.ann)
        self.assertEqual(sorted(self.kinds("message")), ["ann", "ann", "bob", "bob"])

    def test_a_sender_it_is_not_for_gets_none_and_one_who_switched_off_gets_none(self):
        self.join(self.walk, self.ann)
        self.ok("POST", f"{self.url}/messages", {"text": "Waiters", "to": "waiting"})
        self.assertEqual(self.mails("message"), [])
        self.switch(self.ann, False)
        self.ok("PUT", f"{self.url}/leader", {"member_id": self.ann})
        self.ok("POST", f"{self.url}/messages", {"text": "Hi"}, who=self.ann)
        self.assertEqual(self.mails("message"), [])

    def test_the_sender_of_a_menu_who_is_going_has_it_and_is_counted(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner"})
        self.ok("PUT", f"{self.url}/leader", {"member_id": self.ann})
        self.assertEqual(self.ok("POST", f"{self.url}/menu", {}, who=self.ann), {"sent": 2})
        self.assertEqual(sorted(self.kinds("menu")), ["ann", "bob"])
        self.switch(self.ann, False)
        self.assertEqual(self.ok("POST", f"{self.url}/menu", {}, who=self.ann), {"sent": 1})
        self.assertEqual(sorted(self.kinds("menu")), ["ann", "bob", "bob"])

    def test_a_menu_sender_who_is_not_going_is_not_mailed(self):
        self.join(self.walk, self.bob)
        self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner"})
        self.assertEqual(self.ok("POST", f"{self.url}/menu", {}), {"sent": 1})
        self.assertEqual(self.kinds("menu"), ["bob"])

    # ----- missing -----

    def test_asking_what_is_missing_counts_the_caller_when_theirs_is(self):
        self.ok("PATCH", "/members/1", {"phone": ""})
        self.join(self.walk, 1)
        self.join(self.walk, self.ann)
        self.ok("PATCH", f"/members/{self.ann}", {"phone": ""})
        self.assertEqual(self.ok("POST", f"{self.url}/missing/ask"), {"asked": 2})
        self.assertEqual(sorted(self.kinds("missing")), ["ann", "boss"])
        self.ok("PATCH", "/me", {"own_copies": False})
        self.set_time("2027-04-03T12:00:00Z")
        self.assertEqual(self.ok("POST", f"{self.url}/missing/ask"), {"asked": 1})
        self.assertEqual(sorted(self.kinds("missing")), ["ann", "ann", "boss"])

    # ----- cars -----

    def lift_for_an_organiser(self):
        """The organiser, going on `other` with a seat in bob's car; takes that car away."""
        self.join(self.other, 1)
        self.join(self.other, self.bob)
        car = self.ok("POST", f"/trips/{self.other}/cars", {"seats": 3, "from": "Hall", "leaves_at": LEAVES},
                      who=self.bob)["id"]
        self.ok("POST", f"/trips/{self.other}/cars/{car}/ride", {})
        self.ok("DELETE", f"/trips/{self.other}/cars/{car}")

    def test_a_rider_gets_car_gone_also_for_their_own_doing_as_an_organiser(self):
        self.lift_for_an_organiser()
        self.assertEqual(self.kinds("car_gone"), ["boss"])
        self.assertEqual(self.kinds("car_rider"), ["bob"])  # bob, the driver, was told of the seat taken

    def test_switched_off_the_organiser_is_left_out_of_their_own_car_doing(self):
        self.switch(1, False)
        self.lift_for_an_organiser()
        self.assertEqual(self.mails("car_gone"), [])
        self.assertEqual(self.kinds("car_rider"), ["bob"])  # still told when it is another's doing

    # ----- board -----

    def test_board_copy_only_for_someone_who_asked(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        path = f"{self.url}/board"
        self.ok("POST", path, {"text": "Hello"}, who=self.ann)
        self.assertEqual(self.mails("board"), [])  # did not ask
        self.ok("PUT", path + "/tell", {"tell": True}, who=self.ann)
        self.ok("POST", path, {"text": "Again"}, who=self.ann)
        self.assertEqual(self.kinds("board"), ["ann"])
        self.switch(self.ann, False)
        self.ok("POST", path, {"text": "Third"}, who=self.ann)
        self.assertEqual(self.kinds("board"), ["ann"])

    # ----- part_paid -----

    def settled(self):
        self.join(self.walk, 1)
        self.join(self.walk, self.bob)
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": 280})  # the organiser paid
        self.set_time(AFTER)
        self.ok("POST", f"{self.url}/settle", {})

    def test_organiser_marking_a_part_paid_to_themselves_gets_part_paid(self):
        self.settled()
        self.ok("POST", f"{self.url}/settlement/paid", {"from": self.bob, "to": 1, "amount": 10})
        self.assertEqual(self.kinds("part_paid"), ["boss"])
        self.ok("POST", f"{self.url}/settlement/paid", {"to": 1, "amount": 10}, who=self.bob)  # bob's, as before
        self.assertEqual(self.kinds("part_paid"), ["boss", "boss"])

    def test_switched_off_they_do_not(self):
        self.settled()
        self.switch(1, False)
        self.ok("POST", f"{self.url}/settlement/paid", {"from": self.bob, "to": 1, "amount": 10})
        self.assertEqual(self.mails("part_paid"), [])
        self.ok("POST", f"{self.url}/settlement/paid", {"to": 1, "amount": 10}, who=self.bob)
        self.assertEqual(self.kinds("part_paid"), ["boss"])


if __name__ == "__main__":
    unittest.main()
