"""B599: T line shows buy premium (|pr) and the VS shadow's stop% + result (|vs). Report only."""
import unittest
import auto_bot as ab


def _j(**kw):
    j = {"id": "P1", "name": "BAJAJ-AUTO", "side": "PE", "strike": 10500.0, "lots": 1, "t": 1000, "entry": 164.5,
         "peak": 172.7, "trough": 160.0, "exit": {"t": 1300, "reason": "TARGET", "pnl": 566}}
    j.update(kw)
    return j


class T(unittest.TestCase):
    def _t(self, journal, twins):
        return [l for l in ab.compact_lines(journal, twins, [], 0) if l.startswith("T|")]

    def test_premium_shown(self):
        self.assertIn("|pr164.5", self._t([_j()], [])[0])

    def test_vs_closed(self):
        tw = [{"id": "P1-VS", "kind": "VS", "spct": 7.5, "entry": 164.5, "exit": {"pnl": 412}}]
        self.assertIn("|vs7.5% +412", self._t([_j()], tw)[0])

    def test_vs_open(self):
        tw = [{"id": "P1-VS", "kind": "VS", "spct": 6.0, "entry": 164.5, "exit": None}]
        self.assertIn("|vs6.0% चल", self._t([_j()], tw)[0])

    def test_vs_other_trade_not_matched(self):
        tw = [{"id": "P2-VS", "kind": "VS", "spct": 6.0, "entry": 1, "exit": {"pnl": 5}}]
        self.assertNotIn("|vs", self._t([_j()], tw)[0])

    def test_no_entry_no_pr(self):
        self.assertNotIn("|pr", self._t([_j(entry=0, peak=0, trough=0)], [])[0])

    def test_order_before_context(self):
        l = self._t([_j(mc={"d": "T"})], [{"id": "P1-VS", "kind": "VS", "spct": 5.0, "entry": 1, "exit": {"pnl": -60}}])[0]
        self.assertLess(l.index("|pr"), l.index("|vs"))

    def test_key_mentions(self):
        self.assertTrue(any("pr खरीद प्रीमियम" in l for l in ab.compact_lines([_j()], [], [], 0)))


if __name__ == "__main__":
    unittest.main()
