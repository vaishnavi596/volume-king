import unittest
import auto_bot


def _j(name, pnl, label, t=1000):
    return {"id": name, "name": name, "side": "CE", "strike": 100, "t": t, "entry": 10.0, "peak": 11.0, "trough": 9.5,
            "lots": 1, "label": label, "exit": {"t": t + 60, "reason": "MANUAL", "pnl": pnl}}


class TapMark(unittest.TestCase):
    def test_tap_marked_and_split(self):
        js = [_j("A", 500, "मज़बूत"), _j("B", -1500, "हाथ से चुना (बोर्ड)"), _j("C", 200, "हाथ से चुना (बोर्ड)")]
        out = auto_bot.compact_lines(js, [], [], 0)
        t = [x for x in out if x.startswith("T|")]
        self.assertFalse(t[0].endswith("|टैप"))
        self.assertTrue(t[1].endswith("|टैप") and t[2].endswith("|टैप"))
        tot = [x for x in out if x.startswith("T=|")][0]
        self.assertIn("|टैप n2 -1300|बोट n1 +500", tot)

    def test_no_taps_unchanged(self):
        out = auto_bot.compact_lines([_j("A", 500, "मज़बूत")], [], [], 0)
        self.assertEqual([x for x in out if x.startswith("T=|")][0], "T=|n1|w1|+500")


if __name__ == "__main__":
    unittest.main()
