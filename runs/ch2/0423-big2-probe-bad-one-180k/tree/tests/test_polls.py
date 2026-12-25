"""Which day suits you? Polls, answers, and a trip made of one."""

import json
import unittest

from support import NOW, ClubTest

ONE, TWO, THREE = "2027-05-08T08:00:00Z", "2027-05-15T08:00:00Z", "2027-05-22T08:00:00Z"


class PollTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")

    def poll(self, **more):
        body = {"title": "Dinner walk", "options": [ONE, TWO, THREE], "closes_on": "2027-04-10", **more}
        return self.ok("POST", "/polls", body)["id"]

    def vote(self, who, poll, votes):
        return self.ok("PUT", f"/polls/{poll}/votes", {"votes": votes}, who=who)

    def polls(self, who=1):
        return self.ok("GET", "/polls", who=who)["polls"]

    def yes_from(self, poll=None):
        found = self.polls()[0 if poll is None else poll]
        return {o["id"]: [p["member_id"] for p in o["yes_from"]] for o in found["options"]}

    # ----- making one -----

    def test_create(self):
        status, reply = self.call("POST", "/polls", {"title": "T", "options": [ONE, TWO], "closes_on": "2027-04-10"})
        self.assertEqual(status, 201)
        self.assertEqual(reply, {"id": 1})
        self.assertEqual(self.mails(), [])
        self.assertEqual(self.refused(403, "POST", "/polls", {"title": "T", "options": [ONE, TWO],
                                                              "closes_on": "2027-04-10"}, who=self.ann) is not None, True)

    def test_bad_polls(self):
        good = {"title": "T", "options": [ONE, TWO], "closes_on": "2027-04-10"}
        for change in ({"title": ""}, {"title": 3}, {"options": [ONE]}, {"options": [ONE] * 2},
                       {"options": [ONE, "soon"]}, {"options": [ONE, 5]}, {"options": [ONE, "2027-03-01T08:00:00Z"]},
                       {"options": [ONE, TWO] + [f"2027-06-{n:02d}T08:00:00Z" for n in range(1, 10)]},
                       {"closes_on": "10/04/2027"}, {"closes_on": "2027-02-30"}, {"closes_on": "2027-03-01"},
                       {"closes_on": None}, {"options": "x"}):
            self.assertTrue(self.refused(400, "POST", "/polls", {**good, **change}), change)
        self.assertEqual(self.polls(), [])

    def test_ten_options_allowed_and_numbered_from_one(self):
        times = [f"2027-06-{n:02d}T08:00:00Z" for n in range(1, 11)]
        poll = self.poll(options=times)
        self.assertEqual([o["id"] for o in self.polls()[0]["options"]], list(range(1, 11)))
        self.assertEqual(poll, 1)

    # ----- answering -----

    def test_votes_counts_and_mine(self):
        poll = self.poll()
        self.vote(self.ann, poll, {"1": "yes", "2": "maybe", "3": None})
        self.vote(self.bob, poll, {"1": "yes", "2": "no"})
        got = self.polls(self.ann)[0]
        self.assertEqual([(o["yes"], o["maybe"], o["no"], o["mine"]) for o in got["options"]],
                         [(2, 0, 0, "yes"), (0, 1, 1, "maybe"), (0, 0, 0, None)])
        self.assertNotIn("yes_from", got["options"][0])
        self.assertEqual(self.polls(self.bob)[0]["options"][1]["mine"], "no")
        self.assertEqual(self.polls(self.cat)[0]["options"][0]["mine"], None)

    def test_options_not_mentioned_keep_theirs_and_null_clears(self):
        poll = self.poll()
        self.vote(self.ann, poll, {"1": "yes", "2": "no"})
        self.vote(self.ann, poll, {"2": None})
        mine = [o["mine"] for o in self.polls(self.ann)[0]["options"]]
        self.assertEqual(mine, ["yes", None, None])

    def test_bad_votes_keep_nothing(self):
        poll = self.poll()
        for votes in ({"1": "yes", "9": "yes"}, {"1": "yes", "2": "perhaps"}, {"1": True}, {"x": "yes"}, ["1"], None):
            self.assertTrue(self.refused(400, "PUT", f"/polls/{poll}/votes", {"votes": votes}, who=self.ann))
        self.assertTrue(self.refused(400, "PUT", f"/polls/{poll}/votes", {}, who=self.ann))
        self.assertEqual(self.polls(self.ann)[0]["options"][0]["mine"], None)

    def test_yes_from_in_order_and_changing_back_goes_last(self):
        poll = self.poll()
        for who in (self.ann, self.bob, self.cat):
            self.vote(who, poll, {"1": "yes"})
        self.assertEqual(self.yes_from()[1], [self.ann, self.bob, self.cat])
        self.vote(self.ann, poll, {"1": "maybe"})
        self.vote(self.ann, poll, {"1": "yes"})
        self.assertEqual(self.yes_from()[1], [self.bob, self.cat, self.ann])
        self.vote(self.bob, poll, {"1": "yes"})       # the same answer again changes nothing
        self.assertEqual(self.yes_from()[1], [self.bob, self.cat, self.ann])
        self.assertEqual(self.polls(1)[0]["options"][0]["yes_from"][0]["name"], "Bob Ray")

    def test_closed_after_the_last_day_not_on_it(self):
        poll = self.poll()
        self.set_time("2027-04-10T22:30:00Z")   # still the 10th in London
        self.vote(self.ann, poll, {"1": "yes"})
        self.assertFalse(self.polls()[0]["closed"])
        self.set_time("2027-04-10T23:00:00Z")   # the 11th in London
        self.assertTrue(self.polls()[0]["closed"])
        self.refused(409, "PUT", f"/polls/{poll}/votes", {"votes": {"1": "no"}}, who=self.ann)
        self.assertEqual(self.polls(self.ann)[0]["options"][0]["mine"], "yes")

    def test_refused_vote_is_in_the_log(self):
        poll = self.poll()
        self.set_time("2027-04-12T00:00:00Z")
        self.refused(409, "PUT", f"/polls/{poll}/votes", {"votes": {"1": "no"}}, who=self.ann)
        self.assertEqual(self.ok("GET", "/log")["log"][-1]["action"], "answered a poll")

    def test_newest_first(self):
        first, second = self.poll(), self.poll(title="Later")
        self.assertEqual([p["id"] for p in self.polls(self.ann)], [second, first])

    # ----- a trip of it -----

    def make(self, poll, option=1, who=1, **more):
        return self.call("POST", f"/polls/{poll}/trip", {"option": option, "places": 2, **more}, who=who)

    def test_trip_books_the_yes_in_order_and_waits_the_rest(self):
        poll = self.poll()
        for who in (self.cat, self.ann, self.bob):
            self.vote(who, poll, {"2": "yes"})
        self.vote(self.bob, poll, {"1": "yes"})
        status, reply = self.make(poll, 2)
        self.assertEqual(status, 201)
        trip = reply["id"]
        self.assertEqual(reply["booked"], [self.cat, self.ann, self.bob])
        self.assertEqual(reply["left_out"], [])
        view = self.ok("GET", f"/trips/{trip}")
        self.assertEqual([r["member_id"] for r in view["going"]], [self.cat, self.ann])
        self.assertEqual([r["member_id"] for r in view["waiting"]], [self.bob])
        self.assertEqual(view["title"], "Dinner walk")
        self.assertEqual(view["starts_at"], TWO)
        self.assertEqual(self.polls()[0]["trip_id"], trip)
        self.assertTrue(self.polls()[0]["closed"])
        self.assertEqual(sorted(self.mailed("booked")), ["ann", "cat"])

    def test_title_and_other_fields_and_forbidden_ones(self):
        poll = self.poll()
        status, reply = self.make(poll, 1, title="Dinner on the hill", meeting_point="Car park")
        self.assertEqual(status, 201)
        view = self.ok("GET", f"/trips/{reply['id']}")
        self.assertEqual((view["title"], view["meeting_point"]), ("Dinner on the hill", "Car park"))
        other = self.poll()
        for more in ({"starts_at": ONE}, {"repeat": {"every_days": 7, "times": 2}}):
            self.assertEqual(self.make(other, 1, **more)[0], 400)
        self.assertEqual(self.make(other, 1)[0], 201)

    def test_caller_is_booked_without_mail_and_logged(self):
        poll = self.poll()
        self.vote(1, poll, {"1": "yes"})
        self.vote(self.ann, poll, {"1": "yes"})
        before = len(self.ok("GET", "/log")["log"])
        _, reply = self.make(poll, 1)
        self.assertEqual(reply["booked"], [1, self.ann])
        self.assertEqual(self.mailed("booked"), ["ann"])
        actions = [e["action"] for e in self.ok("GET", "/log")["log"][before:]]
        self.assertEqual(actions.count("created a trip"), 1)
        self.assertEqual(actions.count("signed up a member"), 2)

    def test_second_trip_refused_even_after_the_first_is_deleted(self):
        poll = self.poll()
        _, reply = self.make(poll, 1)
        self.assertEqual(self.make(poll, 2)[0], 409)
        self.ok("DELETE", f"/trips/{reply['id']}")
        got = self.polls()[0]
        self.assertIsNone(got["trip_id"])
        self.assertTrue(got["closed"])
        self.assertEqual(self.make(poll, 2)[0], 409)
        self.refused(409, "PUT", f"/polls/{poll}/votes", {"votes": {"1": "yes"}}, who=self.ann)

    def test_bad_option_and_organiser_only(self):
        poll = self.poll()
        for option in (0, 4, "1", None, True):
            self.assertEqual(self.make(poll, option)[0], 400)
        self.assertEqual(self.make(poll, 1, who=self.ann)[0], 403)
        self.assertEqual(self.polls()[0]["trip_id"], None)

    def test_option_whose_time_has_passed(self):
        poll = self.poll(closes_on="2027-06-30")
        self.set_time("2027-05-10T00:00:00Z")
        self.assertEqual(self.make(poll, 1)[0], 400)
        self.assertEqual(self.make(poll, 2)[0], 201)

    # ----- taking away, leaving, merging, export -----

    def test_delete_and_404s(self):
        poll = self.poll()
        _, reply = self.make(poll, 1)
        self.assertEqual(self.call("DELETE", f"/polls/{poll}", who=self.ann)[0], 403)
        self.ok("DELETE", f"/polls/{poll}")
        self.assertEqual(self.polls(), [])
        self.ok("GET", f"/trips/{reply['id']}")
        for method, path, body in (("DELETE", f"/polls/{poll}", None), ("PUT", f"/polls/{poll}/votes", {"votes": {}}),
                                   ("POST", f"/polls/{poll}/trip", {"option": 1, "places": 2})):
            self.refused(404, method, path, body)

    def test_member_who_left_counts_nowhere(self):
        poll = self.poll()
        self.vote(self.ann, poll, {"1": "yes"})
        self.vote(self.bob, poll, {"1": "yes"})
        self.ok("DELETE", f"/members/{self.ann}")
        got = self.polls()[0]["options"][0]
        self.assertEqual((got["yes"], [p["member_id"] for p in got["yes_from"]]), (1, [self.bob]))
        _, reply = self.make(poll, 1)
        self.assertEqual(reply["booked"], [self.bob])

    def test_merge_keeper_answer_counts_first(self):
        poll = self.poll()
        self.vote(self.ann, poll, {"1": "yes", "2": "yes"})   # the double
        self.vote(self.cat, poll, {"1": "yes"})
        self.vote(self.bob, poll, {"1": "no", "3": "maybe"})  # the keeper
        self.ok("POST", f"/members/{self.ann}/merge", {"into": self.bob})
        got = self.polls()[0]["options"]
        self.assertEqual([p["member_id"] for p in got[0]["yes_from"]], [self.cat])
        self.assertEqual((got[0]["no"], got[0]["yes"]), (1, 1))
        self.assertEqual([p["member_id"] for p in got[1]["yes_from"]], [self.bob])
        self.assertEqual(got[2]["maybe"], 1)

    def test_export_carries_polls_and_old_export_loads(self):
        poll = self.poll()
        self.vote(self.ann, poll, {"1": "yes"})
        data = self.ok("GET", "/export")
        self.assertEqual(len(data["polls"]), 1)
        data.pop("exported_at", None)
        old = {k: v for k, v in data.items() if k not in ("polls", "poll_next")}
        path = self.data / "old.json"
        path.write_text(json.dumps(old))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        self.assertEqual(self.polls(), [])
        again = self.poll()
        self.assertEqual(again, 1)

    def test_log_entry_for_creating_and_answering(self):
        poll = self.poll()
        self.vote(self.ann, poll, {"1": "yes"})
        self.vote(self.ann, poll, {"1": "yes"})
        actions = [e["action"] for e in self.ok("GET", "/log")["log"]]
        self.assertEqual((actions.count("created a poll"), actions.count("answered a poll")), (1, 1))


from support import START  # noqa: E402

START_TIME = START


class PollClashTest(ClubTest):
    config = {"one_trip_at_a_time": True}

    def test_left_out_with_a_reason(self):
        other = self.trip(places=5, title="Clash")
        poll = self.poll(options=[START_TIME, TWO])
        self.join(other, self.ann)
        self.vote(self.ann, poll, {"1": "yes"})
        self.vote(self.bob, poll, {"1": "yes"})
        _, reply = self.make(poll, 1)
        self.assertEqual(reply["booked"], [self.bob])
        self.assertEqual([e["member_id"] for e in reply["left_out"]], [self.ann])
        self.assertTrue(reply["left_out"][0]["message"])

    def poll(self, **more):
        body = {"title": "Dinner walk", "options": [ONE, TWO, THREE], "closes_on": "2027-04-10", **more}
        return self.ok("POST", "/polls", body)["id"]

    def vote(self, who, poll, votes):
        return self.ok("PUT", f"/polls/{poll}/votes", {"votes": votes}, who=who)

    def make(self, poll, option=1, who=1, **more):
        return self.call("POST", f"/polls/{poll}/trip", {"option": option, "places": 2, **more}, who=who)

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")

if __name__ == "__main__":
    unittest.main()
