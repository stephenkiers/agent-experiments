import json

from support import ClubTest


class KeptBack(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy, self.dan, self.eve = self.members("Ann Lee", "Bob Ray", "Cy Dee", "Dan Fox", "Eve Moss")
        self.walk = self.trip(places=4)
        self.url = f"/trips/{self.walk}"

    def view(self, who=1):
        return self.ok("GET", self.url, who=who)

    def sign(self, who, member=None, **body):
        if member is not None:
            body["member_id"] = member
        return self.call("POST", f"{self.url}/signup", body, who=who)

    def test_default_and_fields(self):
        v = self.view()
        self.assertEqual((v["places"], v["places_taken"], v["places_kept"], v["places_free"]), (4, 0, 0, 4))
        self.ok("PATCH", self.url, {"places_kept": 2})
        self.join(self.walk, self.ann)
        v = self.ok("GET", "/trips")["trips"][0]
        self.assertEqual((v["places"], v["places_taken"], v["places_kept"], v["places_free"]), (4, 1, 2, 1))
        t = self.ok("POST", "/trips", {"title": "T", "starts_at": "2027-06-01T08:00:00Z", "places": 3, "places_kept": 3})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{t}")["places_free"], 0)

    def test_validation_changes_nothing(self):
        for bad in (-1, 1.5, "1", True, None, [], 5):
            self.refused(400, "PATCH", self.url, {"places_kept": bad, "title": "Changed"})
            self.assertEqual(self.view()["title"], "Peak walk")
            self.refused(400, "POST", "/trips", {"title": "T", "starts_at": "2027-06-01T08:00:00Z", "places": 4,
                                                 "places_kept": bad})
        self.assertEqual(len(self.ok("GET", "/trips")["trips"]), 1)
        self.ok("PATCH", self.url, {"places_kept": 3})
        self.refused(400, "PATCH", self.url, {"places": 2, "title": "Changed"})
        self.assertEqual((self.view()["places"], self.view()["title"]), (4, "Peak walk"))
        self.ok("PATCH", self.url, {"places": 2, "places_kept": 2})

    def test_kept_places_are_not_free_to_anyone(self):
        self.ok("PATCH", self.url, {"places_kept": 2})
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cy)       # no free place: waits
        self.assertEqual(self.standing(self.walk, self.cy), {"status": "waiting", "position": 1})
        self.assertEqual(self.view()["places_free"], 0)
        self.leave(self.walk, self.ann)
        self.assertEqual(self.standing(self.walk, self.cy), {"status": "going"})

    def test_lowering_passes_places_on(self):
        self.ok("PATCH", self.url, {"places_kept": 3})
        for who in (self.ann, self.bob, self.cy):
            self.join(self.walk, who)
        self.assertEqual(self.standing(self.walk, self.bob), {"status": "waiting", "position": 1})
        self.ok("PATCH", self.url, {"places_kept": 1})
        self.assertEqual([self.standing(self.walk, w)["status"] for w in (self.ann, self.bob, self.cy)], ["going"] * 3)
        self.assertEqual(self.mailed("moved"), ["bob", "cy"])
        self.assertEqual(self.view()["places_free"], 0)

    def test_raising_takes_nobody_away(self):
        for who in (self.ann, self.bob, self.cy):
            self.join(self.walk, who)
        self.ok("PATCH", self.url, {"places_kept": 4})
        v = self.view()
        self.assertEqual((v["places_taken"], v["places_kept"], v["places_free"]), (3, 4, 0))
        self.assertEqual(self.standing(self.walk, self.cy), {"status": "going"})

    def test_use_kept_new_member_and_guest(self):
        self.ok("PATCH", self.url, {"places_kept": 3})
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)      # waits (one free? 4-1-3=0)
        self.assertEqual(self.standing(self.walk, self.bob)["status"], "waiting")
        self.assertEqual(self.sign(1, self.cy, use_kept=True)[0], 200)
        self.assertEqual(self.standing(self.walk, self.cy), {"status": "going"})
        self.assertEqual(self.view()["places_kept"], 2)
        status, reply = self.sign(1, self.dan, use_kept=True, guest_name="Dee")
        self.assertEqual((status, reply), (200, {"status": "going"}))
        v = self.view()
        self.assertEqual((v["places_taken"], v["places_kept"], v["places_free"]), (4, 0, 0))
        self.assertEqual(self.standing(self.walk, self.bob)["status"], "waiting")
        self.assertEqual(self.mailed("booked"), ["cy", "dan"])

    def test_use_kept_takes_a_waiting_person_and_their_guest(self):
        self.ok("PATCH", self.url, {"places": 2})
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cy, guest="Cyd")
        self.join(self.walk, self.dan)
        self.ok("PATCH", self.url, {"places": 4, "places_kept": 2})
        self.assertEqual(self.standing(self.walk, self.cy)["status"], "waiting")
        self.assertEqual(self.sign(1, self.cy, use_kept=True)[0], 200)
        self.assertEqual(self.standing(self.walk, self.cy), {"status": "going"})
        self.assertEqual(self.standing(self.walk, self.dan), {"status": "waiting", "position": 1})
        v = self.view()
        self.assertEqual((v["places_taken"], v["places_kept"]), (4, 0))
        self.assertEqual(self.mailed("booked"), ["cy"])

    def test_use_kept_refusals(self):
        self.ok("PATCH", self.url, {"places_kept": 1})
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cy, guest="Cyd")      # waits, needs two
        before = self.ok("GET", self.url)
        self.assertEqual(self.sign(1, self.cy, use_kept=True)[0], 409)
        self.assertEqual(self.sign(1, self.eve, use_kept=True, guest_name="E2")[0], 409)
        self.assertEqual(self.ok("GET", self.url), before)
        self.assertEqual(self.standing(self.walk, self.eve), {"status": "none"})
        for bad in ("yes", 1, None, []):
            self.assertEqual(self.sign(1, self.eve, use_kept=bad)[0], 400, bad)
        self.assertEqual(self.sign(self.bob, use_kept=True)[0], 403)
        self.assertEqual(self.sign(self.bob, use_kept=False)[0], 403)
        self.assertEqual(self.sign(1, 99, use_kept=True)[0], 404)
        self.ok("POST", f"{self.url}/cancel", {})
        self.assertEqual(self.sign(1, self.eve, use_kept=True)[0], 409)

    def test_use_kept_for_someone_going_changes_nothing(self):
        self.ok("PATCH", self.url, {"places_kept": 2})
        self.join(self.walk, self.ann)
        self.assertEqual(self.sign(1, self.ann, use_kept=True)[0], 200)
        v = self.view()
        self.assertEqual((v["places_taken"], v["places_kept"]), (1, 2))

    def test_organiser_for_themselves_and_other_refusals(self):
        self.ok("PATCH", self.url, {"places_kept": 1})
        self.assertEqual(self.sign(1, use_kept=True), (200, {"status": "going"}))
        self.assertEqual(self.mails("booked"), [])
        self.assertEqual(self.view()["places_kept"], 0)
        other = self.trip(places=2, title="Other", starts_at="2027-04-02T10:00:00Z")
        self.ok("PATCH", f"/trips/{other}", {"places_kept": 1})
        self.at("2027-04-02T11:00:00Z")
        self.refused(409, "POST", f"/trips/{other}/signup", {"member_id": self.ann, "use_kept": True})

    def test_dropping_out_frees_an_ordinary_place(self):
        self.ok("PATCH", self.url, {"places_kept": 4})
        self.sign(1, self.ann, use_kept=True)
        self.join(self.walk, self.bob)
        self.assertEqual(self.standing(self.walk, self.bob)["status"], "waiting")
        self.leave(self.walk, self.ann)
        self.assertEqual(self.standing(self.walk, self.bob)["status"], "going")   # the place came free as an ordinary one
        v = self.view()
        self.assertEqual((v["places_taken"], v["places_kept"], v["places_free"]), (1, 3, 0))

    def test_logged_once_and_copy_and_export(self):
        self.ok("PATCH", self.url, {"places_kept": 2})
        self.sign(1, self.ann, use_kept=True)
        actions = [e["action"] for e in self.ok("GET", "/log")["log"]]
        self.assertEqual(actions.count("signed up a member"), 1)
        copy = self.ok("POST", f"{self.url}/copy", {"starts_at": "2027-07-01T08:00:00Z", "with": ["arrangements"]})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{copy}")["places_kept"], 1)
        export = self.ok("GET", "/export")
        self.assertEqual(export["trips"][0]["places_kept"], 1)
        del export["trips"][0]["places_kept"]
        (self.data / "state.json").unlink()
        (self.data / "old.json").write_text(json.dumps(export))
        self.open(IMPORT_FILE=str(self.data / "old.json"))
        v = self.view()
        self.assertEqual((v["places_kept"], v["places_free"]), (0, 3))
