"""A second address that gets every mail too."""

import json
import unittest

from support import NOW, ClubTest


class SecondEmailTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip(places=10)

    def second(self, member, address, who=1):
        return self.call("PATCH", f"/members/{member}", {"second_email": address}, who=who)

    def put_on(self, member):
        self.ok("POST", f"/trips/{self.walk}/signups", {"people": [{"member_id": member}]})

    def test_set_show_and_clear(self):
        self.assertIsNone(self.ok("GET", "/me", who=self.ann)["second_email"])
        self.assertEqual(self.second(self.ann, " Ann.Two@Example.org ")[0], 200)
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["second_email"], "Ann.Two@Example.org")
        self.second(self.ann, None)
        self.assertIsNone(self.ok("GET", "/me", who=self.ann)["second_email"])
        me = self.ok("PATCH", "/me", {"second_email": "two@example.org"}, who=self.ann)
        self.assertEqual(me["second_email"], "two@example.org")
        self.assertEqual(self.mails(), [])

    def test_checks(self):
        status, reply = self.second(self.ann, "nonsense")
        self.assertEqual(status, 400)
        self.assertTrue(reply["message"])
        self.assertEqual(self.call("PATCH", "/me", {"second_email": 5}, who=self.ann)[0], 400)
        for address in ("ann@example.org", " ANN@example.org", "bob@example.org"):
            status, reply = self.second(self.ann, address)
            self.assertEqual(status, 409)
            self.assertTrue(reply["message"])
        self.second(self.bob, "bob2@example.org")
        self.refused(409, "PATCH", "/me", {"second_email": "BOB2@example.org "}, who=self.ann)
        self.refused(409, "PATCH", f"/members/{self.ann}", {"email": "bob2@example.org"})
        self.refused(409, "POST", "/members", {"email": "Bob2@example.org", "name": "Cy Lo", "organiser": False})
        self.refused(409, "POST", "/members", {"email": "cy@example.org", "name": "Cy Lo", "organiser": False,
                                               "second_email": "bob2@example.org"})
        self.refused(400, "POST", "/members", {"email": "cy@example.org", "name": "Cy Lo", "organiser": False,
                                               "second_email": "nope"})
        new = self.ok("POST", "/members", {"email": "cy@example.org", "name": "Cy Lo", "organiser": False,
                                           "second_email": "cy2@example.org"})["id"]
        self.assertEqual(self.ok("GET", "/me", who="cy@example.org")["second_email"], "cy2@example.org")

    def test_every_mail_goes_to_both(self):
        self.second(self.ann, "ann2@example.org")
        self.put_on(self.ann)
        sent = [m for m in self.mails() if m["to"].startswith("ann")]
        self.assertEqual(sorted(m["to"] for m in sent), ["ann2@example.org", "ann@example.org"])
        self.assertEqual(sent[0]["subject"], sent[1]["subject"])
        self.assertEqual(sent[0]["body"], sent[1]["body"])

    def test_contacts_get_both(self):
        (self.data / "config.json").write_text(json.dumps({"dropout_alert_days": 60}))
        self.open()
        olly = self.member("Olly Oak", organiser=True)
        self.second(olly, "olly2@example.org")
        self.ok("PATCH", f"/trips/{self.walk}", {"contacts": [1, olly]})
        self.join(self.walk, self.bob)
        self.leave(self.walk, self.bob)
        both = [m for m in self.mails() if m["to"].startswith("olly")]
        self.assertTrue(both)
        self.assertEqual(len([m for m in both if m["to"] == "olly2@example.org"]),
                         len([m for m in both if m["to"] == "olly@example.org"]))

    def test_log_and_reply_to_use_first(self):
        self.second(self.ann, "ann2@example.org")
        self.put_on(self.ann)
        for entry in self.ok("GET", "/log")["log"]:
            self.assertNotIn("ann2", json.dumps(entry))
        for mail in self.mails():
            self.assertNotIn("ann2@example.org", mail["reply_to"])

    def test_club_contact_once(self):
        (self.data / "config.json").write_text(json.dumps({"club_contact": "ann2@example.org"}))
        self.open()
        self.second(self.ann, "ann2@example.org")
        self.put_on(self.ann)
        self.assertEqual(len([m for m in self.mails() if m["to"] == "ann2@example.org"]),
                         len([m for m in self.mails() if m["to"] == "ann@example.org"]))

    def test_old_second_is_cleared_when_first_becomes_it(self):
        self.second(self.ann, "ann2@example.org")
        self.ok("PATCH", f"/members/{self.ann}", {"email": "ann2@example.org"})
        me = self.ok("GET", "/me", who="ann2@example.org")
        self.assertEqual((me["email"], me["second_email"]), ("ann2@example.org", None))

    def test_merge_and_forget(self):
        self.second(self.bob, "bob2@example.org")
        self.ok("POST", f"/members/{self.bob}/merge", {"into": self.ann})
        me = self.ok("GET", "/me", who=self.ann)
        self.assertEqual(me["second_email"], "bob2@example.org")
        self.assertNotIn("bob@example.org", json.dumps(me))
        cy, dee = self.members("Cy Lo", "Dee Fo")
        self.second(cy, "cy2@example.org")
        self.second(dee, "dee2@example.org")
        self.ok("POST", f"/members/{dee}/merge", {"into": cy})
        self.assertEqual(self.ok("GET", "/me", who=cy)["second_email"], "cy2@example.org")
        eve = self.member("Eve Ash")
        self.second(eve, "eve2@example.org")
        self.ok("DELETE", f"/members/{eve}")
        self.ok("POST", f"/members/{eve}/forget", {})
        self.assertNotIn("eve2@example.org", json.dumps(self.ok("GET", "/export")))

    def test_export_and_old_export(self):
        self.second(self.ann, "ann2@example.org")
        data = self.ok("GET", "/export")
        mine = next(m for m in data["members"] if m["id"] == self.ann)
        self.assertEqual(mine["second_email"], "ann2@example.org")
        data.pop("exported_at")
        for item in data["members"]:
            item.pop("second_email")
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(source))
        self.assertIsNone(self.ok("GET", "/me", who=self.ann)["second_email"])


