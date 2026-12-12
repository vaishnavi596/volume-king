"""B541: the box snapshot carries the bot's own vote numbers (V box vote, FV filter vote, S shadow) per row; kill switch BOTKING_BOX_VOTE_FIELDS=0."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient
from backend.clone_v2_gateway import create_app


def cell(b):
    return {"b": b, "s": 100 - b}


ROWS = {
    "NIFTY": {"T": cell(60), "C": cell(70), "F": cell(80), "O": cell(50), "M": {"h30": {"b": 90, "s": 10}, "h60": {"b": 90, "s": 10}}},
    "INFY": {"T": cell(40), "C": cell(30), "M": {"h30": {"b": 50, "s": 50}}, "O": cell(40)},   # F missing -> only 3 boxes
}
SCAN = {"NIFTY": {"5m": {"votes": [["Volume", 1], ["MACD", 1], ["EMA Cross", 1], ["Supertrend", 1], ["VWAP", -1]]}}}


class BoxVoteFields(unittest.TestCase):
    def setUp(self):
        self.key = b"k" * 32
        self.d = tempfile.TemporaryDirectory()
        self.boxes = Path(self.d.name) / "boxes.json"
        self.scan = Path(self.d.name) / "scan.json"
        self.boxes.write_text(json.dumps({"at": 1, "rows": ROWS}))
        self.scan.write_text(json.dumps({"at": 1, "rows": SCAN}))
        self.env = mock.patch.dict(os.environ, {"BOTKING_BOXES_FILE": str(self.boxes), "BOTKING_SCANNER_FILE": str(self.scan)})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.d.cleanup()

    def get(self):
        http = TestClient(create_app(key_bytes=self.key))
        r = http.get("/clone-v2/snapshot/boxes", headers={"X-BotKing-Key": self.key.decode()})
        self.assertEqual(r.status_code, 200)
        return r.json()

    def test_rows_carry_the_bots_own_numbers(self):
        try:
            from backend import auto_bot as ab
        except ImportError:
            import auto_bot as ab
        data = self.get()
        nifty = data["rows"]["NIFTY"]
        d, p, n = ab.box_confidence(ROWS["NIFTY"])
        self.assertEqual(nifty["V"], {"d": d, "p": p, "n": n, "need": ab.MIN_BOXES})
        self.assertEqual(nifty["V"]["n"], 4)            # M (h30/h60 only) is not counted by the bot today
        sd, sp = ab.weighted_vote(ROWS["NIFTY"])
        self.assertEqual(nifty["S"]["p"], sp)
        self.assertEqual(nifty["S"]["on"], bool(sd) and sp >= ab.SHADOW_MIN)
        self.assertIn("FV", nifty)
        infy = data["rows"]["INFY"]
        self.assertEqual(infy["V"]["d"], 0)             # too few boxes -> no box vote, shown as such
        self.assertEqual(infy["S"], {"d": 0, "p": 0.0, "on": False})
        self.assertEqual(data["vote_boxes"], list(ab.BOXES))
        self.assertIn("shadow_min", data)

    def test_kill_switch_returns_the_raw_table(self):
        with mock.patch.dict(os.environ, {"BOTKING_BOX_VOTE_FIELDS": "0"}):
            data = self.get()
        self.assertNotIn("V", data["rows"]["NIFTY"])
        self.assertNotIn("vote_boxes", data)

    def test_missing_scanner_never_breaks_the_table(self):
        self.scan.unlink()
        data = self.get()
        self.assertIn("T", data["rows"]["NIFTY"])


if __name__ == "__main__":
    unittest.main()
