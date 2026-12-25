import json

from support import AFTER, BOSS, ClubTest


class SecondAddress(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bo, self.cy = self.members("Ann Lee", "Bo Ray", "Cy Dee")

    def patch_me(self, who, **body):
        return self.call("PATCH", "/me", body, who=who)

    def test_set_show_clear(self):
        self.assertIsNone(self.ok("GET", "/me", who=self.ann)["second_email"])
        reply = self.ok("PATCH", "/me", {"second_email": "  Ann.Home@Example.org "}, who=self.ann)
        self.assertEqual(reply["second_email"], "Ann.Home@Example.org")
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["second_email"], "Ann.Home@Example.org")
        self.ok("PATCH", "/me", {"known_as": "Annie"}, who=self.ann)       # others leave it alone
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["second_email"], "Ann.Home@Example.org")
        self.ok("PATCH", "/me", {"second_email": None}, who=self.ann)
        self.assertIsNone(self.ok("GET", "/me", who=self.ann)["second_email"])
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["email"], "ann@example.org")

    def test_with_the_others(self):
        reply = self.ok("PATCH", "/me", {"second_email": "a2@example.org", "timezone": "Europe/Paris"}, who=self.ann)
        self.assertEqual((reply["second_email"], reply["timezone"]), ("a2@example.org", "Europe/Paris"))

    def test_bad_values(self):
        for bad in ("nonsense", "", "  ", 5, True, ["a@b.c"], "a b@example.org"):
            status, reply = self.patch_me(self.ann, second_email=bad)
            self.assertEqual(status, 400, bad)
            self.assertTrue(reply["message"])
        self.assertIsNone(self.office.record.members[self.ann].second_email)

    def test_taken_addresses(self):
        self.ok("PATCH", "/me", {"second_email": "b2@example.org"}, who=self.bo)
        for mine in ("bo@example.org", "  BO@example.ORG", "b2@example.org", "B2@EXAMPLE.org "):
            status, reply = self.patch_me(self.ann, second_email=mine)
            self.assertEqual(status, 409, mine)
            self.assertTrue(reply["message"])
        status, reply = self.patch_me(self.ann, second_email="ann@example.org")
        self.assertEqual(status, 409)
        self.assertEqual(self.patch_me(self.ann, second_email=" ANN@example.org")[0], 409)
        self.assertEqual(self.patch_me(self.bo, second_email="b2@example.org")[0], 200)    # their own again

    def test_first_address_cannot_be_anothers_second(self):
        self.ok("PATCH", "/me", {"second_email": "b2@example.org"}, who=self.bo)
        self.refused(409, "PATCH", f"/members/{self.ann}", {"email": "B2@example.org"})
        self.refused(409, "POST", "/members", {"email": "b2@example.org", "name": "New One", "phone": "1"})
        self.refused(409, "PATCH", f"/members/{self.bo}", {"email": "b2@example.org"})
        self.assertEqual(self.office.record.members[self.ann].email, "ann@example.org")

    def test_organiser_sets_it(self):
        made = self.ok("POST", "/members", {"email": "dee@example.org", "name": "Dee Fox", "phone": "1",
                                            "second_email": "dee2@example.org"})["id"]
        self.assertEqual(self.office.record.members[made].second_email, "dee2@example.org")
        self.refused(409, "POST", "/members", {"email": "eve@example.org", "name": "Eve M", "phone": "1",
                                               "second_email": "ann@example.org"})
        self.refused(409, "POST", "/members", {"email": "eve@example.org", "name": "Eve M", "phone": "1",
                                               "second_email": "EVE@example.org"})
        self.refused(400, "POST", "/members", {"email": "eve@example.org", "name": "Eve M", "phone": "1",
                                               "second_email": "nope"})
        self.assertNotIn("eve@example.org", [m.email for m in self.office.record.members.values()])
        self.ok("PATCH", f"/members/{self.ann}", {"second_email": "a2@example.org"})
        self.assertEqual(self.office.record.members[self.ann].second_email, "a2@example.org")
        self.refused(409, "PATCH", f"/members/{self.bo}", {"second_email": "a2@example.org"})
        self.refused(409, "PATCH", f"/members/{self.bo}", {"second_email": "bo@example.org"})
        self.refused(409, "PATCH", f"/members/{self.bo}", {"second_email": "b2@example.org", "email": "b2@example.org"})
        self.refused(400, "PATCH", f"/members/{self.bo}", {"second_email": 4})
        self.ok("PATCH", f"/members/{self.ann}", {"second_email": None})
        self.assertIsNone(self.office.record.members[self.ann].second_email)
        self.ok("PATCH", f"/members/{self.ann}", {"name": "Ann L"})
        self.assertEqual(self.office.record.members[made].second_email, "dee2@example.org")

    def test_no_mail_for_setting_it(self):
        before = len(self.mails())
        self.ok("PATCH", "/me", {"second_email": "a2@example.org"}, who=self.ann)
        self.ok("PATCH", f"/members/{self.ann}", {"second_email": "a3@example.org"})
        self.ok("PATCH", "/me", {"second_email": None}, who=self.ann)
        self.assertEqual(len(self.mails()), before)

    def test_every_mail_goes_to_both(self):
        self.ok("PATCH", "/me", {"second_email": "a2@example.org"}, who=self.ann)
        walk = self.trip(places=5)
        self.ok("POST", f"/trips/{walk}/signup", {"member_id": self.ann})
        self.join(walk, self.bo)
        booked = self.mails("booked")
        self.assertEqual(sorted(m["to"] for m in booked), ["a2@example.org", "ann@example.org"])
        one, two = booked
        self.assertEqual((one["subject"], one["body"]), (two["subject"], two["body"]))
        self.assertEqual(one["reply_to"], two["reply_to"])
        # the organiser gets a message from the club the same way
        self.ok("POST", f"/trips/{walk}/messages", {"text": "Hello", "to": "going"})
        self.assertEqual(sorted(m["to"] for m in self.mails("message")),
                         ["a2@example.org", "ann@example.org", "bo@example.org"])

    def test_after_clearing_one_mail(self):
        self.ok("PATCH", "/me", {"second_email": "a2@example.org"}, who=self.ann)
        self.ok("PATCH", "/me", {"second_email": None}, who=self.ann)
        walk = self.trip(places=5)
        self.ok("POST", f"/trips/{walk}/signup", {"member_id": self.ann})
        self.assertEqual([m["to"] for m in self.mails("booked")], ["ann@example.org"])

    def test_doer_gets_neither(self):
        self.ok("PATCH", "/me", {"second_email": "boss2@example.org"}, who=1)
        walk = self.trip(places=5)
        self.join(walk, self.ann)
        self.ok("POST", f"/trips/{walk}/messages", {"text": "Hello", "to": "going"})
        self.assertEqual([m["to"] for m in self.mails("message")], ["ann@example.org"])

    def test_contacts_get_both(self):
        self.ok("PATCH", "/me", {"second_email": "boss2@example.org"}, who=1)
        walk = self.trip(places=10)
        for m in (self.ann, self.bo):
            self.join(walk, m)
        self.ok("PUT", f"/trips/{walk}/leader", {"member_id": self.bo})
        self.at(AFTER)
        self.ok("PUT", f"/trips/{walk}/feedback", {"stars": 1}, who=self.ann)
        self.assertEqual(sorted(m["to"] for m in self.mails("low_stars")), ["boss2@example.org", BOSS])

    def test_it_is_in_the_export_and_old_exports_load(self):
        self.ok("PATCH", "/me", {"second_email": "a2@example.org"}, who=self.ann)
        export = self.ok("GET", "/export")
        self.assertEqual([m["second_email"] for m in export["members"] if m["id"] == self.ann], ["a2@example.org"])
        for m in export["members"]:
            m.pop("second_email")
        source = self.data / "old.json"
        source.write_text(json.dumps(export))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertIsNone(self.office.record.members[self.ann].second_email)
        self.assertIsNone(self.ok("GET", "/me", who=self.ann)["second_email"])

    def test_merge_gives_the_keeper_the_doubles_second(self):
        double = self.ok("POST", "/members", {"email": "ann2@work.example", "name": "Ann L", "phone": "1",
                                              "second_email": "dbl2@example.org"})["id"]
        self.ok("POST", f"/members/{double}/merge", {"into": self.ann})
        me = self.office.record.members[self.ann]
        self.assertEqual((me.email, me.second_email), ("ann@example.org", "dbl2@example.org"))

    def test_merge_keeps_the_keepers_own(self):
        self.ok("PATCH", "/me", {"second_email": "a2@example.org"}, who=self.ann)
        double = self.ok("POST", "/members", {"email": "ann2@work.example", "name": "Ann L", "phone": "1",
                                              "second_email": "dbl2@example.org"})["id"]
        self.ok("POST", f"/members/{double}/merge", {"into": self.ann})
        self.assertEqual(self.office.record.members[self.ann].second_email, "a2@example.org")

    def test_merge_does_not_turn_doubles_first_into_second(self):
        double = self.ok("POST", "/members", {"email": "ann2@work.example", "name": "Ann L", "phone": "1"})["id"]
        self.ok("POST", f"/members/{double}/merge", {"into": self.ann})
        self.assertIsNone(self.office.record.members[self.ann].second_email)

    def test_forgetting_clears_it(self):
        self.ok("PATCH", "/me", {"second_email": "a2@example.org"}, who=self.ann)
        self.ok("DELETE", f"/members/{self.ann}")
        self.ok("POST", f"/members/{self.ann}/forget")
        self.assertNotIn("a2@example.org", json.dumps(self.ok("GET", "/export")))


