import os, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class NoPhonePull(unittest.TestCase):
    def test_guards(self):
        m = open(os.path.join(ROOT, "src", "main.py"), encoding="utf-8").read()
        self.assertIn("def server_table_fresh():", m)
        self.assertGreaterEqual(m.count("server_table_fresh()"), 3)
        i = m.index("async def watch_three_minute_warmup")
        self.assertIn("server_table_fresh()", m[i:i + 1200])      # warm-up guard sits in the initial guard
        j = m.index("async def auto_scan_loop")
        self.assertIn("server_table_fresh()", m[j:j + 1500])


if __name__ == "__main__":
    unittest.main()


class ManualRunGuard(unittest.TestCase):
    def test_manual_run_uses_server_table(self):
        m = open(os.path.join(ROOT, "src", "main.py"), encoding="utf-8").read()
        i = m.index("async def scan_market(allow_network=True):")
        self.assertIn("server_table_fresh()", m[i:i + 600])
        self.assertIn("सर्वर तालिका से भरा", m[i:i + 1200])


class B302Guards(unittest.TestCase):
    def test_index_candle_poll_waits_for_server_table(self):
        src = open(os.path.join(os.path.dirname(__file__), "..", "src", "main.py"), encoding="utf-8").read()
        i = src.index("async def dhan_index_candle_poll")
        self.assertIn("not server_table_fresh()", src[i:i + 3500])

    def test_chart_timeframe_own_row_and_short_news_chip(self):
        src = open(os.path.join(os.path.dirname(__file__), "..", "src", "main.py"), encoding="utf-8").read()
        self.assertIn("ft.Row([symbol]),ft.Row([timeframe])", src)
        self.assertIn('"N • खबर: "', src)
