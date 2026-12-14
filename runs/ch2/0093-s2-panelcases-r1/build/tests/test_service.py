"""Reminders, mail failures, privacy, logging in and member management."""
import json
import time

from club.templates import BUILT_IN, EDITABLE, Templates

from .support import CHAIR, ServerTest


class ServiceTest(ServerTest):
    def wait_for(self, check):
        for _ in range(40):
            if check():
                return
            time.sleep(0.05)
        self.fail("did not happen within 2 seconds")

    def test_reminder_is_sent_on_time_once_even_after_a_restart(self):
        ann = self.member("Ann A")
        walk = self.trip()
        self.signup(walk, ann)
        self.clock("2027-05-13T07:59:00Z")
        time.sleep(0.6)
        self.assertEqual(self.mails(kind="reminder"), [])
        self.clock("2027-05-13T08:00:00Z")   # 09:00 in London
        self.wait_for(lambda: self.mails(ann[1], "reminder"))
        self.stop()
        self.start()
        time.sleep(0.6)
        self.assertEqual(len(self.mails(kind="reminder")), 1)
        self.ok("PATCH", f"/trips/{walk}", {"starts_at": "2027-05-15T09:30:00Z"}, self.chair)
        self.assertEqual(len(self.mails(kind="reminder")), 2)

    def test_failed_mail_is_listed_and_retried(self):
        ann = self.member("Ann A")
        walk = self.trip()
        self.clear_mail()
        (self.data / "outbox").write_text("in the way")   # nothing can be sent
        self.assertEqual(self.signup(walk, ann), {"status": "going"})
        failures = self.ok("GET", "/mail/failures", session=self.chair)["failures"]
        self.assertEqual([f["to"] for f in failures], [ann[1]])
        (self.data / "outbox").unlink()
        self.clock("2027-05-01T08:15:00Z")
        self.wait_for(lambda: (self.data / "outbox").is_dir() and self.mails(ann[1]))
        self.assertEqual(self.ok("GET", "/mail/failures", session=self.chair)["failures"], [])

    def test_members_see_short_names_only_when_going(self):
        ann, ben = self.member("Ann Archer"), self.member("Ben Bell")
        walk = self.trip()
        self.signup(walk, ann, guest_name="Gus")
        self.assertNotIn("going", self.see(walk, ann))   # no room for two
        self.signup(walk, ann, guest_name=None)
        self.signup(walk, ben)
        self.assertEqual(self.see(walk, ann)["going"], [{"name": "Ann A."}])
        self.assertNotIn("going", self.see(walk, ben))
        self.assertNotIn("0700", json.dumps(self.see(walk, ben)))

    def test_login_links_are_limited_and_reveal_nothing(self):
        replies = [self.ok("POST", "/login/request", {"email": e})
                   for e in [CHAIR] * 4 + ["stranger@example.org"]]
        self.assertEqual(len({json.dumps(r) for r in replies}), 1)
        self.assertEqual(len(self.mails(CHAIR, "login")), 3)   # one from setUp
        self.assertEqual(self.mails("stranger@example.org"), [])

    def test_removing_and_restoring_a_member(self):
        ann = self.member("Ann A")
        walk = self.trip()
        self.signup(walk, ann)
        self.ok("DELETE", f"/members/{ann[0]}", session=self.chair)
        self.assertEqual(self.call("GET", "/trips", session=ann[2])[0], 401)
        self.assertEqual(self.going(walk), [])
        again = self.ok("POST", "/members", {"email": " ANN@example.org ", "name": "Ann A",
                                             "phone": "1"}, self.chair)
        self.assertEqual(again["id"], ann[0])

    def test_refusals(self):
        chair_id = self.ok("GET", "/members", session=self.chair)["members"][0]["id"]
        self.assertEqual(self.call("DELETE", f"/members/{chair_id}", session=self.chair)[0], 409)
        ann = self.member("Ann A")
        walk = self.trip()
        self.assertEqual(self.call("POST", "/trips", {}, ann[2])[0], 403)
        self.assertEqual(self.call("PATCH", f"/trips/{walk}", {"places": 1.5}, self.chair)[0], 400)
        self.clock("2027-05-15T09:00:00Z")
        status, reply = self.call("POST", f"/trips/{walk}/signup", {}, ann[2])
        self.assertEqual((status, "started" in reply["error"]), (409, True))
        actions = [e["action"] for e in self.ok("GET", "/log", session=self.chair)["log"]]
        self.assertIn("trip_created", actions)

    def test_shipped_wording_is_used_and_mistakes_fall_back(self):
        for built_in in BUILT_IN.glob("*.txt"):
            self.assertEqual(built_in.read_text(), (EDITABLE / built_in.name).read_text())
        (self.data / "welcome.txt").write_text("Subject: Hi\n\nHello {nmae}\n")
        subject, body = Templates(self.data).render("welcome", {"name": "Ann"})
        self.assertIn("Hello Ann", body)
