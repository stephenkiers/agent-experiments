import json

from support import BOSS, LATE, TRIP_AT, ServerCase


class WhoSeesWhat(ServerCase):
    def test_member_with_a_place_sees_short_names_only(self):
        t = self.trip(5)
        mary, raj, sue = self.member("Mary", "Oakes"), self.member("Raj", "Patel"), self.member("Sue")
        self.signup(t, mary, guest_name="Gus Secret")
        self.signup(t, raj)
        seen = self.view(t, raj.session)
        self.assertEqual(seen["going"], [{"name": "Mary O. + guest"}, {"name": "Raj P."}])
        self.assertNotIn("waiting", seen)
        self.assertNotIn("07700", json.dumps(seen))
        self.assertNotIn("going", self.view(t, sue.session))
        full = self.view(t, self.boss)["going"][0]
        self.assertEqual((full["name"], full["guest_name"], full["phone"]),
                         ("Mary Oakes", "Gus Secret", "07700 900000"))

    def test_hidden_member_is_counted_but_not_listed_for_members(self):
        t, a, b = self.trip(5), self.member("Ann"), self.member("Bob")
        self.signup(t, a)
        self.signup(t, b)
        self.ok("PATCH", f"/members/{a.id}", {"hidden": True}, self.boss)
        self.assertEqual(self.view(t, b.session)["going"], [{"name": "Bob S."}])
        self.assertEqual(self.view(t, b.session)["places_taken"], 2)
        self.assertEqual(len(self.view(t, self.boss)["going"]), 2)

    def test_replies_go_to_the_trip_contacts(self):
        carol = self.member("Carol", organiser=True)
        t, a, b = self.trip(5), self.member("Ann"), self.member("Bob")
        boss_id = self.ok("GET", "/me", session=self.boss)["member_id"]
        self.assertEqual(self.view(t, a.session)["contacts"], [boss_id])
        self.ok("PATCH", f"/trips/{t}", {"contacts": [boss_id, carol.id]}, self.boss)
        self.signup(t, a)
        self.assertEqual(sorted(self.wait_mail(a.email, "going")[0]["reply_to"]), [BOSS, carol.email])
        self.ok("PATCH", f"/trips/{t}", {"contacts": []}, self.boss)
        self.signup(t, b)
        self.assertEqual(self.wait_mail(b.email, "going")[0]["reply_to"], [])

    def test_log_says_who_did_what_and_when(self):
        t, a = self.trip(), self.member("Ann")
        self.signup(t, a)
        self.ok("POST", f"/trips/{t}/dropout", {"member_id": a.id}, self.boss)
        log = self.ok("GET", "/log", session=self.boss)["log"]
        self.assertEqual(log[-1], {"at": "2027-05-01T08:00:00Z", "by": BOSS, "action": "dropped_out",
                                   "member": a.email, "trip_id": t})
        self.assertEqual((log[-2]["by"], log[-2]["action"]), (a.email, "signed_up"))
        self.refused("not_allowed", "GET", "/log", session=a.session)


class Reminders(ServerCase):
    def test_sent_two_days_before_at_nine_club_time_to_those_with_a_place(self):
        t, a, b = self.trip(), self.member("Ann"), self.member("Bob")
        self.signup(t, a)
        self.signup(t, b)
        self.clock("2027-05-13T07:59:00Z")
        self.pause()
        self.assertEqual(self.mail(kind="reminder"), [])
        self.clock("2027-05-13T08:00:00Z")
        body = self.wait_mail(a.email, "reminder")[0]["body"]
        self.assertIn("10:00", body)
        self.assertIn("drop out", body.lower())
        self.assertEqual(self.mail(b.email, "reminder"), [])

    def test_late_sign_up_is_reminded_at_once_and_only_once(self):
        t, a = self.trip(), self.member("Ann")
        self.clock(LATE)
        self.signup(t, a)
        self.wait_mail(a.email, "reminder")
        self.stop()
        self.start()
        self.pause()
        self.wait_mail(a.email, "reminder")

    def test_reminder_missed_while_down_is_sent_on_restart(self):
        t, a = self.trip(), self.member("Ann")
        self.signup(t, a)
        self.stop()
        self.clock(LATE)
        self.start()
        self.wait_mail(a.email, "reminder")

    def test_new_time_brings_a_fresh_reminder(self):
        t, a = self.trip(), self.member("Ann")
        self.signup(t, a)
        self.clock("2027-05-13T09:00:00Z")
        self.wait_mail(a.email, "reminder")
        self.ok("PATCH", f"/trips/{t}", {"starts_at": "2027-05-22T09:00:00Z"}, self.boss)
        self.pause()
        self.wait_mail(a.email, "reminder")
        self.clock("2027-05-20T08:00:00Z")
        self.wait_mail(a.email, "reminder", 2)


