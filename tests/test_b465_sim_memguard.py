import os, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
for p in (str(ROOT / "src"), str(ROOT / "backend")):
    if p not in sys.path:
        sys.path.append(p)
import clone_signal_runner as r


class B465(unittest.TestCase):
    def test_finishes_normally(self):
        self.assertTrue(r._run_sim([sys.executable, "-c", "pass"], dict(os.environ), 30))

    def test_killed_when_memory_low(self):
        old = r._mem_avail_mb
        r._mem_avail_mb = lambda: 10
        try:
            self.assertFalse(r._run_sim([sys.executable, "-c", "import time;time.sleep(60)"], dict(os.environ), 60))
        finally:
            r._mem_avail_mb = old


if __name__ == "__main__":
    unittest.main()
