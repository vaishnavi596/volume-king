"""B597 (16 Dec, 19:36 report check): a failed server install keeps its own log, leaves a res=fail row with a short reason, rolls back
EVERY file of that run (not only the gateway) and restarts both services; the UP line shows the failure; Q4 no longer says "all without
429" when the DH line counted 429s but no minute list was kept."""
import json
import pathlib
import subprocess
import tempfile
import unittest

import auto_bot
import server_report as sr

ROOT = pathlib.Path(__file__).resolve().parents[1]
UPD = (ROOT / "ops" / "botking_autoupdate.sh").read_text(encoding="utf-8")
INST = (ROOT / "ops" / "install_server_away_20261127.sh").read_text(encoding="utf-8")
DAY0 = 1797186600   # Mon 14 Dec 2026 00:00 IST


class B597(unittest.TestCase):
    def test_updater_keeps_fail_log_and_row(self):
        self.assertIn('autoupdate-fail-${SHA:0:7}-', UPD)
        self.assertIn("tail -n +6 | xargs -r rm -f", UPD)
        self.assertIn('uphist fail "$FWHY"', UPD)
        self.assertIn('"res":"%s","why":"%s"', UPD)
        self.assertIn('"${1:-ok}" "${2:-}"', UPD)
        self.assertIn("tr -cd 'A-Za-z0-9_=:. -' | cut -c1-70", UPD)
        self.assertIn('status "$SHA" "UPDATED_OK"; uphist; if [ "$MARKET" = 0 ]; then replay now; fi', UPD)

    def test_installer_full_rollback(self):
        self.assertNotIn('echo "FAILED: rolling back gateway"', INST)
        self.assertIn('echo "FAIL_WHY gw=', INST)
        self.assertIn('find /home/opc -maxdepth 3 -name "*.rollback-$TS" -print0', INST)
        self.assertIn('sudo systemctl restart "$SERVICE" "$RUNNER" || true; sleep 3', INST)
        self.assertIn('ROLLED_BACK files=$_rbn', INST)

    def test_scripts_parse(self):
        for f in ("botking_autoupdate.sh", "install_server_away_20261127.sh"):
            subprocess.run(["bash", "-n", str(ROOT / "ops" / f)], check=True)

    def test_up_line_shows_fail(self):
        with tempfile.TemporaryDirectory() as d:
            t1 = DAY0 + 18 * 3600 + 31 * 60
            rows = [{"at": t1, "sha": "54eb3b0aaaa", "how": "timer", "rid": "", "gh": "", "res": "fail", "why": "gw=active rn=active http=000 avMB=41<x>"},
                    {"at": t1 + 900, "sha": "54eb3b0aaaa", "how": "force", "rid": "doc1", "gh": "", "res": "ok", "why": ""}]
            (pathlib.Path(d) / "autoupdate-history.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
            line = sr._up_line(d, t1 + 1000, DAY0)
            self.assertEqual(line, "UP|18:31 54eb3b0 timer ✗ फेल gw=active rn=active http=000 avMB=41x|18:46 54eb3b0 force doctor")

    def test_old_rows_without_res_still_ok(self):
        with tempfile.TemporaryDirectory() as d:
            t1 = DAY0 + 10 * 3600
            (pathlib.Path(d) / "autoupdate-history.jsonl").write_text(json.dumps({"at": t1, "sha": "bbdd8101234", "how": "timer"}) + "\n")
            self.assertEqual(sr._up_line(d, t1 + 60, DAY0), "UP|10:00 bbdd810 timer")

    def test_q4_minutes_not_recorded(self):
        tape = [{"k": "d", "t": DAY0 + 36000, "c": "refresh"}]
        self.assertEqual(auto_bot.q429_line(tape, DAY0, {}, 514), "Q4|429 मिनट दर्ज नहीं (कुल 429 514)|ताज़ा-डेटा रुके 1")
        self.assertEqual(auto_bot.q429_line(tape, DAY0, {}, 0), "Q4|429 मिनट 0|ताज़ा-डेटा रुके 1 (सब बिना 429)")
        self.assertEqual(auto_bot.q429_line(tape, DAY0, None), "Q4|429 मिनट 0|ताज़ा-डेटा रुके 1 (सब बिना 429)")

    def test_report_passes_429_total(self):
        src = (ROOT / "backend" / "server_report.py").read_text(encoding="utf-8")
        self.assertIn('_dc.get("em"), sum(v for v in (_dc.get("e") or {}).values() if type(v) is int)', src)


if __name__ == "__main__":
    unittest.main()
