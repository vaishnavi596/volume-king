import unittest
import v3_server_desk as d


class OrderStatus(unittest.TestCase):
    def test_profit_big_and_target_set(self):
        big, col, st = d.order_status({"side": "BUY", "qty": 65, "entry": 84, "floating_pnl": 1267.5, "stop": 80, "target": 100})
        self.assertEqual((big, col), ("+₹1,268", "green"))
        self.assertIn("टारगेट ₹100 सेट", st)
        self.assertIn("स्टॉप ₹80 सेट", st)
        self.assertIn("टारगेट से ≈", st)

    def test_loss_and_missing_target_warns(self):
        big, col, st = d.order_status({"side": "BUY", "qty": 10, "entry": 50, "floating_pnl": -200, "stop": 45, "target": None})
        self.assertEqual((big, col), ("-₹200", "red"))
        self.assertIn("⚠ टारगेट सेट नहीं", st)

    def test_waiting_for_price(self):
        self.assertEqual(d.order_status({"side": "BUY", "qty": 1, "entry": 1, "stop": 1, "target": 2})[0], "भाव का इंतज़ार")


if __name__ == "__main__":
    unittest.main()


class OrderTag(unittest.TestCase):
    def test_tag(self):
        t = d.order_tag({"entry": 94.1, "opened_at": 1796000000, "qty": 585}, 1, 2)
        self.assertTrue(t.startswith("सौदा 1/2 • एंट्री ₹94.10 • "))
        self.assertIn("मात्रा 585", t)
        self.assertEqual(d.order_tag({}, 2, 2), "सौदा 2/2")
