"""The mail a member has had, listed, kept for 90 days, and sent again."""

import unittest

from support import BOSS, NOW, START, ClubTest


class MailListTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.ok("POST", "/trips", {"title": "Ice", "starts_at": START, "places": 5})["id"]

    def mine(self, who, path=""):
        return self.ok("GET", "/me/mail" + path, who=who)["mails"]

    def cancel(self):
        self.ok("POST", f"/trips/{self.walk}/cancel", {})

    def test_listed_latest_first_with_fields(self):
        self.join(self.walk, self.ann)
        self.cancel()
        mails = self.mine(self.ann)
        self.assertGreaterEqual(len(mails), 1)
        self.assertEqual(set(mails[0]), {"id", "at", "kind", "trip_id", "subject", "body", "sent"})
        self.assertTrue(mails[0]["sent"])
        self.assertEqual(mails[0]["trip_id"], self.walk)
        self.assertEqual([m["id"] for m in mails], sorted((m["id"] for m in mails), reverse=True))

    def test_nobody_elses_mail(self):
        self.join(self.walk, self.ann)
        self.cancel()
        self.assertEqual(self.mine(self.bob), [])
        self.assertEqual(self.mine(self.ann, "?kind=nothing_like_it"), [])

    def test_filters_and_bad_trip(self):
        self.join(self.walk, self.ann)
        self.cancel()
        mails = self.mine(self.ann)
        kind = mails[0]["kind"]
        self.assertEqual(self.mine(self.ann, f"?kind={kind}&trip_id={self.walk}"),
                         [m for m in mails if m["kind"] == kind])
        self.assertEqual(self.mine(self.ann, "?trip_id=999"), [])
        self.assertTrue(self.refused(400, "GET", "/me/mail?trip_id=abc", who=self.ann))

    def test_text_is_frozen(self):
        self.join(self.walk, self.ann)
        self.cancel()
        before = self.mine(self.ann)
        self.ok("PATCH", "/members/%d" % self.ann, {"name": "Anna Other"})
        self.assertEqual(self.mine(self.ann), before)

    def test_again_sends_same_text_without_listing(self):
        self.join(self.walk, self.ann)
        self.cancel()
        before = self.mine(self.ann)
        sent = len(self.mails(before[0]["kind"]))
        self.ok("POST", f"/me/mail/{before[0]['id']}/again", {}, who=self.ann)
        self.assertEqual(self.mine(self.ann), before)
        again = self.mails(before[0]["kind"])
        self.assertEqual(len(again), sent + 1)
        self.assertEqual(again[-1]["body"], before[0]["body"])
        self.assertEqual(again[-1]["subject"], before[0]["subject"])

    def test_again_not_yours_is_404(self):
        self.join(self.walk, self.ann)
        self.cancel()
        mail_id = self.mine(self.ann)[0]["id"]
        self.refused(404, "POST", f"/me/mail/{mail_id}/again", {}, who=self.bob)
        self.refused(404, "POST", "/me/mail/9999/again", {}, who=self.ann)

    def test_ninety_days(self):
        self.join(self.walk, self.ann)
        self.cancel()
        mail_id = self.mine(self.ann)[0]["id"]
        self.set_time("2027-06-29T11:59:00Z")  # a little under 90 days after NOW
        self.assertTrue(self.mine(self.ann))
        self.set_time("2027-06-30T12:00:01Z")
        self.assertEqual(self.mine(self.ann), [])
        self.refused(404, "POST", f"/me/mail/{mail_id}/again", {}, who=self.ann)
        self.assertEqual(self.ok("GET", "/export")["mailbox"], [])

    def test_export_carries_mail_and_old_export_loads(self):
        import json
        self.join(self.walk, self.ann)
        self.cancel()
        data = self.ok("GET", "/export")
        self.assertTrue(data["mailbox"])
        data.pop("exported_at", None)
        old = dict(data)
        old.pop("mailbox"), old.pop("mail_next")
        path = self.data / "old.json"
        path.write_text(json.dumps(old))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        self.assertEqual(self.mine(self.ann), [])


class LoginMailTest(ClubTest):
    environ = {}

    def test_login_links_not_listed(self):
        self.ok("POST", "/login/request", {"email": BOSS}, who=None)
        self.assertTrue(self.mails("login"))
        token = self.mails("login")[-1]["body"].split("token=")[1].split()[0]
        session = self.ok("POST", "/login", {"token": token}, who=None)["session"]
        reply = self.ok("GET", "/me/mail", headers={"Authorization": "Bearer " + session}, who=None)
        self.assertEqual(reply["mails"], [])


if __name__ == "__main__":
    unittest.main()
