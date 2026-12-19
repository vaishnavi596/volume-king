"""B610 (owner 18 Dec "हाँ, जोड़ दें"): on a weekday 08:00-09:00 IST, a Dhan token that would end before 15:45 that day is
replaced before the open (the 2-hour rule alone moved the renewal into market hours about every 12 days)."""
import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from backend import dhan_totp_keeper as k
from tests.test_b531_dhan_totp_keeper import CID, OLD, NEW, PIN, SECRET, FakeDhan

IST = ZoneInfo("Asia/Kolkata")


def frozen_store_clock(ts):
    """B622: the expiry store checks 'expiry is in the future' with the real clock; these tests run on a fixed 18 Dec 2026 day,
    so the store's clock is pinned to the test's own time (no change to the keeper or the store)."""
    import sys as _sys
    from datetime import datetime as _dt, timezone as _tz
    from unittest import mock as _mock
    mod = _sys.modules[k.save_expiry_metadata.__module__]
    class _Fixed(_dt):
        @classmethod
        def now(cls, tz=None):
            return _dt.fromtimestamp(ts[0] if isinstance(ts, list) else ts, tz or _tz.utc)
    return _mock.patch.object(mod, "datetime", _Fixed)


def at(h, m, day=18):   # 18 Dec 2026 = Friday, 19 = Saturday
    return datetime(2026, 12, day, h, m, 10, tzinfo=IST).timestamp()


def iso(ts):
    return datetime.fromtimestamp(ts, IST).isoformat()


class PreMarket(unittest.TestCase):
    def test_window_rule(self):
        self.assertTrue(k.ends_in_market(iso(at(11, 0)), at(8, 10)))
        self.assertTrue(k.ends_in_market(iso(at(15, 45) - 10), at(8, 50)))
        self.assertFalse(k.ends_in_market(iso(at(11, 0)), at(7, 50)))       # before 08:00
        self.assertFalse(k.ends_in_market(iso(at(11, 0)), at(9, 0)))        # market already open: the 2-hour rule decides
        self.assertFalse(k.ends_in_market(iso(at(16, 30)), at(8, 10)))      # ends after the close
        self.assertFalse(k.ends_in_market(iso(at(11, 0, 19)), at(8, 10, 19)))   # Saturday
        self.assertFalse(k.ends_in_market("bad", at(8, 10)))

    def test_keeper_makes_the_token_before_the_open(self):
        d = tempfile.mkdtemp()
        cfg = {"token_file": os.path.join(d, "t"), "expiry_file": os.path.join(d, "e.json"), "state_file": os.path.join(d, "s"),
               "secrets_file": os.path.join(d, "x.env"), "client_id": CID, "pin": PIN, "totp_secret": SECRET}
        Path(cfg["token_file"]).write_text(OLD + "\n")
        os.chmod(cfg["token_file"], 0o600)
        Path(cfg["secrets_file"]).write_text("x")
        now = at(8, 10) // 30 * 30 + 10
        _clk = frozen_store_clock(now + 600); _clk.start(); self.addCleanup(_clk.stop)
        code, h = k.run_once(cfg, opener=FakeDhan(valid={OLD}, validity_hours=3, now=now), now=now, sleep=lambda s: None)
        self.assertEqual((code, h["action"]), (0, "generated"))
        self.assertEqual(Path(cfg["token_file"]).read_text().strip(), NEW)
        code, h = k.run_once(cfg, opener=FakeDhan(valid={NEW}, validity_hours=24, now=now + 600), now=now + 600, sleep=lambda s: None)
        self.assertEqual(h["action"], "none")   # the fresh token ends tomorrow: nothing more to do


    def test_normal_update_refreshes_the_keeper_file(self):
        src = (Path(__file__).resolve().parents[1] / "ops" / "install_server_away_20261127.sh").read_text(encoding="utf-8")
        self.assertIn('sudo install -m 644 "$WORK/dhan_totp_keeper.py" /opt/bot-king-renewal/backend/dhan_totp_keeper.py', src)
        self.assertIn('grep -q "def ends_in_market"', src)


if __name__ == "__main__":
    unittest.main()
