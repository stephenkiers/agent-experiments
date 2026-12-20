"""Change 4: correcting a member's details with PATCH /members/{id}."""
from support import BOSS, ServerCase


class CorrectDetails(ServerCase):
    def patch(self, member_id, body, session=None):
        return self.call("PATCH", f"/members/{member_id}", body, session or self.boss)

    def record(self, member_id):
        members = self.ok("GET", "/members", session=self.boss)["members"]
        return next(m for m in members if m["id"] == member_id)

    def test_organiser_corrects_each_detail(self):
        ann = self.member("Ann")
        status, _ = self.patch(ann.id, {"name": "  Ann  Jones ", "phone": "07700 900123",
                                        "email": " Ann.Jones @example.com "})
        self.assertEqual(status, 200)
        got = self.record(ann.id)
        self.assertEqual((got["name"], got["phone"], got["email"]),
                         ("Ann Jones", "07700 900123", "Ann.Jones@example.com"))

    def test_values_are_checked_as_when_adding(self):
        ann = self.member("Ann")
        before = self.record(ann.id)
        for body in ({"name": " "}, {"name": 5}, {"phone": 5}, {"email": "nonsense"},
                     {"email": None}, {"name": "New", "email": "nonsense"}):
            self.refused("bad_request", "PATCH", f"/members/{ann.id}", body, self.boss)
        self.assertEqual(self.record(ann.id), before)

    def test_another_members_address_is_refused(self):
        ann, bob = self.member("Ann"), self.member("Bob")
        status, reply = self.patch(bob.id, {"email": " ANN@Example.com "})
        self.assertEqual((status, reply["error"]), (409, "duplicate_email"))
        self.assertTrue(reply["message"])
        self.assertEqual(self.record(bob.id)["email"], bob.email)

    def test_own_address_written_differently_keeps_links_working(self):
        ann = self.member("Ann")
        token = self.token(ann.email)
        self.assertEqual(self.patch(ann.id, {"email": "Ann@Example.com"})[0], 200)
        self.assertEqual(self.record(ann.id)["email"], "Ann@Example.com")
        self.ok("POST", "/login", {"token": token})

    def test_missing_member_is_not_found(self):
        self.assertEqual(self.patch(999, {"name": "Nobody"})[0], 404)

    def test_removed_member_is_not_found_and_unchanged(self):
        ann = self.member("Ann")
        self.ok("DELETE", f"/members/{ann.id}", session=self.boss)
        before = self.record(ann.id)
        for body in ({"name": "X"}, {"phone": "1"}, {"email": "x@example.com"},
                     {"hidden": True}, {"organiser": True}, {}):
            status, reply = self.patch(ann.id, body)
            self.assertEqual((status, reply["error"]), (404, "not_found"), body)
        self.assertEqual(self.record(ann.id), before)

    def test_login_moves_to_the_new_address_and_bookings_stay(self):
        ann, bob = self.member("Ann"), self.member("Bob")
        t = self.trip(places=1)
        self.signup(t, ann, guest_name=None)
        self.signup(t, bob)
        old_token = self.token(ann.email)
        for person in (ann, bob):
            self.patch(person.id, {"email": "new." + person.email})
        self.refused("not_logged_in", "POST", "/login", {"token": old_token})
        sent = len(self.mail(ann.email, "login"))
        self.ok("POST", "/login/request", {"email": ann.email})
        session = self.login("new." + ann.email)
        self.assertEqual(len(self.mail(ann.email, "login")), sent)
        self.assertEqual(self.view(t, session)["me"], {"status": "going"})
        self.assertEqual(self.view(t, bob.session)["me"], {"status": "waiting", "position": 1})

    def test_members_still_cannot_change_an_address(self):
        ann = self.member("Ann")
        self.refused("not_allowed", "PATCH", f"/members/{ann.id}",
                     {"email": "me@example.com"}, ann.session)


class UnsentLoginMail(ServerCase):
    """A link still waiting to be sent must not go to the old address after the change."""
    extra_env = {"MAIL_SENDER": "flaky_sender", "PYTHONPATH": ""}

    def setUp(self):
        import shutil, tempfile
        from pathlib import Path
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder, True)
        self.down = folder / "down"
        (folder / "flaky_sender.py").write_text(
            "import json, os, uuid\n"
            "def send(message):\n"
            f"    if os.path.exists({str(self.down)!r}):\n"
            "        raise OSError('mail is down')\n"
            "    path = os.path.join(os.environ['DATA_DIR'], 'outbox', uuid.uuid4().hex)\n"
            "    os.makedirs(os.path.dirname(path), exist_ok=True)\n"
            "    with open(path + '.tmp', 'w') as f:\n"
            "        json.dump(message, f)\n"
            "    os.replace(path + '.tmp', path + '.json')\n")
        self.extra_env = {"MAIL_SENDER": "flaky_sender", "PYTHONPATH": str(folder)}
        super().setUp()

    def failures(self):
        return self.ok("GET", "/mail/failures", session=self.boss)["failures"]

    def test_queued_link_to_the_old_address_is_dropped(self):
        ann = self.member("Ann")
        self.down.touch()
        self.ok("POST", "/login/request", {"email": ann.email})
        self.pause()
        self.assertEqual([f["to"] for f in self.failures()], [ann.email])
        self.ok("PATCH", f"/members/{ann.id}", {"email": "new@example.com"}, self.boss)
        self.assertEqual(self.failures(), [])
