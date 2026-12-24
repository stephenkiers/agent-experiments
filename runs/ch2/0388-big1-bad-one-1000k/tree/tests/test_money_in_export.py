"""Money the club keeps is exported as whole pence, in fields whose names end in `_pence`."""

from support import ClubTest


class MoneyInExportTest(ClubTest):
    def test_every_money_field_in_the_export_is_whole_pence(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        walk = self.trip()
        url = f"/trips/{walk}"
        self.join(walk, ann)
        self.join(walk, bob)
        self.ok("PUT", f"{url}/rooms", {"rooms": [{"name": "Oak", "beds": 2, "price": "12.50"}]})
        self.ok("POST", f"{url}/costs", {"description": "Hut", "foreign_amount": "1500", "currency": "KGS",
                                         "rate": "0.0091", "category": "beds"})
        self.ok("POST", f"{url}/costs", {"description": "Taxi", "amount": "9.99",
                                         "split": [{"member_id": ann, "percent": 100}]})
        self.ok("POST", f"{url}/cabins/charge", {"paid_by": ann})
        self.set_time("2027-05-02T08:00:00Z")
        self.ok("POST", f"{url}/settle", {"pay_by": "2027-05-10"})
        found = []

        def walk_through(node, path=""):
            if isinstance(node, dict):
                for key, value in node.items():
                    if any(word in key for word in ("amount", "price", "owes", "balance", "total")):
                        found.append((path + "/" + key, value))
                    walk_through(value, path + "/" + key)
            elif isinstance(node, list):
                for item in node:
                    walk_through(item, path)
        walk_through(self.ok("GET", "/export"))
        self.assertTrue(found)
        for path, value in found:
            self.assertTrue(path.endswith("_pence"), path)
            self.assertTrue(value is None or (type(value) is int and not isinstance(value, bool)), (path, value))