class FormerOrganiserAddress(ClubTest):
    config = {"club_contact": "hello@example.org"}

    def test_club_contact_is_mailed_once(self):
        self.ok("PATCH", "/me", {"second_email": "boss2@example.org"}, who=1)
        walk = self.trip(places=10)
        self.office.record.trips[walk].contacts = []
        ann, = self.members("Ann Lee")
        self.join(walk, ann)
        self.ok("PUT", f"/trips/{walk}/leader", {"member_id": ann})
        self.at(AFTER)
        self.ok("PUT", f"/trips/{walk}/feedback", {"stars": 1}, who=ann)
        self.assertEqual([m["to"] for m in self.mails("low_stars")], ["hello@example.org"])


class Links(ClubTest):
    environ = {}

    def setUp(self):
        super().setUp()
        from club.membership import add_member
        self.ann = add_member(self.office.record, "ann@example.org", "Ann Lee", "0700", False).id
        self.office.record.members[self.ann].second_email = "ann2@example.org"

    def ask(self, email):
        return self.ok("POST", "/login/request", {"email": email}, who=None)

    def token(self):
        return self.mails("login")[-1]["body"].split("token=")[1].split()[0]

    def log_in(self):
        return self.call("POST", "/login", {"token": self.token()}, who=None)

    def test_link_goes_only_to_the_address_asked_with(self):
        self.ask("ann2@example.org")
        self.assertEqual([m["to"] for m in self.mails("login")], ["ann2@example.org"])
        status, reply = self.log_in()
        self.assertEqual((status, reply["member_id"]), (200, self.ann))
        self.ask("ANN@example.org ")
        self.assertEqual([m["to"] for m in self.mails("login")], ["ann2@example.org", "ann@example.org"])
        self.assertEqual(self.log_in()[1]["member_id"], self.ann)

    def test_three_an_hour_for_each(self):
        for _ in range(4):
            self.ask("ann2@example.org")
        self.assertEqual(len(self.mails("login")), 3)
        self.ask("ann@example.org")
        self.assertEqual(len(self.mails("login")), 4)

    def test_link_dies_when_second_changes_or_clears(self):
        self.ask("ann2@example.org")
        token = self.token()
        self.office.record.members[self.ann].second_email = None
        self.assertEqual(self.call("POST", "/login", {"token": token}, who=None)[0], 401)
        self.ask("ann2@example.org")
        self.assertEqual(len(self.mails("login")), 1)         # no longer an address of anybody

    def test_link_to_first_address_survives_second_changing(self):
        self.ask("ann@example.org")
        token = self.token()
        self.office.record.members[self.ann].second_email = None
        self.assertEqual(self.call("POST", "/login", {"token": token}, who=None)[0], 200)
