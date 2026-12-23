"""B666: the FZ line names the place of a stall, and a pause of an app that is off the screen is not a stall."""
import asyncio
import sys
import textwrap
import time
import traceback
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from v3_freeze_watch import FreezeBook, NO_PLACE  # noqa: E402

SRC = (ROOT / "src" / "main.py").read_text(encoding="utf-8")


def slow_home_paint(seconds):
    time.sleep(seconds)


class Book(unittest.TestCase):
    def test_place_is_the_most_seen_sample(self):
        b = FreezeBook()
        for w in ("a", "json x", "json x"):
            b.sample(0.9, w)
        self.assertEqual(b.beat(1.6, 100, False), (1.6, "json x"))
        self.assertEqual((b.n, b.away), (1, 0))
        self.assertIn("1× json x", b.tail())

    def test_short_gap_and_sleep_do_not_count_and_drop_samples(self):
        b = FreezeBook()
        b.sample(0.9, "x")
        self.assertIsNone(b.beat(1.2, 100, False))
        self.assertIsNone(b.beat(30, 200, False))
        self.assertEqual(b.beat(1.7, 300, False), (1.7, NO_PLACE))
        self.assertEqual(b.n, 1)

    def test_hide_then_gap_is_not_a_stall(self):
        b = FreezeBook()   # 23 Dec: hide 09:42:40, gap noted 09:42:42
        b.life(100)
        self.assertIsNone(b.beat(1.6, 102, False))
        self.assertIsNone(b.beat(1.6, 180, True))
        self.assertEqual((b.n, b.away), (0, 2))

    def test_late_lifecycle_event_takes_the_gap_back(self):
        b = FreezeBook()
        b.beat(1.6, 100, False)
        b.life(100.3)
        self.assertEqual((b.n, b.away), (0, 1))
        self.assertNotIn("×", b.tail())
        b.life(100.4)
        self.assertEqual(b.away, 1)


class RealLoop(unittest.TestCase):
    """The two functions exactly as main.py has them, on a real loop that really stalls."""

    def run_app(self, off=False):
        a = SRC.index("    freeze_beat=[time.monotonic(),0]")
        z = SRC.index("    import threading as _thr_wd", a)
        saved = []
        env = {"time": time, "asyncio": asyncio, "traceback": traceback, "app_active": [not off], "lifecycle_background": [off], "current": [0],
               "diagnostics": [], "freeze_log": [], "freeze_save": saved.append, "freeze_book": FreezeBook()}
        exec(textwrap.dedent(SRC[a:z]), env)

        async def go():
            t = asyncio.ensure_future(env["freeze_heartbeat"]())
            await asyncio.sleep(0.3)
            slow_home_paint(1.8)
            await asyncio.sleep(0.4)
            t.cancel()
        import threading
        threading.Thread(target=env["freeze_watchdog"], daemon=True).start()
        asyncio.run(go())
        env["app_active"][0] = False   # the watchdog thread idles from here on
        return env, saved

    def test_stall_is_named(self):
        env, saved = self.run_app()
        self.assertEqual(env["freeze_book"].n, 1, env["freeze_log"])
        self.assertIn("slow_home_paint", env["freeze_log"][-1])
        self.assertIn("slow_home_paint", env["freeze_book"].tail())
        self.assertEqual(saved[-1], env["freeze_log"][-1])

    def test_off_screen_is_kept_apart(self):
        env, saved = self.run_app(off=True)
        self.assertEqual((env["freeze_book"].n, env["freeze_book"].away, saved), (0, 1, []))


class Wiring(unittest.TestCase):
    def test_report_and_lifecycle(self):
        self.assertIn('"FZ|n%d"%freeze_book.n+freeze_book.tail()', SRC)
        self.assertIn("freeze_book.life(time.monotonic())", SRC)


if __name__ == "__main__":
    unittest.main()
