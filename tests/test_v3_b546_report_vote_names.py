"""B546: the server report says how many of the names the bot can vote on, and which box is empty for the rest."""
import json
import tempfile
import time
import unittest
from pathlib import Path

from unittest import mock

import auto_bot
import server_report


def cell(b):
    return {"b": b, "s": 100 - b}


class ReportVoteNames(unittest.TestCase):
    def test_line_lists_names_without_a_vote(self):
        rows = {"NIFTY": {"T": cell(60), "C": cell(60), "F": cell(60), "O": cell(60), "M": {"h30": cell(60)}},
                "INFY": {"T": cell(60), "C": cell(60), "O": cell(60), "M": {"h30": cell(60)}}}
        with tempfile.TemporaryDirectory() as d:
            Path(d, "boxes-latest.json").write_text(json.dumps({"at": time.time(), "count": 2, "rows": rows}))
            with mock.patch.object(auto_bot, "BOXES", ("T", "C", "M", "F", "O")), mock.patch.object(auto_bot, "MIN_BOXES", 4):
                text = server_report.build(Path(d), time.time(), True, kind="health")["text"]
        self.assertIn("बोट-वोट वाले नाम: 1/2", text)
        self.assertIn("INFY(F खाली)", text)


if __name__ == "__main__":
    unittest.main()
