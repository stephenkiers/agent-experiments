import json

from support import ClubTest, START


class OwnCopies(ClubTest):
    config = {"meal_answers_close_day_before": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy = self.members("Ann Lee", "Bob Ray", "Cy Dee")
        self.walk = self.trip(places=5)
        self.url = f"/trips/{self.walk}"
        for m in (self.ann, self.bob, self.cy):
            self.join(self.walk, m)

    def copies(self, who, value):
        return self.ok("PATCH", "/me", {"own_copies": value}, who=who)

    # ----- the setting ---------------------------------------------------------------------------

    def test_default_and_patch(self):
        self.assertIs(self.ok("GET", "/me", who=self.ann)["own_copies"], True)
        self.assertIs(self.copies(self.ann, False)["own_copies"], False)
        self.assertIs(self.ok("GET", "/me", who=self.ann)["own_copies"], False)
        self.ok("PATCH", "/me", {"own_copies": True, "known_as": "Annie"}, who=self.ann)
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["known_as"], "Annie")
        self.assertIs(self.ok("GET", "/me", who=self.ann)["own_copies"], True)

    def test_bad_values(self):
        for bad in ("yes", 1, 0, None, [], "false"):
            self.refused(400, "PATCH", "/me", {"own_copies": bad}, who=self.ann)
        self.assertIs(self.ok("GET", "/me", who=self.ann)["own_copies"], True)
        self.refused(400, "PATCH", "/me", {}, who=self.ann)

    def test_export_and_old_export(self):
        self.copies(self.bob, False)
        exported = self.ok("GET", "/export")
        by_id = {m["id"]: m for m in exported["members"]}
        self.assertIs(by_id[self.bob]["own_copies"], False)
        self.assertIs(by_id[self.ann]["own_copies"], True)
        for m in exported["members"]:
            m.pop("own_copies")
        source = self.data / "old.json"
        source.write_text(json.dumps(exported))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.open(IMPORT_FILE=str(source))
        self.assertIs(self.ok("GET", "/me", who=self.bob)["own_copies"], True)

    # ----- the copies ----------------------------------------------------------------------------

    def test_message_sender_among_readers(self):
        self.ok("PUT", f"{self.url}/leader", {"member_id": self.ann})
        self.ok("POST", f"{self.url}/messages", {"text": "Bring tea"}, who=self.ann)
        self.assertEqual(sorted(self.mailed("message")), ["ann", "bob", "cy"])

    def test_message_sender_without_copies(self):
        self.copies(self.ann, False)
        self.ok("PUT", f"{self.url}/leader", {"member_id": self.ann})
        self.ok("POST", f"{self.url}/messages", {"text": "Bring tea"}, who=self.ann)
        self.assertEqual(sorted(self.mailed("message")), ["bob", "cy"])

    def test_menu_to_a_sender_who_is_going(self):
        self.ok("POST", f"{self.url}/meals", {"name": "Soup", "kind": "lunch"})
        self.ok("PUT", f"{self.url}/leader", {"member_id": self.ann})
        reply = self.ok("POST", f"{self.url}/menu", {}, who=self.ann)
        self.assertEqual(reply, {"sent": 3})
        self.assertEqual(sorted(self.mailed("menu")), ["ann", "bob", "cy"])

    def test_menu_without_copies_counts_less(self):
        self.ok("POST", f"{self.url}/meals", {"name": "Soup", "kind": "lunch"})
        self.ok("PUT", f"{self.url}/leader", {"member_id": self.ann})
        self.copies(self.ann, False)
        self.assertEqual(self.ok("POST", f"{self.url}/menu", {}, who=self.ann), {"sent": 2})
        self.assertEqual(sorted(self.mailed("menu")), ["bob", "cy"])

    def test_missing_asker_with_something_missing(self):
        phoneless = self.member("Dee Fox", phone="")
        self.join(self.walk, phoneless)
        for m in (self.ann, self.bob, self.cy, phoneless):
            self.ok("PUT", "/me/emergency", {"name": "Sam", "phone": "0700 111"}, who=m)
        self.ok("PUT", f"{self.url}/leader", {"member_id": phoneless})
        self.assertEqual(self.ok("POST", f"{self.url}/missing/ask", {}, who=phoneless), {"asked": 1})
        self.assertEqual(self.mailed("missing"), ["dee"])

    def test_missing_asker_without_copies(self):
        phoneless = self.member("Dee Fox", phone="")
        self.join(self.walk, phoneless)
        for m in (self.ann, self.bob, self.cy, phoneless):
            self.ok("PUT", "/me/emergency", {"name": "Sam", "phone": "0700 111"}, who=m)
        self.ok("PUT", f"{self.url}/leader", {"member_id": phoneless})
        self.copies(phoneless, False)
        self.assertEqual(self.ok("POST", f"{self.url}/missing/ask", {}, who=phoneless), {"asked": 0})
        self.assertEqual(self.mails("missing"), [])

    def test_own_duty(self):
        self.ok("PATCH", self.url, {"duties": [{"name": "Washing up", "people": 2}]})
        self.ok("POST", f"{self.url}/duties", {"name": "washing up"}, who=self.bob)
        self.assertEqual(self.mailed("duty"), ["bob"])
        self.ok("POST", f"{self.url}/duties", {"name": "washing up", "take": False}, who=self.bob)
        self.assertEqual(self.mailed("duty"), ["bob", "bob"])
        self.ok("POST", f"{self.url}/duties", {"name": "washing up", "take": False}, who=self.bob)   # nothing changed
        self.assertEqual(self.mailed("duty"), ["bob", "bob"])

    def test_own_guest_off(self):
        self.ok("POST", f"{self.url}/signup", {"guest_name": "Gus"}, who=self.ann)
        self.ok("POST", f"{self.url}/guest/remove", {}, who=self.ann)
        self.assertEqual(self.mailed("guest_off"), ["ann"])
        self.refused(409, "POST", f"{self.url}/guest/remove", {}, who=self.ann)       # refused: nothing more
        self.assertEqual(self.mailed("guest_off"), ["ann"])

    def test_own_guest_off_without_copies(self):
        self.copies(self.ann, False)
        self.ok("POST", f"{self.url}/signup", {"guest_name": "Gus"}, who=self.ann)
        self.ok("POST", f"{self.url}/guest/remove", {}, who=self.ann)
        self.assertEqual(self.mails("guest_off"), [])

    def test_own_transfer(self):
        other = self.trip(places=5, title="Other walk")
        self.ok("POST", f"{self.url}/transfer", {"to": other}, who=self.bob)
        self.assertEqual(self.mailed("transferred"), ["bob"])
        self.copies(self.cy, False)
        self.ok("POST", f"{self.url}/transfer", {"to": other}, who=self.cy)
        self.assertEqual(self.mailed("transferred"), ["bob"])

    def test_own_copies_false_stops_own_duty_mail(self):
        self.ok("PATCH", self.url, {"duties": [{"name": "Washing up", "people": 2}]})
        self.copies(self.bob, False)
        self.ok("POST", f"{self.url}/duties", {"name": "washing up"}, who=self.bob)
        self.assertEqual(self.mails("duty"), [])
        self.ok("POST", f"{self.url}/duties", {"name": "washing up", "member_id": self.bob, "take": False})
        self.assertEqual(self.mailed("duty"), ["bob"])         # an organiser did it: still mailed

    def test_car_mails_when_organiser_is_the_other_one(self):
        self.ok("POST", f"{self.url}/signup", {"member_id": 1})
        self.ok("POST", f"{self.url}/cars", {"seats": 3, "from": "Station", "leaves_at": "2027-05-01T06:00:00Z"},
                who=self.ann)
        self.ok("POST", f"{self.url}/cars/1/ride", {}, who=1)
        self.assertEqual(self.mailed("car_rider"), ["ann"])
        self.ok("DELETE", f"{self.url}/cars/1", who=1)
        self.assertEqual(self.mailed("car_gone"), ["boss"])

    def test_board_writer_who_asked(self):
        self.ok("PUT", f"{self.url}/board/tell", {"tell": True}, who=self.ann)
        self.ok("POST", f"{self.url}/board", {"text": "Spare crampons?"}, who=self.ann)
        self.assertEqual(self.mailed("board"), ["ann"])
        self.copies(self.ann, False)
        self.ok("POST", f"{self.url}/board", {"text": "Again"}, who=self.ann)
        self.assertEqual(self.mailed("board"), ["ann"])

    def test_part_paid_to_an_organiser_who_marks_it(self):
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": "30", "paid_by": 1})
        self.at("2027-05-02T08:00:00Z")
        self.ok("POST", f"{self.url}/settle", {"pay_by": "2027-05-10"})
        self.ok("POST", f"{self.url}/settlement/paid", {"to": 1, "from": self.bob, "amount": "3"}, who=1)
        self.assertEqual(self.mailed("part_paid"), ["boss"])

    def test_refused_and_unchanged_calls_send_nothing(self):
        before = len(self.mails())
        self.call("POST", f"{self.url}/messages", {"text": ""}, who=self.ann)
        self.assertEqual(len(self.mails()), before)


class ContactsNotTouched(ClubTest):
    config = {"dropout_alert_days": 60}

    def setUp(self):
        super().setUp()
        self.walk = self.trip(places=5)
        self.url = f"/trips/{self.walk}"

    def test_contact_who_did_it_is_still_left_out(self):
        second = self.member("Org Two", organiser=True)
        self.join(self.walk, second)
        self.join(self.walk, self.member("Ann Lee"))
        self.ok("PATCH", self.url, {"contacts": [second]})
        self.ok("POST", f"{self.url}/dropout", {}, who=second)
        self.assertEqual(self.mailed("dropout_alert"), ["boss"])      # sent on: he was the only contact
