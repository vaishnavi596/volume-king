import json, os, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import telegram_alerts as ta


class Telegram(unittest.TestCase):
    def test_cfg(self):
        f = tempfile.mktemp()
        self.assertIsNone(ta.load_cfg(f))
        json.dump({"token": "1:x", "chat_id": 5, "interval_s": 3}, open(f, "w"))
        self.assertEqual(ta.load_cfg(f)["interval_s"], ta.MIN_INTERVAL_S)   # never faster than Telegram allows
        self.assertIn("हर 20", ta.summary_line(f)); self.assertNotIn("1:x", ta.summary_line(f))
        os.remove(f)

    def test_lines(self):
        q = {"rows": {"NIFTY": {"ltp": 25812.4, "chg": 0.41}, "SENSEX": {"ltp": 84000}}}
        t = ta.market_line(q, "1 सौदा चल रहा", 0)
        self.assertIn("NIFTY 25,812 (+0.41%)", t); self.assertIn("SENSEX 84,000", t); self.assertIn("सौदा", t)
        self.assertIsNone(ta.market_line({"rows": {}}))
        self.assertIn("स्टॉप-लॉस", ta.event_text({"reason": "STOP_LOSS", "symbol": "X", "side": "BUY", "exit": 72.2, "pnl": -5033.6}))
        self.assertIn("नुकसान ₹5,034", ta.event_text({"reason": "STOP_LOSS", "pnl": -5033.6}))

    def test_send_never_leaks_token(self):
        def boom(req, timeout=0): raise RuntimeError("https://api.telegram.org/bot1:secret/sendMessage")
        ok, why = ta.send({"token": "1:secret", "chat_id": 1}, "x", opener=boom)
        self.assertFalse(ok); self.assertNotIn("secret", why)

    def test_wiring(self):
        root = Path(__file__).resolve().parents[1]
        self.assertIn("telegram_loop", (root / "backend/clone_signal_runner.py").read_text())
        self.assertIn("telegram_alerts", (root / "backend/server_report.py").read_text())
        inst = (root / "ops/install_server_away_20261127.sh").read_text()
        self.assertGreaterEqual(inst.count("telegram_alerts.py"), 4)
        sh = (root / "ops/install_telegram_20261130.sh").read_text()
        self.assertIn("read -rsp", sh); self.assertIn("0o600", sh)


if __name__ == "__main__":
    unittest.main()
