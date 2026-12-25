import json

from support import ClubTest, NOW

OPTIONS = ["2027-05-01T08:00:00Z", "2027-05-08T08:00:00Z", "2027-05-15T08:00:00Z"]


class Polls(ClubTest):
    config = {"one_trip_at_a_time": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy = self.members("Ann Lee", "Bob Ray", "Cy Dee")

    def poll(self, **more):
        body = {"title": "Dinner walk", "options": OPTIONS, "closes_on": "2027-04-20", **more}
        return self.ok("POST", "/polls", body)["id"]

    def vote(self, who, poll=1, **votes):
        return self.call("PUT", f"/polls/{poll}/votes", {"votes": votes}, who=who)

    def polls(self, who=1):
        return self.ok("GET", "/polls", who=who)["polls"]

    # ----- making ----------------------------------------------------------------------------------

    def test_make_and_read(self):
        status, reply = self.call("POST", "/polls", {"title": "Dinner walk", "options": OPTIONS,
                                                      "closes_on": "2027-04-20"})
        self.assertEqual((status, reply), (201, {"id": 1}))
        self.assertEqual(self.mails(), [])
        [poll] = self.polls(self.ann)
        self.assertEqual((poll["id"], poll["title"], poll["closes_on"], poll["closed"], poll["trip_id"]),
                         (1, "Dinner walk", "2027-04-20", False, None))
        self.assertEqual(poll["options"][1], {"id": 2, "starts_at": OPTIONS[1], "yes": 0, "maybe": 0, "no": 0,
                                              "mine": None})
        self.assertIn("yes_from", self.polls(1)[0]["options"][0])

    def test_only_organisers_make_and_delete(self):
        self.refused(403, "POST", "/polls", {"title": "x", "options": OPTIONS, "closes_on": "2027-04-20"}, who=self.ann)
        self.poll()
        self.refused(403, "DELETE", "/polls/1", who=self.ann)
        self.refused(403, "POST", "/polls/1/trip", {"option": 1, "places": 5}, who=self.ann)

    def test_bad_polls(self):
        good = {"title": "Dinner walk", "options": OPTIONS, "closes_on": "2027-04-20"}
        bads = [{"title": ""}, {"title": None}, {"title": 5}, {"options": OPTIONS[:1]},
                {"options": OPTIONS * 4}, {"options": "x"}, {"options": [OPTIONS[0], OPTIONS[0]]},
                {"options": [OPTIONS[0], "2027-03-01T08:00:00Z"]}, {"options": [OPTIONS[0], "soon"]},
                {"options": [OPTIONS[0], 5]}, {"closes_on": "2027-02-30"}, {"closes_on": "20/04"},
                {"closes_on": None}, {"closes_on": 20270420}]
        for bad in bads:
            body = {**good, **bad}
            self.assertEqual(self.call("POST", "/polls", body)[0], 400, bad)
        self.assertEqual(self.polls(), [])
        self.assertEqual(self.refused(400, "POST", "/polls", {**good, "options": []}) != "", True)

    def test_newest_first_and_delete(self):
        self.poll()
        self.poll(title="Second")
        self.assertEqual([p["id"] for p in self.polls()], [2, 1])
        self.ok("DELETE", "/polls/1")
        self.assertEqual([p["id"] for p in self.polls()], [2])
        self.refused(404, "DELETE", "/polls/1")
        self.refused(404, "PUT", "/polls/1/votes", {"votes": {}}, who=self.ann)
        self.refused(404, "POST", "/polls/1/trip", {"option": 1, "places": 5})
        self.assertEqual(self.poll(), 3)

    # ----- voting ----------------------------------------------------------------------------------

    def test_votes_and_counts(self):
        self.poll()
        self.assertEqual(self.vote(self.ann, **{"1": "yes", "2": "maybe"})[0], 200)
        self.vote(self.bob, **{"1": "yes", "2": "no", "3": "maybe"})
        self.vote(self.ann, **{"3": "no"})                      # others keep theirs
        options = self.polls(self.ann)[0]["options"]
        self.assertEqual([(o["yes"], o["maybe"], o["no"], o["mine"]) for o in options],
                         [(2, 0, 0, "yes"), (0, 1, 1, "maybe"), (0, 1, 1, "no")])
        self.vote(self.ann, **{"1": None})
        self.assertEqual(self.polls(self.ann)[0]["options"][0]["mine"], None)
        self.assertEqual(self.polls(self.bob)[0]["options"][0]["mine"], "yes")
        self.assertNotIn("yes_from", self.polls(self.bob)[0]["options"][0])

    def test_bad_votes_keep_nothing(self):
        self.poll()
        self.vote(self.ann, **{"1": "yes"})
        for votes in ({"1": "no", "9": "yes"}, {"1": "no", "2": "perhaps"}, {"1": "no", "2": 1}, {"x": "yes"}):
            self.assertEqual(self.call("PUT", "/polls/1/votes", {"votes": votes}, who=self.ann)[0], 400, votes)
        for body in ({}, {"votes": []}, {"votes": "yes"}):
            self.assertEqual(self.call("PUT", "/polls/1/votes", body, who=self.ann)[0], 400)
        self.assertEqual(self.polls(self.ann)[0]["options"][0]["mine"], "yes")

    def test_closing_day_is_the_last_day_for_answers(self):
        self.poll()
        self.at("2027-04-20T22:00:00Z")      # still the 20th in London
        self.assertEqual(self.vote(self.ann, **{"1": "yes"})[0], 200)
        self.assertFalse(self.polls(self.ann)[0]["closed"])
        self.at("2027-04-20T23:00:00Z")      # the 21st in London
        self.assertTrue(self.polls(self.ann)[0]["closed"])
        self.refused(409, "PUT", "/polls/1/votes", {"votes": {"1": "no"}}, who=self.ann)
        self.assertEqual(self.polls(self.ann)[0]["options"][0]["mine"], "yes")

    def test_member_zone_decides_the_day(self):
        self.ok("PATCH", "/me", {"timezone": "Pacific/Auckland"}, who=self.bob)
        self.poll()
        self.at("2027-04-20T13:00:00Z")      # the 21st in Auckland, the 20th in London
        self.assertTrue(self.polls(self.bob)[0]["closed"])
        self.assertFalse(self.polls(self.ann)[0]["closed"])

    def test_yes_order(self):
        self.poll()
        for who in (self.cy, self.ann, self.bob):
            self.vote(who, **{"1": "yes"})
        names = lambda: [p["name"] for p in self.polls()[0]["options"][0]["yes_from"]]
        self.assertEqual(names(), ["Cy Dee", "Ann Lee", "Bob Ray"])
        self.vote(self.cy, **{"1": "yes"})                      # saying it again keeps the place
        self.assertEqual(names(), ["Cy Dee", "Ann Lee", "Bob Ray"])
        self.vote(self.cy, **{"1": "maybe"})
        self.vote(self.cy, **{"1": "yes"})
        self.assertEqual(names(), ["Ann Lee", "Bob Ray", "Cy Dee"])

    def test_left_the_club_counts_nowhere(self):
        self.poll()
        self.vote(self.ann, **{"1": "yes"})
        self.vote(self.bob, **{"1": "yes"})
        self.ok("DELETE", f"/members/{self.ann}")
        option = self.polls()[0]["options"][0]
        self.assertEqual((option["yes"], [p["member_id"] for p in option["yes_from"]]), (1, [self.bob]))

    def test_merge_prefers_the_one_who_stays(self):
        double = self.member("Annie Lee Two")
        self.poll()
        self.vote(self.bob, **{"1": "yes"})
        self.vote(double, **{"1": "yes", "2": "yes"})
        self.vote(self.ann, **{"1": "no"})
        self.ok("POST", f"/members/{double}/merge", {"into": self.ann})
        options = self.polls()[0]["options"]
        self.assertEqual((options[0]["yes"], options[0]["no"]), (1, 1))      # Ann's own "no" counts, not the double's
        self.assertEqual([p["member_id"] for p in options[1]["yes_from"]], [self.ann])
        self.assertEqual(options[1]["yes"], 1)

    # ----- the trip --------------------------------------------------------------------------------

    def test_trip_from_poll_books_in_order(self):
        self.poll()
        for who in (self.cy, self.bob, self.ann):
            self.vote(who, **{"2": "yes"})
        self.vote(1, **{"2": "yes"})
        self.ok("PUT", "/me/emergency", {"name": "Sam", "phone": "1"}, who=1)
        before = len(self.ok("GET", "/log")["log"])
        status, reply = self.call("POST", "/polls/1/trip", {"option": 2, "places": 3})
        self.assertEqual(status, 201)
        trip = reply["id"]
        self.assertEqual(reply["booked"], [self.cy, self.bob, self.ann, 1])
        self.assertEqual(reply["left_out"], [])
        shown = self.ok("GET", f"/trips/{trip}")
        self.assertEqual((shown["title"], shown["starts_at"]), ("Dinner walk", OPTIONS[1]))
        self.assertEqual(self.standing(trip, self.ann)["status"], "going")
        self.assertEqual(self.standing(trip, 1)["status"], "waiting")
        self.assertEqual(sorted(self.mailed("booked")), ["ann", "bob", "cy"])
        self.assertEqual(self.mails("waiting"), [])        # the caller is put on the waiting list without a mail
        entries = self.ok("GET", "/log")["log"][before:]
        self.assertEqual(len(entries), 5)
        self.assertEqual(entries[0]["action"], "created a trip")
        self.assertEqual({e["action"] for e in entries[1:]}, {"signed up a member"})
        self.assertEqual(self.polls()[0]["trip_id"], trip)
        self.assertTrue(self.polls(self.ann)[0]["closed"])
        self.refused(409, "PUT", "/polls/1/votes", {"votes": {"1": "yes"}}, who=self.ann)
        self.refused(409, "POST", "/polls/1/trip", {"option": 1, "places": 3})

    def test_caller_who_said_yes_gets_no_mail(self):
        self.poll()
        self.vote(1, **{"1": "yes"})
        self.vote(self.ann, **{"1": "yes"})
        reply = self.ok("POST", "/polls/1/trip", {"option": 1, "places": 5})
        self.assertEqual(reply["booked"], [1, self.ann])
        self.assertEqual(self.mailed("booked"), ["ann"])

    def test_title_and_other_trip_details(self):
        self.poll()
        reply = self.ok("POST", "/polls/1/trip", {"option": 3, "places": 4, "title": "Own title", "grade": "easy",
                                                  "distance_km": 8})
        shown = self.ok("GET", f"/trips/{reply['id']}")
        self.assertEqual((shown["title"], shown["grade"]), ("Own title", "easy"))

    def test_bad_trip_requests(self):
        self.poll()
        for body in ({"option": 4, "places": 5}, {"option": 0, "places": 5}, {"option": "1", "places": 5},
                     {"places": 5}, {"option": 1}, {"option": 1, "places": 5, "starts_at": OPTIONS[1]},
                     {"option": 1, "places": 5, "repeat": {"every_days": 7, "times": 2}}):
            self.assertEqual(self.call("POST", "/polls/1/trip", body)[0], 400, body)
        self.assertEqual(self.ok("GET", "/trips")["trips"], [])

    def test_option_in_the_past_is_400(self):
        self.poll()
        self.at("2027-05-02T00:00:00Z")
        self.refused(400, "POST", "/polls/1/trip", {"option": 1, "places": 5})
        self.assertEqual(self.call("POST", "/polls/1/trip", {"option": 2, "places": 5})[0], 201)

    def test_trip_before_the_last_day(self):
        self.poll()
        self.assertEqual(self.call("POST", "/polls/1/trip", {"option": 1, "places": 5})[0], 201)

    def test_left_out_with_reasons(self):
        self.poll()
        self.vote(self.ann, **{"1": "yes"})
        self.vote(self.bob, **{"1": "yes"})
        other = self.trip(starts_at=OPTIONS[0], title="Clash")
        self.ok("POST", f"/trips/{other}/signup", {"member_id": self.ann})
        reply = self.ok("POST", "/polls/1/trip", {"option": 1, "places": 5})
        self.assertEqual(reply["booked"], [self.bob])
        self.assertEqual([e["member_id"] for e in reply["left_out"]], [self.ann])
        self.assertTrue(reply["left_out"][0]["message"])

    def test_deleted_trip_clears_trip_id_but_stays_closed(self):
        self.poll()
        trip = self.ok("POST", "/polls/1/trip", {"option": 1, "places": 5})["id"]
        self.ok("DELETE", f"/trips/{trip}")
        poll = self.polls()[0]
        self.assertEqual((poll["trip_id"], poll["closed"]), (None, True))
        self.refused(409, "POST", "/polls/1/trip", {"option": 2, "places": 5})

    def test_poll_delete_keeps_the_trip(self):
        self.poll()
        trip = self.ok("POST", "/polls/1/trip", {"option": 1, "places": 5})["id"]
        self.ok("DELETE", "/polls/1")
        self.assertEqual(self.ok("GET", f"/trips/{trip}")["title"], "Dinner walk")

    # ----- export ----------------------------------------------------------------------------------

    def test_export_and_old_export(self):
        self.poll()
        self.vote(self.ann, **{"1": "yes", "2": "no"})
        exported = self.ok("GET", "/export")
        self.assertEqual(len(exported["polls"]), 1)
        source = self.data / "new.json"
        source.write_text(json.dumps(exported))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.open(IMPORT_FILE=str(source))
        self.assertEqual(self.polls(self.ann)[0]["options"][0]["mine"], "yes")
        self.assertEqual(self.polls(self.ann)[0]["options"][1]["mine"], "no")
        old = {k: v for k, v in exported.items() if k not in ("polls", "poll_serial")}
        (self.data.parent / "old.json").write_text(json.dumps(old))
        again = self.data.parent / "fresh2"
        again.mkdir()
        self.data = again
        self.open(IMPORT_FILE=str(self.data.parent / "old.json"))
        self.assertEqual(self.polls(), [])