class SecondEmailLoginTest(ClubTest):
    environ = {}

    def ask(self, email):
        return self.ok("POST", "/login/request", {"email": email}, who=None)

    def token(self, to):
        mail = [m for m in self.mails("login") if m["to"] == to][-1]
        return mail["body"].split("token=")[1].split()[0]

    def setUp(self):
        super().setUp()
        self.ask("boss@example.org")
        session = self.ok("POST", "/login", {"token": self.token("boss@example.org")}, who=None)["session"]
        self.headers = {"Authorization": f"Bearer {session}"}
        self.call("PATCH", "/me", {"second_email": "boss2@example.org"}, who=None, headers=self.headers)

    def test_each_address_gets_its_own_link_for_the_same_member(self):
        self.ask("boss2@example.org")
        self.assertEqual([m["to"] for m in self.mails("login")][-1:], ["boss2@example.org"])
        self.assertEqual(len(self.mails("login")), 2)
        self.ask("Boss@example.org ")
        self.assertEqual(len(self.mails("login")), 3)
        for to in ("boss2@example.org", "boss@example.org"):
            self.assertEqual(self.ok("POST", "/login", {"token": self.token(to)}, who=None)["member_id"], 1)

    def test_three_an_hour_each(self):
        for _ in range(5):
            self.ask("boss2@example.org")
        self.assertEqual(len([m for m in self.mails("login") if m["to"] == "boss2@example.org"]), 3)
        self.ask("boss@example.org")
        self.assertEqual(len([m for m in self.mails("login") if m["to"] == "boss@example.org"]), 2)

    def test_link_dies_when_second_changes(self):
        self.ask("boss2@example.org")
        token = self.token("boss2@example.org")
        self.call("PATCH", "/me", {"second_email": "boss3@example.org"}, who=None, headers=self.headers)
        status, _ = self.call("POST", "/login", {"token": token}, who=None)
        self.assertEqual(status, 401)
        self.ask("boss@example.org")
        self.ok("POST", "/login", {"token": self.token("boss@example.org")}, who=None)


if __name__ == "__main__":
    unittest.main()
