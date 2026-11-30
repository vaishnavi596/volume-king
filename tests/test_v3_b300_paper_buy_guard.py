import os, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class BuyGuard(unittest.TestCase):
    def test_single_flight_and_duplicate_guard(self):
        with open(os.path.join(ROOT, "src", "main.py"), encoding="utf-8") as fh:
            m = fh.read()
        self.assertIn('busy=False,last_key=""', m)
        self.assertIn('if tk["busy"]:return', m)
        self.assertIn('time.time()-tk["last_at"]<20', m)
        self.assertIn('tk["busy"]=False', m)                      # always released
        self.assertIn("disabled=tk[\"busy\"]", m)                 # button greys out while the order is in flight
        self.assertIn("✅ BUY हो गया", m)


if __name__ == "__main__":
    unittest.main()
