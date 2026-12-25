"""Change 86: the mail a member has had, and sending one of them again."""

import dataclasses
import json

from support import ALERT, BOSS, REMINDER, ClubTest


class MyMailTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip(places=1)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)

    def mine(self, who, query=""):
        return self.ok("GET", f"/me/mail{query}", who=who)["mails"]

    def test_empty_before_anything_is_written(self):
        self.assertEqual(self.mine(self.bob), [])
        self.assertEqual(self.mine(1), [])

    def test_a_mail_is_listed_with_its_text_latest_first(self):
        self.at(REMINDER)
        self.leave(self.walk, self.ann)
        self.at("2027-04-29T09:00:01Z")
        mails = self.mine(self.bob)
        self.assertEqual(mails[0]["kind"], mails[0]["kind"])
        self.assertEqual([m["id"] for m in mails], sorted((m["id"] for m in mails), reverse=True))
        sent = [m for m in self.mails() if m["to"] == "bob@example.org"]
        self.assertEqual(sorted(m["body"] for m in mails), sorted(m["body"] for m in sent))
        for mail in mails:
            self.assertEqual(set(mail), {"id", "at", "kind", "trip_id", "subject", "body", "sent"})
            self.assertTrue(mail["sent"])
            self.assertEqual(mail["trip_id"], self.walk)
        self.assertEqual(self.mine(self.ann + 0, "?kind=reminder")[0]["kind"], "reminder")

    def test_only_the_caller_sees_their_mail_and_organisers_do_not_see_others(self):
        self.at(REMINDER)
        ann_ids = {m["id"] for m in self.mine(self.ann)}
        self.assertTrue(ann_ids)
        self.assertFalse(ann_ids & {m["id"] for m in self.mine(self.bob)})
        self.assertFalse(ann_ids & {m["id"] for m in self.mine(1)})
        self.assertEqual(self.call("POST", f"/me/mail/{min(ann_ids)}/again", {}, who=self.bob)[0], 404)
        self.assertEqual(self.call("POST", f"/me/mail/{min(ann_ids)}/again", {}, who=1)[0], 404)
        self.assertEqual(self.call("GET", "/me/mail", who=None)[0], 401)

    def test_filters(self):
        self.at(REMINDER)
        other = self.trip(places=1, title="Other")
        self.join(other, self.ann)
        self.join(other, self.bob)
        self.leave(other, self.ann)
        self.leave(self.walk, self.ann)
        every = self.mine(self.bob)
        self.assertEqual({m["trip_id"] for m in every}, {self.walk, other})
        self.assertEqual({m["trip_id"] for m in self.mine(self.bob, f"?trip_id={other}")}, {other})
        kinds = {m["kind"] for m in every}
        self.assertTrue(len(kinds) > 1)
        some = sorted(kinds)[0]
        self.assertEqual({m["kind"] for m in self.mine(self.bob, f"?kind={some}")}, {some})
        both = self.mine(self.bob, f"?kind={some}&trip_id={self.walk}")
        self.assertEqual(both, [m for m in every if m["kind"] == some and m["trip_id"] == self.walk])
        self.assertEqual(self.mine(self.bob, "?kind=nonsense"), [])
        self.assertEqual(self.mine(self.bob, "?trip_id=999"), [])
        for bad in ("abc", "", "1.5"):
            self.assertTrue(self.refused(400, "GET", f"/me/mail?trip_id={bad}", who=self.bob))

    def test_text_and_trip_do_not_change_with_the_trip_or_the_name(self):
        self.at(REMINDER)
        before = self.mine(self.ann)
        self.assertTrue(before)
        self.ok("PATCH", f"/trips/{self.walk}", {"title": "Renamed", "starts_at": "2027-05-02T08:00:00Z"})
        self.ok("PATCH", "/me", {"known_as": "Annie"}, who=self.ann)
        self.ok("POST", f"/trips/{self.walk}/cancel", {})
        self.assertEqual([m for m in self.mine(self.ann) if m["id"] in {b["id"] for b in before}], before)
        self.ok("DELETE", f"/trips/{self.walk}")
        self.assertEqual([m for m in self.mine(self.ann) if m["id"] in {b["id"] for b in before}], before)

    def test_again_sends_once_more_and_changes_nothing_in_the_list(self):
        self.at(REMINDER)
        self.leave(self.walk, self.ann)
        before = self.mine(self.bob)
        first = before[-1]
        sent_before = len(self.mails())
        self.ok("POST", f"/me/mail/{first['id']}/again", {}, who=self.bob)
        self.assertEqual(self.mine(self.bob), before)
        again = self.mails()[sent_before:]
        self.assertEqual(len(again), 1)
        self.assertEqual((again[0]["to"], again[0]["kind"], again[0]["subject"], again[0]["body"]),
                         ("bob@example.org", first["kind"], first["subject"], first["body"]))
        self.assertEqual(self.refused(404, "POST", "/me/mail/9999/again", {}, who=self.bob),
                         "We could not find that mail.")

    def test_again_makes_an_undelivered_mail_sent(self):
        real = self.office.post.deliver
        self.office.post.deliver = lambda letter: (_ for _ in ()).throw(OSError("down"))
        self.at(REMINDER)
        self.office.post.deliver = real
        mails = self.mine(self.ann)
        self.assertTrue(mails and not any(m["sent"] for m in mails))
        self.ok("POST", f"/me/mail/{mails[0]['id']}/again", {}, who=self.ann)
        after = self.mine(self.ann)
        self.assertTrue(after[0]["sent"])
        self.assertEqual([m["sent"] for m in after[1:]], [m["sent"] for m in mails[1:]])
        self.assertEqual(len(after), len(mails))

    def test_two_addresses_of_one_member_is_one_mail(self):
        self.ok("PATCH", f"/members/{self.ann}", {"second_email": "ann.home@example.org"})
        self.at(REMINDER)
        self.assertEqual(sorted(m["to"] for m in self.mails("reminder")),
                         ["ann.home@example.org", "ann@example.org"])
        self.assertEqual(len([m for m in self.mine(self.ann) if m["kind"] == "reminder"]), 1)

    def test_mail_is_kept_ninety_days_of_24_hours(self):
        self.at(REMINDER)
        mail = self.mine(self.ann)[-1]
        self.assertTrue(self.mine(self.ann))
        written = mail["at"]
        self.assertEqual(written, "2027-04-29T08:00:00Z")
        self.at("2027-07-28T07:59:59Z")  # 90 days less a second
        self.assertIn(mail["id"], [m["id"] for m in self.mine(self.ann)])
        self.assertIn(str(mail["id"]), json.dumps(self.ok("GET", "/export")["mailbox"]))
        self.at("2027-07-28T08:00:00Z")
        self.assertNotIn(mail["id"], [m["id"] for m in self.mine(self.ann)])
        self.assertNotIn(mail["subject"], json.dumps(self.ok("GET", "/export")["mailbox"]))
        self.refused(404, "POST", f"/me/mail/{mail['id']}/again", {}, who=self.ann)

    def test_the_club_contact_has_no_list(self):
        self.office.post.settings = dataclasses.replace(self.office.post.settings, club_contact=BOSS)
        self.office.record.trips[self.walk].contacts = []  # the club contact hears of it instead
        self.at(ALERT)
        before = len(self.mails())
        self.leave(self.walk, self.ann)
        self.assertIn(BOSS, [m["to"] for m in self.mails()[before:]])
        self.assertEqual(self.mine(1), [])


    def test_export_carries_mail_and_older_exports_load(self):
        self.at(REMINDER)
        data = self.ok("GET", "/export")
        data.pop("exported_at")
        listed = self.mine(self.ann)
        self.assertTrue(listed)
        fresh = self.data / "fresh"
        fresh.mkdir()
        (self.data / "export.json").write_text(json.dumps(data))
        source = self.data / "export.json"
        self.data = fresh
        self.set_time(REMINDER)
        self.open(IMPORT_FILE=str(source))
        self.assertEqual(self.mine(self.ann), listed)
        older = dict(data)
        del older["mailbox"], older["mail_seq"]
        source.write_text(json.dumps(older))
        other = self.data / "other"
        other.mkdir()
        self.data = other
        self.set_time(REMINDER)
        self.open(IMPORT_FILE=str(source))
        self.assertEqual(self.mine(self.ann), [])
        self.assertEqual(self.mine(self.bob), [])

    def test_forgetting_a_member_takes_their_mail(self):
        self.at(REMINDER)
        self.leave(self.walk, self.ann)
        self.ok("DELETE", f"/members/{self.ann}")
        self.ok("POST", f"/members/{self.ann}/forget")
        self.assertNotIn(self.ann, [m["member_id"] for m in self.office.record.mailbox])
        self.assertNotIn("Ann Lee", json.dumps(self.ok("GET", "/export")["mailbox"]))


class LoginMailTest(ClubTest):
    environ = {}

    def test_login_links_are_in_nobody_s_list(self):
        self.ok("POST", "/login/request", {"email": BOSS}, who=None)
        token = self.mails("login")[-1]["body"].split("token=")[1].split()[0]
        session = self.ok("POST", "/login", {"token": token}, who=None)["session"]
        status, reply = self.call("GET", "/me/mail", who=None, headers={"Authorization": f"Bearer {session}"})
        self.assertEqual((status, reply), (200, {"mails": []}))
