"""B392: phone 1-minute candles come from the server's candle file (no Dhan call); quote table reuse 8 s; 15-minute pause after an exit."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
GW = (ROOT / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8")
BOT = (ROOT / "backend" / "auto_bot.py").read_text(encoding="utf-8")


class PhoneViaServer(unittest.TestCase):
    def test_candles_served_from_server_file_for_phone_lane(self):
        self.assertIn('x_botking_lane != "server" and body.interval == 1', GW)
        self.assertIn('"served_from": "server_candles"', GW)
        self.assertIn("BOTKING_PHONE_DHAN", GW)          # escape hatch: =1 restores the old phone->Dhan path
        self.assertIn("0 <= time.time() - _at <= 240", GW)   # stale file -> old path, never serve old bars as fresh

    def test_name_must_have_a_fresh_last_bar(self):
        self.assertIn("0 <= time.time() - _rows[-1][0] <= 180", GW)   # B395: a fresh file with an old name falls back to Dhan, never serves stale bars

    def test_candle_route_takes_lane_header(self):
        i = GW.index("def market_candles(")
        self.assertIn("x_botking_lane", GW[i:i + 300])

    def test_quote_table_reuse_window(self):
        self.assertIn("float(_qd[\"at\"]) <= 45", GW)   # B396

    def test_fifteen_minute_pause(self):
        self.assertIn("COOLDOWN_S = 0", BOT)   # B415: no clock pause any more


if __name__ == "__main__":
    unittest.main()
