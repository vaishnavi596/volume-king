"""B715 (owner's Options page of 29 Dec 2026, 22:21): the trade check shows the money after costs, as the order list does, and names the right / wrong signals once."""
import json
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "backend")]
import brain_memory  # noqa: E402
import trade_review as tr  # noqa: E402

YES, NO = ["1m", "5m", "15m", "vwap", "prev_close", "trend5d", "momentum", "T", "F", "M60"], ["trend30d", "C", "O"]
CTX = {"agree": {"pct": 77, "yes": YES, "no": NO}}


def row(pnl, net, reason="TARGET"):
    return {"id": "a", "symbol": "BSE 4200 PE 25Jan27", "pnl": pnl, "net": net, "reason": reason, "r_final": 0.7, "mfe_r": 0.8, "mae_r": -0.1, "hold_min": 9, "ctx": CTX}


class Review(unittest.TestCase):
    def test_the_money_is_after_costs(self):
        rv = tr.review_row(row(1466.0, 1416.0))
        self.assertTrue(rv["why"][0].startswith("मुनाफ़ा ₹1,416 •"))
        self.assertEqual((rv["pnl"], rv["won"]), (1416.0, True))
        self.assertTrue(tr.review_row(row(-505.0, -555.0, "STOP_LOSS"))["why"][0].startswith("नुकसान ₹555 •"))
        self.assertTrue(tr.review_row(row(1466.0, None))["why"][0].startswith("मुनाफ़ा ₹1,466 •"))   # an old row without its costs: as before

    def test_a_profit_smaller_than_the_costs(self):
        rv = tr.review_row(row(30.0, -20.0, "SQUARE_OFF"))
        self.assertTrue(rv["why"][0].startswith("नुकसान ₹20 •"))
        self.assertIn("ख़र्च (₹50)", rv["why"][1])
        self.assertEqual((rv["won"], rv["right"]), (True, YES))   # the direction was right: the scoreboard counts it as before

    def test_the_bank_hands_over_the_net(self):
        with tempfile.TemporaryDirectory() as d:
            b = brain_memory.BrainMemory(str(Path(d) / "m.sqlite3"))
            for i, js in enumerate((json.dumps({"net_pnl": 1416.0}), "{broken", None)):
                b.db.execute("INSERT INTO trades(id,symbol,status,pnl,closed_at,pos_json) VALUES(?,?,?,?,?,?)", (str(i), "BSE", "CLOSED", 1466.0, 10.0 - i, js))
            got = b.closed_rows()
            b.db.close()
        self.assertEqual([r["net"] for r in got], [1416.0, None, None])
        self.assertNotIn("pos_json", got[0])

    def test_the_phone_names_the_signals_once(self):
        main = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
        body = textwrap.dedent(main[main.index("    def desk_review_body():"):main.index("    def desk_options_tiles():")])
        said = []

        class Ft:
            Column = staticmethod(lambda *a, **k: None)
        env = dict(ft=Ft, desk_cache={"review": {"ok": True, "reviews": [tr.review_row(row(1466.0, 1416.0))]}}, note=said.append, txt=lambda s, *a: said.append(s), GOLD=1, WHITE=2)
        exec(body, env)
        env["desk_review_body"]()
        self.assertEqual([s for s in said if "सही" in s and "1m" in s], ["सही रहे: " + ", ".join(YES)])       # every name, one time
        self.assertEqual([s for s in said if "trend30d" in s], ["ग़लत रहे: " + ", ".join(NO)])


if __name__ == "__main__":
    unittest.main()
