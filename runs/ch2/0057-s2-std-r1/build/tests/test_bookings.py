from tests.support import ORGANISER, ClubTestCase

LATE = "2027-04-30T09:00:00Z"
GOING = {"status": "going"}


def waiting(position: int) -> dict[str, object]:
    return {"status": "waiting", "position": position}


class WaitingListTests(ClubTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.ann = self.member("Ann Ames")[1]
        self.bob = self.member("Bob Bell")[1]
        self.cat = self.member("Cat Cole")[1]

    def test_full_trip_queues_and_dropout_moves_first_up_with_email(self) -> None:
        trip = self.trip(1)
        self.assertEqual(self.sign_up(trip, self.ann), GOING)
        self.assertEqual(self.sign_up(trip, self.bob), waiting(1))
        self.assertEqual(self.sign_up(trip, self.cat), waiting(2))
        self.drop_out(trip, self.ann)
        self.assertEqual(self.names(trip, "going"), ["Bob"])
        self.assertEqual(self.recipients("promoted"), ["bob"])

    def test_rejoining_goes_to_the_back(self) -> None:
        trip = self.trip(1)
        for session in (self.ann, self.bob, self.cat):
            self.sign_up(trip, session)
        self.drop_out(trip, self.bob)
        self.assertEqual(self.sign_up(trip, self.bob), waiting(2))

    def test_repeating_calls_changes_nothing(self) -> None:
        trip = self.trip(1)
        self.sign_up(trip, self.ann)
        sent = len(self.mail())
        self.assertEqual(self.sign_up(trip, self.ann), GOING)
        self.drop_out(trip, self.bob)
        self.assertEqual(len(self.mail()), sent)

    def test_late_window_offers_and_first_to_accept_wins(self) -> None:
        trip = self.trip(1)
        for session in (self.ann, self.bob, self.cat):
            self.sign_up(trip, session)
        self.set_time(LATE)
        self.drop_out(trip, self.ann)
        self.assertEqual(self.names(trip, "going"), [])
        self.assertEqual(self.recipients("offer"), ["bob", "cat"])
        accept = f"/trips/{trip}/accept"
        self.assertEqual(self.call("POST", accept, {}, self.cat), GOING)
        self.call("POST", accept, {}, self.bob, status=409)
        self.assertEqual(self.names(trip, "going"), ["Cat"])

    def test_late_newcomer_cannot_jump_the_waiting_list(self) -> None:
        trip = self.trip(1)
        self.sign_up(trip, self.ann)
        self.sign_up(trip, self.bob)
        self.set_time(LATE)
        self.drop_out(trip, self.ann)
        self.assertEqual(self.sign_up(trip, self.cat), waiting(2))
        self.assertEqual(self.recipients("offer"), ["bob", "cat"])

    def test_late_newcomer_takes_a_place_nobody_waits_for(self) -> None:
        trip = self.trip(1)
        self.set_time(LATE)
        self.assertEqual(self.sign_up(trip, self.ann), GOING)

    def test_pair_waits_together_and_a_single_behind_takes_one_place(self) -> None:
        trip = self.trip(2)
        self.sign_up(trip, self.ann)
        self.sign_up(trip, self.organiser)
        self.assertEqual(self.sign_up(trip, self.bob, guest_name="Gil Guest"), waiting(1))
        self.sign_up(trip, self.cat)
        self.drop_out(trip, self.ann)
        self.assertEqual(self.names(trip, "going"), [ORGANISER.split("@")[0], "Cat"])
        self.assertEqual(self.names(trip, "waiting"), ["Bob"])

    def test_refused_guest_leaves_own_booking_alone(self) -> None:
        trip = self.trip(1)
        self.sign_up(trip, self.ann)
        self.sign_up(trip, self.ann, status=409, guest_name="Gil Guest")
        self.assertEqual(self.show(trip)["places_taken"], 1)

    def test_guest_takes_a_place_and_removing_them_frees_it(self) -> None:
        trip = self.trip(2)
        self.sign_up(trip, self.ann)
        self.sign_up(trip, self.ann, guest_name="Gil Guest")
        self.assertEqual(self.show(trip)["places_taken"], 2)
        self.sign_up(trip, self.bob)
        self.sign_up(trip, self.ann, guest_name=None)
        self.assertEqual(self.names(trip, "going"), ["Ann", "Bob"])

    def test_cutting_places_removes_nobody_and_raising_them_fills_in_order(self) -> None:
        trip = self.trip(2)
        for session in (self.ann, self.bob):
            self.sign_up(trip, session)
        self.call("PATCH", f"/trips/{trip}", {"places": 1}, self.organiser)
        self.assertEqual(self.show(trip)["places_taken"], 2)
        self.assertEqual(self.sign_up(trip, self.cat), waiting(1))
        self.call("PATCH", f"/trips/{trip}", {"places": 3}, self.organiser)
        self.assertEqual(self.names(trip, "going"), ["Ann", "Bob", "Cat"])

    def test_nobody_can_sign_up_once_started(self) -> None:
        trip = self.trip(1)
        self.set_time("2027-05-01T08:00:00Z")
        self.sign_up(trip, self.ann, status=409)

    def test_only_organisers_act_for_others(self) -> None:
        trip = self.trip(1)
        dee, _ = self.member("Dee Dunn")
        self.sign_up(trip, self.ann, status=403, member_id=dee)
        self.sign_up(trip, self.organiser, member_id=dee)
        self.assertEqual(self.names(trip, "going"), ["Dee"])
        self.assertIn("organiser", self.mail("booking", "dee@example.org")[0]["body"])
