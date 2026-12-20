import unittest

from support import LATE, TRIP_AT, ServerCase


class Reopen(ServerCase):
    def cancel(self, t, **body):
        self.ok("POST", f"/trips/{t}/cancel", body, self.boss)

    def reopen(self, t):
        return self.ok("POST", f"/trips/{t}/reopen", session=self.boss)

    def ids(self, t):
        view = self.view(t, self.boss)
        return ([p["member_id"] for p in view["going"]],
                [p["member_id"] for p in view["waiting"]])

    def people(self, *names):
        return [self.member(n) for n in names]

    def test_everyone_is_booked_as_before_and_told_once(self):
        ann, bob, cat, dee = self.people("Ann", "Bob", "Cat", "Dee")
        t = self.trip(places=2)
        self.signup(t, ann, guest_name="Gil")
        self.signup(t, bob)
        self.signup(t, cat)
        before = self.ids(t)
        self.cancel(t, reason="Gales")
        reply = self.reopen(t)
        self.assertFalse(reply["cancelled"])
        self.assertIsNone(reply["cancel_reason"])
        self.assertEqual(reply["places_taken"], 2)
        self.assertEqual(self.ids(t), before)
        self.assertEqual(self.view(t, ann.session)["me"], {"status": "going", "guest_name": "Gil"})
        self.assertEqual(self.view(t, cat.session)["me"], {"status": "waiting", "position": 2})
        for p in (ann, bob, cat):
            mail = self.wait_mail(p.email, "reopened")[0]
            self.assertIn("Ridge walk", mail["body"])
        self.assertEqual(self.mail(dee.email, "reopened"), [])
        self.assertEqual(self.signup(t, dee), {"status": "waiting", "position": 3})
        log = self.ok("GET", "/log", session=self.boss)["log"]
        self.assertIn("trip_reopened", [e["action"] for e in log])

    def test_not_cancelled_changes_nothing(self):
        ann, = self.people("Ann")
        t = self.trip()
        self.signup(t, ann)
        before = self.view(t, self.boss)
        count = len(self.mail())
        self.assertEqual(self.reopen(t), before)
        self.cancel(t)
        self.reopen(t)
        self.reopen(t)
        self.pause()
        self.assertEqual(len(self.mail(kind="reopened")), 1)
        self.assertEqual(len(self.mail()), count + 2)
        self.clock(TRIP_AT)
        self.assertFalse(self.reopen(t)["cancelled"])

    def test_started_trip_cannot_be_reopened(self):
        t = self.trip()
        self.cancel(t)
        self.clock(TRIP_AT)
        status, reply = self.call("POST", f"/trips/{t}/reopen", session=self.boss)
        self.assertEqual((status, reply["error"]), (409, "trip_started"))
        self.assertTrue(reply["message"])
        self.assertTrue(self.view(t, self.boss)["cancelled"])

    def test_organisers_only_and_unknown_trip(self):
        ann, = self.people("Ann")
        t = self.trip()
        self.cancel(t)
        self.refused("not_allowed", "POST", f"/trips/{t}/reopen", session=ann.session)
        self.refused("not_found", "POST", "/trips/999/reopen", session=self.boss)

    def test_member_removed_while_cancelled_stays_off(self):
        ann, bob, cat = self.people("Ann", "Bob", "Cat")
        t = self.trip()
        for p in (ann, bob, cat):
            self.signup(t, p)
        self.cancel(t)
        self.ok("DELETE", f"/members/{ann.id}", session=self.boss)
        self.ok("POST", "/members", {"email": ann.email, "name": "Ann Smith"}, self.boss)
        self.reopen(t)
        self.assertEqual(self.ids(t), ([bob.id], [cat.id]))
        self.assertEqual(self.mail(ann.email, "reopened"), [])

    def test_late_reopen_offers_a_free_place_again(self):
        ann, bob = self.people("Ann", "Bob")
        t = self.trip()
        self.signup(t, ann)
        self.signup(t, bob)
        self.clock(LATE)
        self.dropout(t, ann)
        self.wait_mail(bob.email, "place_offered")
        self.cancel(t)
        self.reopen(t)
        self.wait_mail(bob.email, "place_offered", 2)
        self.assertEqual(self.view(t, bob.session)["me"], {"status": "offered", "position": 1})


class ReopenWithMailDown(ServerCase):
    extra_env = {"MAIL_SENDER": "flaky_sender"}

    def setUp(self):
        import tempfile
        from pathlib import Path
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.down = Path(folder.name) / "down"
        Path(folder.name, "flaky_sender.py").write_text(
            "import json, os, pathlib, time\n"
            "def send(message):\n"
            f"    if pathlib.Path({str(self.down)!r}).exists(): raise OSError('down')\n"
            "    out = pathlib.Path(os.environ['DATA_DIR'], 'outbox')\n"
            "    out.mkdir(exist_ok=True)\n"
            "    (out / f'{time.time_ns():020d}.json').write_text(json.dumps(message))\n")
        self.extra_env = {"MAIL_SENDER": "flaky_sender", "PYTHONPATH": folder.name}
        super().setUp()

    def test_unsent_cancellation_is_not_sent_after_reopening(self):
        ann = self.member("Ann")
        t = self.trip()
        self.signup(t, ann)
        self.wait_mail(ann.email, "going")
        self.down.touch()
        self.ok("POST", f"/trips/{t}/cancel", session=self.boss)
        self.pause()
        self.ok("POST", f"/trips/{t}/reopen", session=self.boss)
        self.down.unlink()
        self.clock("2027-05-01T10:00:00Z")
        self.wait_mail(ann.email, "reopened")
        self.pause()
        self.assertEqual(self.mail(ann.email, "cancelled"), [])


if __name__ == "__main__":
    unittest.main()
