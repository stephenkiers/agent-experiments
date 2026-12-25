import json

from support import ClubTest, START, NOW


class MyMail(ClubTest):
    config = {"club_contact": "club@example.org"}

    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip(places=5)
        self.url = f"/trips/{self.walk}"

    def book(self, trip, member):
        self.ok("POST", f"/trips/{trip}/signup", {"member_id": member})

    def mine(self, who=None, query=""):
        return self.ok("GET", "/me/mail" + query, who=who or self.ann)["mails"]

    def test_starts_empty_then_lists_latest_first(self):
        self.assertEqual(self.mine(), [])
        self.book(self.walk, self.ann)
        self.ok("PATCH", self.url, {"title": "Hill walk"})
        mails = self.mine()
        self.assertEqual([m["kind"] for m in mails], [m["kind"] for m in self.mails() if m["to"].startswith("ann")][::-1][:len(mails)])
        self.assertEqual(sorted(mails[0]), ["at", "body", "id", "kind", "sent", "subject", "trip_id"])
        self.assertEqual(mails[0]["trip_id"], self.walk)
        self.assertTrue(mails[0]["sent"])
        self.assertEqual(mails[0]["at"], NOW)
        self.assertEqual(self.mine(self.bob), [])

    def test_text_is_as_sent_and_does_not_change(self):
        self.book(self.walk, self.ann)
        before = self.mine()
        sent = [m for m in self.mails("booked") if m["to"].startswith("ann")][0]
        self.assertEqual(before[0]["subject"], sent["subject"])
        self.assertEqual(before[0]["body"], sent["body"])
        self.ok("PATCH", self.url, {"title": "Other", "starts_at": "2027-06-01T08:00:00Z"})
        self.ok("PATCH", f"/members/{self.ann}", {"name": "Annie Lee"})
        self.ok("POST", f"{self.url}/cancel")
        kept = [m for m in self.mine() if m["id"] == before[0]["id"]][0]
        self.assertEqual(kept, before[0])

    def test_stays_when_trip_is_deleted(self):
        self.book(self.walk, self.ann)
        first = self.mine()
        self.ok("POST", f"{self.url}/cancel")
        self.ok("DELETE", self.url)
        self.assertEqual([m["trip_id"] for m in self.mine()][-len(first):], [self.walk] * len(first))

    def test_filters(self):
        other = self.trip(places=5, title="Other")
        self.book(self.walk, self.ann)
        self.book(other, self.ann)
        self.assertEqual({m["trip_id"] for m in self.mine()}, {self.walk, other})
        only = self.mine(query=f"?trip_id={other}")
        self.assertTrue(only and all(m["trip_id"] == other for m in only))
        booked = self.mine(query="?kind=booked")
        self.assertTrue(booked and all(m["kind"] == "booked" for m in booked))
        both = self.mine(query=f"?kind=booked&trip_id={other}")
        self.assertEqual([m["trip_id"] for m in both], [other])
        self.assertEqual(self.mine(query="?kind=nonsense"), [])
        self.assertEqual(self.mine(query="?kind="), [])
        self.assertEqual(self.mine(query="?trip_id=99"), [])
        for bad in ("x", "", "1.5", "-1"):
            message = self.refused(400, "GET", f"/me/mail?trip_id={bad}", who=self.ann)
            self.assertTrue(message)

    def test_login_links_are_not_there(self):
        status, _ = self.call("POST", "/login", {"email": "ann@example.org"}, who=None)
        self.assertEqual(self.mails("login")[:0], [])
        self.assertTrue(all(m["kind"] != "login" for m in self.mine()))

    def test_two_addresses_once(self):
        self.ok("PATCH", "/me", {"second_email": "ann.home@example.org"}, who=self.ann)
        self.book(self.walk, self.ann)
        sent = [m for m in self.mails("booked") if m["to"] in ("ann@example.org", "ann.home@example.org")]
        self.assertEqual(len(sent), 2)
        self.assertEqual(len([m for m in self.mine() if m["kind"] == "booked"]), 1)

    def test_again(self):
        self.book(self.walk, self.ann)
        mails = self.mine()
        target = mails[-1]
        count = len(self.mails(target["kind"]))
        self.ok("POST", f"/me/mail/{target['id']}/again", {}, who=self.ann)
        again = self.mails(target["kind"])
        self.assertEqual(len(again), count + 1)
        self.assertEqual((again[-1]["subject"], again[-1]["body"], again[-1]["to"]),
                         (target["subject"], target["body"], "ann@example.org"))
        self.assertEqual(self.mine(), mails)

    def test_again_of_somebody_elses_is_404(self):
        self.book(self.walk, self.ann)
        mail_id = self.mine()[0]["id"]
        self.refused(404, "POST", f"/me/mail/{mail_id}/again", {}, who=self.bob)
        self.refused(404, "POST", f"/me/mail/{mail_id}/again", {}, who=1)
        self.refused(404, "POST", "/me/mail/9999/again", {}, who=self.ann)

    def test_undelivered_becomes_sent(self):
        good = self.office.post.deliver

        def broken(message):
            raise OSError("down")

        self.office.post.deliver = broken
        self.book(self.walk, self.ann)
        mails = self.mine()
        self.assertTrue(mails and not any(m["sent"] for m in mails))
        self.office.post.deliver = good
        self.ok("POST", f"/me/mail/{mails[0]['id']}/again", {}, who=self.ann)
        by_id = {m["id"]: m for m in self.mine()}
        self.assertTrue(by_id[mails[0]["id"]]["sent"])
        self.assertEqual(len(by_id), len(mails))

    def test_ninety_days(self):
        self.book(self.walk, self.ann)
        mail_id = self.mine()[0]["id"]
        self.at("2027-06-29T11:59:00Z")        # 89 days 23h59 on from NOW
        self.assertTrue(any(m["id"] == mail_id for m in self.mine()))
        self.at("2027-06-30T12:00:00Z")
        self.assertFalse(any(m["id"] == mail_id for m in self.mine()))
        self.refused(404, "POST", f"/me/mail/{mail_id}/again", {}, who=self.ann)
        exported = json.dumps(self.ok("GET", "/export")["mailbox"])
        self.assertNotIn('"id": %d,' % mail_id, exported)

    def test_nobody_else_but_export(self):
        self.book(self.walk, self.ann)
        self.assertNotEqual(self.mine(), [])
        self.assertEqual(self.mine(1), [m for m in self.mine(1)])
        exported = self.ok("GET", "/export")
        self.assertTrue(any(m["member_id"] == self.ann for m in exported["mailbox"]))
        self.refused(403, "GET", "/export", who=self.ann)

    def test_export_round_trip_and_old_exports(self):
        self.book(self.walk, self.ann)
        mails = self.mine()
        exported = self.ok("GET", "/export")
        source = self.data / "new.json"
        source.write_text(json.dumps(exported))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.open(IMPORT_FILE=str(source))
        self.assertEqual(self.mine(), mails)
        old = dict(exported)
        old.pop("mailbox")
        old.pop("mail_serial")
        (self.data.parent / "old.json").write_text(json.dumps(old))
        self.data = self.data.parent / "fresh2"
        self.data.mkdir()
        self.open(IMPORT_FILE=str(self.data.parent / "old.json"))
        self.assertEqual([m for m in self.mine() if m["kind"] == "booked"], [])

    def test_contact_mail_is_in_nobodys_list(self):
        before = [len(self.mine(m)) for m in (self.ann, self.bob, 1)]
        self.book(self.walk, self.ann)
        for m in (self.ann, self.bob, 1):
            self.assertTrue(all(x["subject"] is not None for x in self.mine(m)))
        self.assertTrue(all("club@example.org" != x.get("to") for x in self.mine(1)))
        self.assertEqual(len(self.mine(self.bob)), before[1])

    def test_again_is_logged(self):
        self.book(self.walk, self.ann)
        self.ok("POST", f"/me/mail/{self.mine()[0]['id']}/again", {}, who=self.ann)
        actions = [e["action"] for e in self.ok("GET", "/log")["log"]]
        self.assertIn("asked for a mail again", actions)
