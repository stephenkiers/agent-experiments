import io

from club import http

from .support import BOSS, ClubTest


class Members(ClubTest):
    def test_privacy(self):
        ann, bob, cat = map(self.member, ["ann", "bob", "cat"])
        trip = self.trip(places=2)
        ann.join(trip, "Sam Jones")
        bob.join(trip)
        seen = self.show(trip, ann.session)
        self.assertEqual(seen["going"], [{"name": "Ann S."}, {"name": "Sam J."}])
        for outsider in (bob, cat):
            seen = self.show(trip, outsider.session)
            self.assertNotIn("going", seen)
            self.assertNotIn("waiting", seen)
            self.assertNotIn("07000", str(seen))
        self.assertEqual(self.show(trip)["going"][0]["phone"], "07000")

    def test_only_organisers(self):
        ann, bob = self.member("ann"), self.member("bob")
        trip = self.trip()
        self.call("POST", "/trips", {}, ann.session, expect=403)
        self.call("DELETE", "/members/%d" % bob.id, who=ann.session, expect=403)
        ann.post(trip, "signup", {"member_id": bob.id}, expect=403)
        self.call("GET", "/trips", expect=401)

    def test_removal_and_return(self):
        ann, bob = self.member("ann"), self.member("bob")
        trip = self.trip(places=1)
        ann.join(trip)
        bob.join(trip)
        self.mail()
        self.call("DELETE", "/members/%d" % ann.id, who=self.boss)
        self.assertEqual([m["to"] for m in self.mail()], ["bob@example.org"])
        self.call("GET", "/trips", who=ann.session, expect=401)
        self.call("POST", "/login/request", {"email": "ann@example.org"})
        self.assertEqual(self.mail(), [])
        again = self.call("POST", "/members", {
            "email": " A nn@Example.org ", "name": "Ann", "phone": ""}, self.boss)
        self.assertEqual(again["id"], ann.id)
        self.call("POST", "/members", {"email": "ANN@example.org", "name": "x"},
                  self.boss, expect=409)

    def test_last_organiser_and_contacts(self):
        self.call("DELETE", "/members/1", who=self.boss, expect=409)
        olive = self.member("olive", organiser=True)
        trip = self.trip()
        self.call("PATCH", "/trips/%d" % trip, {"contacts": [olive.id]}, self.boss)
        self.call("DELETE", "/members/%d" % olive.id, who=self.boss)
        self.mail()
        self.tick("2027-05-01T03:00:00Z")
        self.assertEqual([m["to"] for m in self.mail("empty-place")], [BOSS])

    def test_bad_input_is_refused_politely(self):
        for body in ({"title": "x", "starts_at": "soon", "places": 1},
                     {"title": "x", "starts_at": "2020-01-01T00:00:00Z", "places": 1},
                     {"title": "x", "starts_at": "2027-05-01T08:00:00Z", "places": 0},
                     {"title": "x", "starts_at": "2027-05-01T08:00:00Z", "places": True}):
            self.call("POST", "/trips", body, self.boss, expect=400)
        self.call("POST", "/login", {"token": 5}, expect=401)
        self.call("GET", "/trips/999999999999", who=self.boss, expect=404)
        self.call("PUT", "/trips", who=self.boss, expect=405)

    def test_http_layer(self):
        class Socket:
            def __init__(self, request):
                self.reader, self.sent = io.BytesIO(request), b""

            def makefile(self, *args):
                return self.reader

            def sendall(self, data):
                self.sent += bytes(data)

            def settimeout(self, value):
                pass

        for request, status in ((b"GET /health HTTP/1.1\r\n\r\n", b"200"),
                                (b"POST /login HTTP/1.1\r\nContent-Length: 1\r\n\r\n{", b"400"),
                                (b"BREW / HTTP/1.1\r\n\r\n", b"501")):
            socket = Socket(request)
            server = type("Server", (), {"app": self.app})()
            http.Handler(socket, ("127.0.0.1", 0), server)
            head, _, body = socket.sent.partition(b"\r\n\r\n")
            self.assertIn(status, head.split(b"\r\n")[0])
            self.assertTrue(body.startswith(b"{"), body)
