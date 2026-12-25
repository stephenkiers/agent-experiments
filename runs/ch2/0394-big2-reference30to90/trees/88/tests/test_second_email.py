"""Change 67: a member's second address, which gets every mail too."""

import json

from support import BOSS, LATE, START as START_, ClubTest


class SecondEmailTest(ClubTest):
    config = {"dropout_alert_days": 3}

    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")

    def set_second(self, member, value):
        return self.ok("PATCH", f"/members/{member}", {"second_email": value})

    # ----- setting it ------------------------------------------------------------------------

    def test_default_is_none_and_me_shows_it(self):
        self.assertIsNone(self.ok("GET", "/me", who=self.ann)["second_email"])

    def test_patch_me_alone_or_with_others(self):
        reply = self.ok("PATCH", "/me", {"second_email": " Ann.Home@Example.org "}, who=self.ann)
        self.assertEqual(reply["second_email"], "Ann.Home@Example.org")
        reply = self.ok("PATCH", "/me", {"second_email": "a2@example.org", "known_as": "Annie"}, who=self.ann)
        self.assertEqual((reply["second_email"], reply["known_as"]), ("a2@example.org", "Annie"))
        self.ok("PATCH", "/me", {"known_as": "Ann"}, who=self.ann)
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["second_email"], "a2@example.org")
        self.assertIsNone(self.ok("PATCH", "/me", {"second_email": None}, who=self.ann)["second_email"])

    def test_post_and_patch_members(self):
        new = self.ok("POST", "/members", {"email": "cy@example.org", "name": "Cy Fox", "organiser": False,
                                           "second_email": "cy2@example.org"})["id"]
        self._emails[new] = "cy@example.org"
        self.assertEqual(self.ok("GET", "/me", who=new)["second_email"], "cy2@example.org")
        self.set_second(new, None)
        self.assertIsNone(self.ok("GET", "/me", who=new)["second_email"])
        self.refused(400, "POST", "/members", {"email": "dy@example.org", "name": "Dy", "organiser": False,
                                               "second_email": "nope"})

    def test_refusals(self):
        for bad in ["nope", "", 5, ["a@b"]]:
            with self.subTest(bad=bad):
                self.refused(400, "PATCH", "/me", {"second_email": bad}, who=self.ann)
                self.refused(400, "PATCH", f"/members/{self.ann}", {"second_email": bad})
        for taken in ["bob@example.org", " BOB@example.org ", "ann@example.org"]:
            with self.subTest(taken=taken):
                message = self.refused(409, "PATCH", "/me", {"second_email": taken}, who=self.ann)
                self.assertTrue(message)
        self.set_second(self.bob, "bob2@example.org")
        self.refused(409, "PATCH", "/me", {"second_email": "Bob2@example.org"}, who=self.ann)
        self.refused(409, "POST", "/members", {"email": "x@example.org", "name": "X", "organiser": False,
                                               "second_email": "bob2@example.org"})
        # Nothing changed with a refusal, whatever else came with it.
        self.refused(409, "PATCH", "/me", {"second_email": "bob2@example.org", "known_as": "Zed"}, who=self.ann)
        self.assertIsNone(self.ok("GET", "/me", who=self.ann)["known_as"])

    def test_nobody_can_take_anothers_second_as_their_first(self):
        self.set_second(self.bob, "bob2@example.org")
        self.refused(409, "PATCH", f"/members/{self.ann}", {"email": " BOB2@example.org"})
        self.refused(409, "POST", "/members", {"email": "bob2@example.org", "name": "X", "organiser": False})

    # ----- mail ----------------------------------------------------------------------------------

    def test_every_mail_goes_to_both(self):
        self.set_second(self.ann, "ann2@example.org")
        walk = self.trip()
        self.join(walk, self.ann)
        self.ok("PATCH", f"/trips/{walk}", {"title": "Peak walk, renamed"})
        booked = self.mails("changed")
        self.assertEqual([m["to"] for m in booked], ["ann@example.org", "ann2@example.org"])
        self.assertEqual(booked[0]["subject"], booked[1]["subject"])
        self.assertIn("ann@example.org", booked[0]["reply_to"] + [booked[0]["to"]])
        self.assertEqual({m["body"] for m in booked}, {booked[0]["body"]})
        self.assertNotIn("(removed)", booked[1]["body"])

    def test_setting_changing_or_clearing_sends_nothing(self):
        before = len(self.mails())
        self.set_second(self.ann, "ann2@example.org")
        self.set_second(self.ann, "ann3@example.org")
        self.set_second(self.ann, None)
        self.assertEqual(len(self.mails()), before)

    def test_a_trip_contact_with_a_second_address_gets_contact_mail_twice(self):
        self.set_second(1, "boss2@example.org")
        walk = self.trip()
        self.join(walk, self.ann)
        self.at(LATE)
        self.leave(walk, self.ann)
        alerts = self.mails("dropout_alert")
        self.assertEqual(sorted(m["to"] for m in alerts), sorted([BOSS, "boss2@example.org"]))
        self.assertEqual(alerts[0]["reply_to"], [BOSS])

    # ----- merging and export --------------------------------------------------------------------

    def test_merge_gives_the_double_second_address_only_if_none(self):
        self.set_second(self.bob, "bob2@example.org")
        self.ok("POST", f"/members/{self.bob}/merge", {"into": self.ann})
        me = self.ok("GET", "/me", who=self.ann)
        self.assertEqual((me["email"], me["second_email"]), ("ann@example.org", "bob2@example.org"))

    def test_merge_does_not_make_the_doubles_first_address_a_second(self):
        self.ok("POST", f"/members/{self.bob}/merge", {"into": self.ann})
        self.assertIsNone(self.ok("GET", "/me", who=self.ann)["second_email"])

    def test_merge_keeps_the_stays_own_second(self):
        self.set_second(self.ann, "ann2@example.org")
        self.set_second(self.bob, "bob2@example.org")
        self.ok("POST", f"/members/{self.bob}/merge", {"into": self.ann})
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["second_email"], "ann2@example.org")

    def test_export_carries_it_and_an_old_export_loads(self):
        self.set_second(self.ann, "ann2@example.org")
        data = self.ok("GET", "/export")
        self.assertEqual({m["id"]: m["second_email"] for m in data["members"]},
                         {1: None, self.ann: "ann2@example.org", self.bob: None})
        for member in data["members"]:
            member.pop("second_email")
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertIsNone(self.ok("GET", "/me", who=self.ann)["second_email"])


