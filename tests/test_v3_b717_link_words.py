"""B717: a healthy once-a-minute read is not "no answer", and a long copy names its caller."""
import copy
import pathlib
import sys
import traceback
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import v3_link_words as W

MAIN = (ROOT / "src" / "main.py").read_text(encoding="utf-8")


class Link(unittest.TestCase):
    def test_minute_cycle_is_healthy(self):
        for age in (0, 43, 60, 62, 75, 89):
            self.assertTrue(W.link_ok(True, age), age)

    def test_failed_or_missing_read_is_not_ok(self):
        self.assertFalse(W.link_ok(False, 5))
        self.assertFalse(W.link_ok(None, 5))
        self.assertFalse(W.link_ok(True, None))
        self.assertFalse(W.link_ok(True, 90))

    def test_words(self):
        self.assertEqual(W.link_trouble(False, None, None), "सर्वर नहीं जुड़ा")
        self.assertEqual(W.link_trouble(True, None, None), "सर्वर से पहला जवाब बाकी")
        self.assertEqual(W.link_trouble(True, False, 5), "सर्वर जवाब नहीं • 5s")
        self.assertEqual(W.link_trouble(True, True, 130), "सर्वर: पिछला जवाब 130s पहले")

    def test_limit_covers_the_poll(self):
        seg = MAIN[MAIN.index("async def paper_heartbeat_poll"):][:700]
        self.assertIn("asyncio.sleep(7)", seg)
        self.assertIn("<60:", seg)
        self.assertGreaterEqual(W.LATE_S, 60 + 7 + 10)

    def test_strip_uses_it(self):
        seg = MAIN[MAIN.index("def conn_strip"):MAIN.index("def doctor_home_strip")]
        self.assertIn("v3_link_words.link_ok(", seg)
        self.assertIn("v3_link_words.link_trouble(", seg)
        self.assertNotIn("age<60", seg)


class Stall(unittest.TestCase):
    def test_a_deep_copy_names_its_caller(self):
        seen = []

        class Probe:
            def __deepcopy__(self, memo):
                seen.append(traceback.extract_stack())
                return self

        def who_asked():
            copy.deepcopy({"bars": [[[Probe()]]]})

        who_asked()
        old = [f.name for f in seen[0][:-1][-6:]]
        self.assertNotIn("who_asked", old)            # what the log showed on 30 Dec
        new = [f.name for f in W.stall_frames(seen[0][:-1])]
        self.assertIn("who_asked", new)
        self.assertEqual(sum(1 for f in W.stall_frames(seen[0][:-1]) if f.filename.endswith("copy.py")), 1)

    def test_other_stalls_stay_as_they_were(self):
        s = traceback.extract_stack()
        self.assertEqual([f.name for f in W.stall_frames(s)], [f.name for f in s[-6:]])


if __name__ == "__main__":
    unittest.main()
