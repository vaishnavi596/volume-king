import sys, tempfile, time, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "backend"))
import server_report as sr  # noqa: E402


class B491(unittest.TestCase):
    def test_closed_order_shows_entry_exit_gross_costs_net(self):
        d = tempfile.mkdtemp()
        orders = {"count": 1, "open": 0, "orders": [{"symbol": "TCS", "side": "BUY", "qty": 225, "reason": "STOP_LOSS", "status": "CLOSED",
                  "entry": 79.35, "exit": 67.45, "pnl": -2677.5, "costs": 159.5, "net_pnl": -2837.0, "opened_at": 1765268040, "mode": "PAPER"}]}
        text = sr.build(Path(d), time.time(), False, None, orders, None, "orders")["text"]
        self.assertIn("एंट्री 79.35 → निकास 67.45", text)
        self.assertIn("ख़र्च के बाद -2837.0", text)
        self.assertNotIn("भाव नहीं मिला", text)

    def test_simulator_off_prints_no_old_sim_lines(self):
        d = Path(tempfile.mkdtemp())
        (d / "sim-stderr.log").write_text("old KILLED_LOW_MEMORY")
        (d / "sim-latest.json").write_text('{"failed": true, "at": 1}')
        out = sr.build(d, time.time(), False, None, None, None, "market")
        text = out["text"]
        self.assertNotIn("KILLED_LOW_MEMORY", text)
        self.assertNotIn("पिछली रात का चलना पूरा नहीं हुआ", text)


if __name__ == "__main__":
    unittest.main()
