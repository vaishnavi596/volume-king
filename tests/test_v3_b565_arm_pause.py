"""B565 (owner 14 Dec): the ARM retry does not run in market hours (09:10-15:30 IST, Mon-Fri) to keep RAM free."""
import ast
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

SRC = (Path(__file__).resolve().parents[1] / "ops" / "oci_arm_retry.py").read_text(encoding="utf-8")
IST = timezone(timedelta(hours=5, minutes=30))


def load():
    tree = ast.parse(SRC)
    keep = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in ("market_pause_left", "day_off")]
    ns = {"datetime": datetime, "timedelta": timedelta, "timezone": timezone, "IST": IST, "PAUSE_ON": True, "time": __import__("time"), "CALENDARS": ()}
    exec(compile(ast.Module(body=keep, type_ignores=[]), "arm", "exec"), ns)
    return ns["market_pause_left"]


class Pause(unittest.TestCase):
    def test_window(self):
        f = load()
        t = lambda *a: datetime(*a, tzinfo=IST).timestamp()
        self.assertEqual(f(t(2026, 12, 14, 9, 9)), 0)          # Monday before 09:10
        self.assertEqual(f(t(2026, 12, 14, 15, 0)), 1800)      # in market: 30 min left
        self.assertEqual(f(t(2026, 12, 14, 15, 30)), 0)        # after 15:30 runs again
        self.assertEqual(f(t(2026, 12, 13, 11, 0)), 0)         # Sunday
        self.assertLess(SRC.index("market_pause_left()"), SRC.index("import oci"))   # exits before the big import


if __name__ == "__main__":
    unittest.main()
