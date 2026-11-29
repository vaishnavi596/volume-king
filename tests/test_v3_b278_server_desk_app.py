import sys, time, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import v3_server_desk as d  # noqa: E402

MAIN = (ROOT / "src" / "main.py").read_text()
CLIENT = (ROOT / "src" / "clone_v2_gateway.py").read_text()
NOW = 1_800_000_000.0


def scanner(**kw):
    base = {"at": NOW - 10, "market_open": True, "super5": [
        {"symbol": "SBIN", "bias": "BULLISH", "score": 82, "durability": 74, "horizon": "2h", "yes": ["1m", "5m", "15m"], "no": ["news"]},
        {"symbol": "ITC", "bias": "BEARISH", "score": 78, "durability": 61, "horizon": "60m", "yes": ["5m"], "no": []}]}
    base.update(kw)
    return base


class Helpers(unittest.TestCase):
    def test_super_five_rows_and_staleness(self):
        rows = d.super_five_rows(scanner(), NOW)
        self.assertEqual([r[0] for r in rows], ["SBIN", "ITC"])
        self.assertIn("2 घंटे", rows[0][2]); self.assertEqual(rows[0][3], "green"); self.assertEqual(rows[1][3], "red")
        self.assertEqual(d.super_five_rows(scanner(at=NOW - 1000), NOW), [])            # market open: older than 300 s is unusable
        self.assertEqual(d.super_five_rows(None, NOW), [])
        self.assertNotEqual(d.super_five_rows(scanner(at=NOW - 1000, market_open=False), NOW), [])   # closed: 6 hours allowed

    def test_order_lines(self):
        t, c = d.order_line({"symbol": "SBIN", "side": "BUY", "qty": 5, "status": "CLOSED", "reason": "STOP_LOSS", "exit": 95, "pnl": -25})
        self.assertIn("स्टॉप-लॉस लगा", t); self.assertEqual(c, "red")
        t, c = d.order_line({"symbol": "ITC", "side": "SELL", "qty": 1, "status": "OPEN", "floating_pnl": 12.5, "to_stop_pct": 2.0})
        self.assertEqual(c, "green")
        t, c = d.order_line({"symbol": "ITC", "side": "SELL", "qty": 1, "status": "OPEN", "floating_pnl": 1.0, "to_stop_pct": 0.1})
        self.assertEqual(c, "yellow")                                                       # close to the stop-loss
        self.assertEqual(d.order_line({"symbol": "X", "side": "BUY", "qty": 1, "status": "OPEN"})[1], "yellow")

    def test_advice_and_suggest_lines(self):
        head, why, col = d.advice_line({"symbol": "SBIN", "action": "RAISE_STOP", "new_stop": 1300.5, "level": "act", "reasons": ["a", "b"]})
        self.assertIn("स्टॉप ऊपर करें", head); self.assertIn("1300.5", head); self.assertEqual(col, "red"); self.assertEqual(why, "a | b")
        lines = d.suggest_lines({"ok": True, "verdict": "सही", "stop": 1, "target": 3, "rr": 2.0, "stop_basis": "x", "target_basis": "y",
                                 "agree_pct": 80, "yes": ["T"], "no": [], "notes": ["n1"]})
        self.assertEqual(lines[0][1], "green"); self.assertIn(("n1", "yellow"), lines)
        self.assertEqual(d.suggest_lines({"ok": False, "reason": "r"})[0][0], "r")

    def test_option_entry_lines_always_say_not_a_guarantee(self):
        out = d.option_entry_lines({"ok": True, "plan": "WAIT", "text": "t", "premium": 100, "stop_premium": 80, "target_premium": 140,
                                    "max_pay": 106, "wait": [{"underlying": 1, "premium": 94, "rr": 2}], "notes": []})
        self.assertIn("106", out[1][0]); self.assertIn("94", out[2][0]); self.assertIn("गारंटी नहीं", out[-1][0])

    def test_alerts_are_new_only_once(self):
        seen = {}
        ev = [{"symbol": "SBIN", "reason": "TARGET", "pnl": 40, "closed_at": 100}]
        ch = [{"at": 105, "symbol": "ITC", "action": "EXIT", "title": "निकल जाइए"}, {"at": 106, "symbol": "X", "action": "HOLD", "title": "ok"}]
        first = d.new_alerts(seen, ev, ch)
        self.assertEqual(len(first), 2); self.assertEqual(first[0][1], "green"); self.assertEqual(first[1][1], "red")
        self.assertEqual(d.new_alerts(seen, ev, ch), [])


class Wiring(unittest.TestCase):
    def test_client_methods_are_read_only(self):
        for name in ("server_scanner", "server_chains", "server_quotes_since", "paper_advice", "paper_suggest", "paper_option_entry",
                     "paper_book", "paper_report", "paper_events", "server_report"):
            self.assertIn("def %s(" % name, CLIENT)
        self.assertIn('if path in self._READ_ONLY_EXTRA and method!="GET"', CLIENT)
        self.assertNotIn('"POST","advice"', CLIENT)

    def test_desk_page_is_registered_with_pollers(self):
        self.assertIn("pages=[dashboard,options,settings,scanner,watchlist,charts]", MAIN)   # B279: back to 6 tabs
        self.assertNotIn('"Desk"', MAIN)
        for t in ("page.run_task(server_desk_poll)", "page.run_task(server_scanner_poll)", "server_quotes_since", "desk_super_five_card(),"):
            self.assertIn(t, MAIN)
        self.assertEqual(MAIN.index("def desk_options_tiles():") < MAIN.index("pages=[dashboard"), True)

    def test_a_redraw_can_never_start_a_fetch_loop(self):
        seg = MAIN[MAIN.index("def request_desk_refresh"):MAIN.index("async def server_desk_poll")]
        self.assertIn('time.monotonic()-desk_cache.get("at",-1e9)<8', seg)
        self.assertIn('desk_cache["at"]=time.monotonic()', seg)

    def test_report_button_and_copy(self):
        for t in ('"health"', '"market"', '"orders"', "page.set_clipboard(desk_report_box.value", "रिपोर्ट कॉपी हो गई"):
            self.assertIn(t, MAIN)

    def test_no_order_function_added_to_the_desk(self):
        block = MAIN[MAIN.index("def desk_super_five_card"):MAIN.index("pages=[dashboard")]
        for bad in ("paper_open(", "paper_close(", "open-option", "live_orders_enabled=True"):
            self.assertNotIn(bad, block)
        self.assertEqual(block.count("paper_edit("), 1)   # B282: only the owner's "apply new stop/target" button edits protection levels


if __name__ == "__main__":
    unittest.main()