SENDER = '''
import json, os
def send(message):
    base = os.environ["SENDER_DIR"]
    if os.path.exists(os.path.join(base, "down")):
        raise OSError("mail service is down")
    with open(os.path.join(base, "sent.jsonl"), "a") as f:
        f.write(json.dumps(message) + "\\n")
'''


class PluggableSender(ServerCase):
    """MAIL_SENDER names a module of the club's own; it also lets us make mail fail."""

    def setUp(self):
        import tempfile, shutil
        self.sender_dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.sender_dir, True)
        with open(f"{self.sender_dir}/club_sender.py", "w") as f:
            f.write(SENDER)
        self.extra_env = {"MAIL_SENDER": "club_sender", "PYTHONPATH": self.sender_dir,
                          "SENDER_DIR": self.sender_dir, "PYTHONDONTWRITEBYTECODE": "1"}
        super().setUp()

    def mail(self, to=None, kind=None):
        try:
            with open(f"{self.sender_dir}/sent.jsonl") as f:
                found = [json.loads(line) for line in f]
        except FileNotFoundError:
            found = []
        return [m for m in found if to in (None, m["to"]) and kind in (None, m["kind"])]

    def down(self, yes=True):
        from pathlib import Path
        path = Path(self.sender_dir, "down")
        path.touch() if yes else path.unlink()

    def failures(self):
        return self.ok("GET", "/mail/failures", session=self.boss)["failures"]

    def wait_failures(self, test):
        import time
        end = time.time() + 3
        while time.time() < end and not test(self.failures()):
            time.sleep(0.05)
        self.assertTrue(test(self.failures()), self.failures())

    def test_sign_up_survives_mail_being_down_and_is_retried(self):
        t = self.trip()
        a = self.member("Ann")
        self.down()
        self.assertEqual(self.signup(t, a), {"status": "going"})
        self.wait_failures(lambda f: len(f) == 1 and f[0]["retrying"] and f[0]["to"] == a.email)
        self.down(False)
        self.clock("2027-05-01T08:05:00Z")
        self.wait_mail(a.email, "going")
        self.wait_failures(lambda f: f == [])

    def test_moving_a_trip_while_its_reminder_is_stuck_sends_only_the_new_one(self):
        t = self.trip()
        a = self.member("Ann")
        self.signup(t, a)
        self.wait_mail(a.email, "going")
        self.down()
        self.clock("2027-05-13T09:00:00Z")
        self.wait_failures(lambda f: len(f) == 1)
        self.ok("PATCH", f"/trips/{t}", {"starts_at": "2027-05-14T09:00:00Z"}, self.boss)
        self.down(False)
        self.clock("2027-05-13T12:00:00Z")
        self.wait_mail(a.email, "reminder")
        self.pause()
        self.assertIn("14 May", self.wait_mail(a.email, "reminder")[0]["body"])

    def test_gives_up_after_a_day_and_keeps_it_on_the_list(self):
        t = self.trip()
        a = self.member("Ann")
        self.down()
        self.signup(t, a)
        self.wait_failures(lambda f: len(f) == 1)
        self.clock("2027-05-02T08:05:00Z")
        self.wait_failures(lambda f: len(f) == 1 and not f[0]["retrying"])


class Wording(ServerCase):
    def test_every_kind_of_mail_has_its_own_file(self):
        from club.wording import STANDARD
        from support import ROOT
        for kind in STANDARD:
            self.assertTrue((ROOT / "templates" / f"{kind}.txt").is_file(), kind)


class BrokenWording(ServerCase):
    def setUp(self):
        import tempfile, shutil
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, True)
        with open(f"{folder}/welcome.txt", "w") as f:
            f.write("Subject: Hi $nmae\n\nOops")
        with open(f"{folder}/login.txt", "w") as f:
            f.write("Subject: Our own words\n\nHello $name: $link")
        self.extra_env = {"TEMPLATES_DIR": folder}
        super().setUp()

    def test_secretary_rewording_is_used_and_a_broken_one_falls_back(self):
        a = self.member("Ann")
        self.assertEqual(self.mail(a.email, "login")[0]["subject"], "Our own words")
        self.assertNotIn("$", self.wait_mail(a.email, "welcome")[0]["subject"])
        self.assertIn("welcome.txt", (self.data / "error.log").read_text())
