import sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.append(str(ROOT / "src"))
import v3_doctor_summary as ds  # noqa: E402

MAIN = (ROOT / "src" / "main.py").read_text(encoding="utf-8")


class B443QuietDoctor(unittest.TestCase):
    def test_daily_history_never_restarts_the_runner(self):
        self.assertIsNone(ds.SERVER_CHECK_TEXT["daily"][3])

    def test_phone_doctor_does_not_fix_the_server_when_closed_and_scans_less(self):
        self.assertIn("if not doctor_market_open():return   # B443", MAIN)
        self.assertIn("await asyncio.sleep(300 if doctor_market_open() else 1800)", MAIN)

    def test_hidden_scanner_is_not_checked(self):
        master = {"segments": {"CHART_UI": {"chart_exact_timeframe_cache_present": False},
                               "ERRORS_COORDINATION": {"scanner_fetch_failure_count": 13}}}
        hidden = ds.phone_findings(master, {}, {"scanner_hidden": True})
        shown = ds.phone_findings(master, {}, {"scanner_hidden": False})
        flat = lambda r: " ".join(str(x) for x in (r if isinstance(r, (list, tuple)) else [r]))
        self.assertNotIn("डेटा-फ़ेच फेल", flat(hidden))
        self.assertIn("डेटा-फ़ेच फेल", flat(shown))

    def test_report_says_the_simulator_is_running(self):
        rep = (ROOT / "backend" / "server_report.py").read_text(encoding="utf-8")
        self.assertIn("सिम्युलेटर: चल रहा है", rep)


if __name__ == "__main__":
    unittest.main()


class B444ReportKeepsScroll(unittest.TestCase):
    def test_report_is_plain_text_and_waits_longer(self):
        self.assertIn('desk_report_box=ft.Text(value="",size=11,color=WHITE,selectable=True)', MAIN)
        gw = (ROOT / "src" / "clone_v2_gateway.py").read_text(encoding="utf-8")
        self.assertIn('params=_pr,limit=262144,timeout=30)', gw)   # B603: a button press asks a fresh build
