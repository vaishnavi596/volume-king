"""B671 (owner 23 Dec "BSE डबल हो गया"): a name shown in the board on top of the Watchlist is not repeated in the list below; the cards show the newest
price known (the server's when it is newer than the phone's saved candle). Runs the real app_main with the test controls."""
import pathlib
import sys
import time
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]
from test_audit import start

BOX = {"b": 70, "s": 30, "t": 1}


def board(names=("NIFTY", "BANKNIFTY", "SENSEX", "BSE"), at=None):
    return {"at": at or time.time(), "open_n": 0, "rows": [{"n": n, "idx": n != "BSE", "d": 1, "pct": 72, "px": 4299.9, "why": ""} for n in names]}


def texts(c, out=None, seen=None):
    out = [] if out is None else out
    seen = set() if seen is None else seen
    if c is None or id(c) in seen or isinstance(c, (str, int, float)):
        return out
    seen.add(id(c))
    if isinstance(c, (list, tuple)):
        for x in c:
            texts(x, out, seen)
        return out
    for k in ("value", "text"):
        v = getattr(c, k, None)
        if isinstance(v, str):
            out.append(v)
    for k in ("content", "controls", "title", "spans"):
        v = getattr(c, k, None)
        if v is not None and not isinstance(v, str):
            texts(v, out, seen)
    return out


class Split(unittest.TestCase):
    def setUp(self):
        _, self.ui = start({"source": "Dhan", "scanner_live": False})
        self.ui["watch_groups"][0][:] = ["TECHM", "BSE", "RELIANCE"]
        self.ui["active_watch"][0] = 0
        self.dc = self.ui["desk_cache"]

    def cards(self, **k):
        self.dc["cards"] = dict({"morning": {"v": 1}, "board": board()}, **k)

    def shown(self):
        self.ui["fill_watch"]()
        return set(self.ui["watch_row_cells"])

    def test_no_board_yet_bse_stays_in_the_list(self):
        self.dc["cards"] = None
        self.assertEqual(self.shown(), {"TECHM", "BSE", "RELIANCE"})
        self.assertEqual(self.ui["watch_chip_counts"]()["All"], 3)
        self.assertIsNone(self.ui["watch_home_text"]())

    def test_old_server_without_the_morning_part(self):
        self.dc["cards"] = {"board": board()}
        self.assertEqual(self.ui["watch_board_names"](), set())

    def test_board_name_is_not_repeated_and_counts_follow(self):
        self.cards()
        self.assertEqual(self.shown(), {"TECHM", "RELIANCE"})
        self.assertEqual(self.ui["watch_chip_counts"]()["All"], 2)
        self.assertIn("ऊपर 4 नाम", self.ui["watch_home_text"]())

    def test_search_still_finds_it(self):
        self.cards()
        self.ui["search"].value = "BSE"
        self.assertEqual(self.shown(), {"BSE"})
        self.ui["search"].value = ""

    def test_a_gap_keeps_the_last_board(self):
        self.cards()
        self.shown()
        self.dc["cards"] = {"morning": {"v": 1}, "board": board(at=time.time() - 900)}
        self.assertEqual(self.shown(), {"TECHM", "RELIANCE"})
        self.assertIn("BSE", " ".join(texts(self.ui["watch_index_board"]())))

    def test_late_board_asks_for_a_new_list(self):
        self.dc["cards"] = None
        self.shown()
        self.ui["current"][0] = 4
        self.ui["refresh_pending"][0] = True
        self.ui["refresh_target"][0] = None
        self.cards()
        self.ui["watch_index_board"]()
        self.assertEqual(self.ui["refresh_target"][0], 4)

    def test_trades_and_detail_are_reachable_from_the_board(self):
        self.cards()
        self.dc["mhist"] = {"rows": {"BSE": {"n": 16, "w": 11, "net": 4974, "days": [["2026-12-23", 0.5, 0, 0, 0.6, 0.2, 0, "U", 1.2, 0.6]]}}}
        t = " ".join(texts(self.ui["watch_index_board"]()))
        self.assertIn("16 सौदे, 11 जीते", t)
        self.assertIn("पूरा ▾", t)
        self.assertNotIn("30मि", t)
        self.ui["board_flip"]("BSE")
        t = " ".join(texts(self.ui["watch_index_board"]()))
        self.assertIn("कम ▴", t)
        self.assertIn("30मि", t)
        self.assertNotIn("16 सौदे", " ".join(texts(self.ui["pool_board_view"](board()))))   # Home's use of the same board stays as it was

    def test_old_batches_box_is_gone(self):
        src = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
        self.assertNotIn("टोलियाँ", src)


class Price(unittest.TestCase):
    def setUp(self):
        _, self.ui = start({"source": "Dhan", "scanner_live": False})
        self.now = time.time()
        d = self.now - 2 * 86400
        self.ui["chart_snapshots"][("TECHM", "1m", self.ui["provider_generation"][0])] = {
            "source": "Dhan", "_scanner_timeframe": "1m", "bars": [[d, 949, 949, 949, 949.0, 5]], "historical": True, "live_verified": False}

    def table(self, at, op, **r):
        self.ui["server_quotes_cache"]["table"] = {"at": at, "market_open": op, "rows": {"TECHM": dict({"ltp": 926.2, "t": at - 60}, **r)}}

    def test_newer_server_price_wins_over_an_old_candle(self):
        self.table(self.now - 3600, False)
        p, s = self.ui["watch_price_and_status"]("TECHM")
        self.assertTrue(p.startswith("₹926.2 • "))
        self.assertIn("लाइव नहीं", s)

    def test_live_server_price_is_marked_live_and_held_ten_seconds(self):
        self.table(self.now, True)
        self.assertEqual(self.ui["watch_price_and_status"]("TECHM"), ("₹926.2", "सर्वर का भाव • लाइव"))
        self.table(self.now, True, ltp=927.0)
        self.assertEqual(self.ui["watch_price_and_status"]("TECHM")[0], "₹926.2")

    def test_older_server_price_does_not_replace_a_newer_candle(self):
        self.table(self.now - 5 * 86400, False)
        self.assertEqual(self.ui["watch_price_and_status"]("TECHM")[0], "HIST 949.00")

    def test_bad_server_values(self):
        for bad in (None, 0, -1, "x", float("nan"), True):
            self.table(self.now, True, ltp=bad)
            self.assertEqual(self.ui["watch_price_and_status"]("TECHM")[0], "HIST 949.00")


if __name__ == "__main__":
    unittest.main()
