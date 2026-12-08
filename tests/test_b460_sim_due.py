import sys, unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
for p in (str(ROOT / "src"), str(ROOT / "backend")):
    if p not in sys.path:
        sys.path.append(p)
IST = timezone(timedelta(hours=5, minutes=30))


class B460(unittest.TestCase):
    def _t(self, h, m=0, day=8):
        return datetime(2026, 12, day, h, m, tzinfo=IST).timestamp()

    def test_new_code_makes_it_due_after_close(self):
        import clone_signal_runner as r
        now = self._t(17, 40)
        last = self._t(4, 0)                          # ran this morning, only 13 h ago
        self.assertFalse(r.sim_due(now, last))                         # old rule: not due
        self.assertTrue(r.sim_due(now, last, "aaa", "bbb"))            # new code: due
        self.assertFalse(r.sim_due(now, last, "bbb", "bbb"))           # same code: not due
        self.assertFalse(r.sim_due(now, self._t(17, 30), "aaa", "bbb"))  # 10 minutes ago: wait 30
        self.assertFalse(r.sim_due(self._t(11, 0), last, "aaa", "bbb"))  # never in market hours

    def test_version_is_stable(self):
        import clone_signal_runner as r
        self.assertEqual(r.sim_code_ver(), r.sim_code_ver())
        self.assertEqual(len(r.sim_code_ver()), 10)


if __name__ == "__main__":
    unittest.main()
