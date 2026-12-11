"""B529 (owner 11 Dec): GitHub command note - the server reads server-cmd/request.json in the private repo and runs only the fixed list."""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UPD = (ROOT / "ops" / "botking_autoupdate.sh").read_text(encoding="utf-8")


def _helper_py():
    m = re.search(r"<<'PYG'\n(.*?)\nPYG\n", UPD, re.S)
    return m.group(1)


def _fetch_block():
    i = UPD.index('if [ -z "$ACT" ]; then')
    j = UPD.index("# B289: a marker while an action")
    return UPD[i:j]


class B529GithubCommandNote(unittest.TestCase):
    def test_uses_private_repo_and_existing_backup_token(self):
        self.assertIn('REPO = "vaishnavi596/4g-ai-memory"', UPD)
        self.assertIn('open("/etc/bot-king/backup-token")', UPD)
        self.assertIn("sudo -n /usr/bin/python3 -", UPD)
        self.assertIn("server-cmd/request.json", UPD)
        self.assertIn("server-cmd/result.md", UPD)
        self.assertIn("If-None-Match", _helper_py())

    def test_no_free_shell(self):
        self.assertNotIn("eval ", UPD)
        self.assertNotIn("bash -c", UPD)
        self.assertNotIn("subprocess", _helper_py())
        self.assertNotIn("os.system", _helper_py())
        # the github action name is cleaned to a-z_ before the fixed case list
        self.assertIn("ACT=\"$(echo \"$GL\" | cut -d' ' -f3 | tr -cd 'a-z_')\"", UPD)

    def test_phone_request_has_priority_and_fixed_list_kept(self):
        self.assertLess(UPD.index('REQ="$PRIV/server-action-request.json"'), UPD.index('if [ -z "$ACT" ]; then'))
        for a in ("status)", "restart_runner)", "log_runner)", "update_now)", "timers)", "disk_ram)", "log_doctor)",
                  "log_backup)", "report_health|report_market|report_orders)", "expired_request)", "journal_tail)", "paper_today)", "memory_summary)", "backup_now)", '*) act_result 0 "unknown action"'):
            self.assertIn(a, UPD)
        self.assertIn("LIVE_ORDERS_ENABLED = False", UPD)

    def test_helper_compiles_and_masks_secrets(self):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "h.py")
        Path(p).write_text(_helper_py(), encoding="utf-8")
        text = ("access_token=abcdefgh123 Authorization: Bearer eyJhbGciOiJIUzI1.eyJzdWIiOiIxMjM0NTY3.sig99sig99\n"
                "ghp_ABCDEFGHIJKLMNOPQRSTUVWX client_id: 1100223344 x-botking-key: s3cr3tvalue\n"
                "sha 0d1cd62f0d1cd62f0d1cd62f0d1cd62f0d1cd62f NIFTY 25,971.55 runner: active\n")
        out = subprocess.run([sys.executable, p, "mask"], input=text, capture_output=True, text=True, check=True).stdout
        for secret in ("abcdefgh123", "eyJhbGci", "ghp_ABCDEF", "1100223344", "s3cr3tvalue"):
            self.assertNotIn(secret, out)
        for keep in ("0d1cd62f0d1cd62f0d1cd62f0d1cd62f0d1cd62f", "25,971.55", "runner: active"):
            self.assertIn(keep, out)

    def _run(self, priv, reply):
        script = ('set -u; PRIV="%s"; ACT=""; RID=""; GHDONE="$PRIV/done"; GHETAG="$PRIV/etag"; GHSRC=""\n'
                  'ghcmd_py(){ printf "%%b\\n" "%s"; }\n%s\necho "ACT=$ACT RID=$RID SRC=$GHSRC"') % (priv, reply, _fetch_block())
        return subprocess.run(["bash", "-c", script], capture_output=True, text=True, check=True).stdout.strip()

    def test_request_runs_once_and_stale_is_not_run(self):
        priv = tempfile.mkdtemp()
        out = self._run(priv, 'ETAG W/\\"x1\\"\\nREQ abc123 status fresh')
        self.assertEqual(out, "ACT=status RID=abc123 SRC=1")
        self.assertEqual(Path(priv, "etag").read_text(), 'W/"x1"')
        self.assertEqual(self._run(priv, "REQ abc123 status fresh"), "ACT= RID= SRC=")      # same id never runs twice
        self.assertEqual(self._run(priv, "REQ new9 restart_runner stale"), "ACT=expired_request RID=new9 SRC=1")
        self.assertEqual(self._run(priv, ""), "ACT= RID= SRC=")                            # 304 / nothing new
        self.assertEqual(self._run(priv, "REQ x7 rm;reboot fresh"), "ACT=rmreboot RID=x7 SRC=1")  # falls to "unknown action"


if __name__ == "__main__":
    unittest.main()


class B530DataExports(unittest.TestCase):
    def test_exports_are_read_only_python(self):
        for tag in ("PYT", "PYM"):
            code = re.search(r"<<'%s' 2>&1\n(.*?)\n%s\n" % (tag, tag), UPD, re.S).group(1)
            compile(code, tag, "exec")
            for bad in ("os.remove", "unlink", "subprocess", ".write(", "insert ", "delete ", "update "):
                self.assertNotIn(bad, code.lower() if bad.endswith(" ") else code)
        self.assertIn('mode=ro', UPD)