class SecondLoginTest(ClubTest):
    environ = {}

    def setUp(self):
        super().setUp()
        self.ok("POST", "/login/request", {"email": BOSS}, who=None)
        token = self.mails("login")[-1]["body"].split("token=")[1].split()[0]
        self.boss = {"Authorization": "Bearer " + self.ok("POST", "/login", {"token": token}, who=None)["session"]}
        self.ann = self.ok("POST", "/members", {"email": "ann@example.org", "name": "Ann Lee", "organiser": False},
                           who=None, headers=self.boss)["id"]

    def set_second(self, value):
        self.ok("PATCH", f"/members/{self.ann}", {"second_email": value}, who=None, headers=self.boss)

    def test_both_addresses_can_ask_and_the_link_goes_only_to_the_one_asked(self):
        self.set_second("ann2@example.org")
        before = len(self.mails("login"))
        self.ok("POST", "/login/request", {"email": " ANN2@example.org "}, who=None)
        sent = self.mails("login")[before:]
        self.assertEqual([m["to"] for m in sent], ["ann2@example.org"])
        token = sent[0]["body"].split("token=")[1].split()[0]
        self.assertEqual(self.ok("POST", "/login", {"token": token}, who=None)["member_id"], self.ann)
        self.ok("POST", "/login/request", {"email": "ann@example.org"}, who=None)
        self.assertEqual([m["to"] for m in self.mails("login")[before + 1:]], ["ann@example.org"])

    def test_three_links_an_hour_to_each_address(self):
        self.set_second("ann2@example.org")
        before = len(self.mails("login"))
        for _ in range(5):
            self.ok("POST", "/login/request", {"email": "ann2@example.org"}, who=None)
            self.ok("POST", "/login/request", {"email": "ann@example.org"}, who=None)
        sent = [m["to"] for m in self.mails("login")[before:]]
        self.assertEqual((sent.count("ann2@example.org"), sent.count("ann@example.org")), (3, 3))

    def test_link_to_a_changed_or_cleared_second_address_stops_working(self):
        for change in ("ann3@example.org", None):
            with self.subTest(change=change):
                self.set_second("ann2@example.org")
                self.office.access.link_requests.clear()
                self.ok("POST", "/login/request", {"email": "ann2@example.org"}, who=None)
                token = self.mails("login")[-1]["body"].split("token=")[1].split()[0]
                self.assertEqual(self.call("POST", "/login", {"token": token}, who=None)[0], 200)
                self.ok("POST", "/login/request", {"email": "ann@example.org"}, who=None)
                own = self.mails("login")[-1]["body"].split("token=")[1].split()[0]
                self.set_second(change)
                self.assertEqual(self.call("POST", "/login", {"token": token}, who=None)[0], 401)
                self.assertEqual(self.call("POST", "/login", {"token": own}, who=None)[0], 200)


class ClubContactTest(ClubTest):
    config = {"dropout_alert_days": 3, "club_contact": "hello@example.org"}

    def test_club_contact_is_mailed_once_whoever_it_is(self):
        # The only contact of the trip has left, so the alert goes to the club contact: one mail.
        org = self.ok("POST", "/members", {"email": "org@example.org", "name": "Org Lee", "organiser": True,
                                           "second_email": "hello@example.org"})["id"]
        self._emails[org] = "org@example.org"
        ann = self.member("Ann Lee")
        walk = self.ok("POST", "/trips", {"title": "Peak walk", "starts_at": START_, "places": 10,
                                          "contacts": [org]}, who=org)["id"]
        self.join(walk, ann)
        self.ok("DELETE", f"/members/{org}")
        self.at(LATE)
        self.leave(walk, ann)
        self.assertEqual([m["to"] for m in self.mails("dropout_alert")], ["hello@example.org"])
