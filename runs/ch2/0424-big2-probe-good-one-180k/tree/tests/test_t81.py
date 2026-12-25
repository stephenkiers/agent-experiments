import json

from support import ClubTest, START


class Board(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy, self.dan = self.members("Ann Lee", "Bob Ray", "Cy Dee", "Dan Fox")
        self.walk = self.trip(places=2)
        self.url = f"/trips/{self.walk}/board"
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cy)          # waiting

    def post(self, who, text="Spare crampons?", **more):
        return self.call("POST", self.url, {"text": text, **more}, who=who)

    def notices(self, who=1):
        return self.ok("GET", self.url, who=who)["notices"]

    def tell(self, who, value=True):
        return self.call("PUT", f"{self.url}/tell", {"tell": value}, who=who)

    def test_post_and_read(self):
        status, reply = self.post(self.ann, "  Spare crampons, size 39?  ")
        self.assertEqual((status, reply), (201, {"id": 1}))
        self.post(self.cy, "I have some", reply_to=1)
        shown = self.notices(self.bob)
        self.assertEqual([(n["id"], n["name"], n["text"], n["reply_to"], n["mine"]) for n in shown],
                         [(1, "Ann L.", "Spare crampons, size 39?", None, False), (2, "Cy D.", "I have some", 1, False)])
        self.assertEqual(set(shown[0]), {"id", "at", "name", "text", "reply_to", "mine"})
        self.assertEqual([n["name"] for n in self.notices(1)], ["Ann Lee", "Cy Dee"])
        mine = self.notices(self.cy)
        self.assertEqual([n["mine"] for n in mine], [False, True])
        self.assertEqual(mine[1]["name"], "Cy Dee")

    def test_who_may(self):
        self.assertEqual(self.post(self.dan)[0], 403)
        self.assertEqual(self.call("GET", self.url, who=self.dan)[0], 403)
        self.assertEqual(self.post(1)[0], 201)          # an organiser, not booked
        self.assertEqual(self.call("POST", "/trips/99/board", {"text": "x"})[0], 404)
        self.assertEqual(self.call("GET", "/trips/99/board")[0], 404)

    def test_bad_values(self):
        for bad in (None, "", "   ", 5, "x" * 1001, ["a"]):
            self.assertEqual(self.post(self.ann, bad)[0], 400, bad)
        self.assertEqual(self.post(self.ann, "x" * 1000)[0], 201)
        self.assertEqual(self.call("POST", self.url, {}, who=self.ann)[0], 400)
        for bad in ("1", 99, True, 1.5, [1]):
            status, reply = self.post(self.ann, "hi", reply_to=bad)
            self.assertEqual(status, 400, bad)
            self.assertTrue(reply["message"])
        self.assertEqual(self.post(self.ann, "hi", reply_to=None)[0], 201)

    def test_take_down_without_replies(self):
        self.post(self.ann)
        self.assertEqual(self.call("DELETE", f"{self.url}/1", who=self.bob)[0], 403)
        self.assertEqual(self.call("DELETE", f"{self.url}/1", who=self.ann), (200, {}))
        self.assertEqual(self.notices(), [])
        self.assertEqual(self.call("DELETE", f"{self.url}/1", who=self.ann)[0], 404)
        self.assertEqual(self.call("DELETE", f"{self.url}/9")[0], 404)

    def test_take_down_with_replies_leaves_a_hole(self):
        self.post(self.ann)
        self.post(self.bob, "me", reply_to=1)
        self.ok("DELETE", f"{self.url}/1")                    # an organiser
        shown = self.notices(self.bob)
        self.assertEqual(shown[0]["text"], None)
        self.assertEqual(shown[0]["name"], None)
        self.assertEqual((shown[0]["id"], shown[1]["reply_to"]), (1, 1))
        self.assertFalse(shown[0]["mine"])
        self.assertEqual(self.post(self.cy, "hi", reply_to=1)[0], 400)
        self.assertEqual(self.call("DELETE", f"{self.url}/1")[0], 404)
        self.ok("DELETE", f"{self.url}/2", who=self.bob)
        self.assertEqual(self.notices(), [])

    def test_ids_not_reused(self):
        self.post(self.ann)
        self.ok("DELETE", f"{self.url}/1", who=self.ann)
        self.assertEqual(self.post(self.ann)[1], {"id": 2})

    def test_tell_needs_a_booking(self):
        self.assertEqual(self.tell(self.dan)[0], 409)
        self.assertEqual(self.tell(1)[0], 409)
        self.assertEqual(self.tell(self.cy), (200, {}))              # waiting counts
        for bad in (None, "yes", 1):
            self.assertEqual(self.call("PUT", f"{self.url}/tell", {"tell": bad}, who=self.ann)[0], 400)
        self.assertEqual(self.call("PUT", f"{self.url}/tell", {}, who=self.ann)[0], 400)
        self.assertIs(self.ok("GET", self.url, who=self.cy)["tell"], True)
        self.assertIs(self.ok("GET", self.url, who=self.ann)["tell"], False)

    def test_mail_only_for_those_who_asked(self):
        self.tell(self.bob)
        self.post(self.ann, "Crampons?")
        self.assertEqual(self.mailed("board"), ["bob"])
        mail = self.mails("board")[0]
        self.assertIn("Peak walk", mail["subject"])
        self.assertIn("Ann", mail["body"])
        self.assertIn("Crampons?", mail["body"])
        self.post(self.bob, "mine")                  # the writer has asked, so has a copy (Change 87)
        self.assertEqual(self.mailed("board"), ["bob", "bob"])
        self.tell(self.bob, False)
        self.post(self.ann, "again")
        self.assertEqual(self.mailed("board"), ["bob", "bob"])

    def test_writer_gets_replies_without_asking(self):
        self.post(self.ann, "Crampons?")
        self.post(self.bob, "Yes", reply_to=1)
        self.assertEqual(self.mailed("board"), ["ann"])
        self.tell(self.ann)
        self.post(self.cy, "Me too", reply_to=1)
        self.assertEqual(self.mailed("board"), ["ann", "ann"])          # one mail, not two
        self.post(self.ann, "mine", reply_to=1)
        self.assertEqual(len(self.mails("board")), 3)            # her own, once

    def test_writer_not_booked_and_organiser(self):
        self.post(1, "From the organiser")
        self.post(self.ann, "reply", reply_to=1)
        self.assertEqual(len(self.mails("board")), 1)           # the organiser writer is mailed
        self.post(self.bob, "unbooked writer soon")
        self.leave(self.walk, self.bob)
        self.post(self.ann, "reply", reply_to=3)
        self.assertEqual(len(self.mails("board")), 1)           # bob no longer booked: no mail

    def test_request_ends_with_the_booking(self):
        self.tell(self.bob)
        self.leave(self.walk, self.bob)
        self.join(self.walk, self.bob)
        self.assertIs(self.ok("GET", self.url, who=self.bob)["tell"], False)
        self.post(self.ann)
        self.assertEqual(self.mails("board"), [])

    def test_stays_after_cancel_and_drop_out_and_removal(self):
        self.post(self.bob, "mine")
        self.ok("POST", f"/trips/{self.walk}/cancel", {})
        self.assertEqual(self.post(self.ann, "still works")[0], 201)
        self.leave(self.walk, self.bob)
        self.ok("DELETE", f"/members/{self.bob}")
        shown = self.notices(self.ann)
        self.assertEqual(shown[0]["text"], "mine")

    def test_works_after_the_trip(self):
        self.at("2027-05-02T08:00:00Z")
        self.assertEqual(self.post(self.ann)[0], 201)

    def test_log(self):
        before = len(self.ok("GET", "/log")["log"])
        self.post(self.ann)
        self.tell(self.ann)
        self.tell(self.ann)
        self.ok("DELETE", f"{self.url}/1", who=self.ann)
        log = self.ok("GET", "/log")["log"][before:]
        self.assertEqual([e["action"] for e in log], ["put up a notice on a trip", "asked for notices by mail",
                                                      "took down a notice"])
        self.assertNotIn("crampons", json.dumps(log).lower())
        self.assertEqual(self.tell(self.dan)[0], 409)
        self.assertIsNotNone(self.ok("GET", "/log")["log"][-1]["refused"])

    def test_export_and_old_export(self):
        self.tell(self.bob)
        self.post(self.ann, "hello")
        export = self.ok("GET", "/export")
        trip = [t for t in export["trips"] if t["id"] == self.walk][0]
        self.assertEqual([n["text"] for n in trip["board"]], ["hello"])
        self.assertEqual(trip["board_tell"], [self.bob])
        for key in ("board", "board_made", "board_tell"):
            trip.pop(key)
        source = self.data / "old.json"
        source.write_text(json.dumps(export))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertEqual(self.notices(), [])
        self.assertEqual(self.post(self.ann)[1], {"id": 1})
